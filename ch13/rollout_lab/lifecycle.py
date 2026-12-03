"""Trusted local control-plane fixture. No authentication or distributed routing."""
import hashlib
import json
import sqlite3
from contextlib import contextmanager


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()

BASELINE = {"parallel": False, "capacity": 4, "contract": "read-v1"}
CANDIDATE = {"parallel": True, "capacity": 4, "contract": "read-v1"}
# Protected fixture: independent acceptance inventory. No self-reported pass flag.
INVENTORY = {"shadow": {"a": [3,5], "b": [10,16]},
             "canary": {"c": [17,27], "d": [24,38]},
             "promoted": {"e": [31,49]}}
POLICY = digest(INVENTORY)


class Denied(Exception):
    pass


class Controller:
    def __init__(self, path):
        self.path = path
        with self.transaction() as db:
            db.execute("CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY CHECK(id=1), stage TEXT, epoch INTEGER, active TEXT, candidate TEXT, policy TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS events (epoch INTEGER PRIMARY KEY, stage TEXT, evidence TEXT)")
            db.execute("INSERT OR IGNORE INTO state VALUES (1,'shadow',0,?,?,?)",(digest(BASELINE),digest(CANDIDATE),POLICY))

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=5)
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def snapshot(self):
        with self.transaction() as db:
            return self._snapshot(db)

    def _snapshot(self, db):
        stage, epoch, active, candidate, policy = db.execute("SELECT stage,epoch,active,candidate,policy FROM state WHERE id=1").fetchone()
        return dict(stage=stage, epoch=epoch, active=active, candidate=candidate, policy=policy)

    def _transition(self, db, old, stage, active, evidence, fault=False):
        epoch = old["epoch"] + 1
        changed = db.execute("UPDATE state SET stage=?,epoch=?,active=? WHERE id=1 AND epoch=?",(stage,epoch,active,old["epoch"])).rowcount
        if changed != 1:
            raise Denied("stale state")
        if fault:
            raise RuntimeError("injected failure before event commit")
        db.execute("INSERT INTO events VALUES (?,?,?)",(epoch,stage,evidence))
        return stage

    def evaluate(self, evidence, *, fault=False):
        """Called only by the trusted evaluator; digest binds, does not authenticate."""
        with self.transaction() as db:
            old = self._snapshot(db)
            if old["stage"] not in INVENTORY:
                raise Denied("terminal candidate")
            bindings = {k:old[k] for k in ("stage","epoch","candidate","policy")}
            if not isinstance(evidence, dict) or set(evidence) != set(bindings)|{"observations"} or any(type(evidence.get(k)) is not type(v) or evidence.get(k)!=v for k,v in bindings.items()):
                raise Denied("stale or misbound evidence")
            try:
                witness = digest(evidence)
            except (ValueError, TypeError) as exc:
                raise Denied("noncanonical evidence") from exc
            obs = evidence["observations"]
            want = INVENTORY[old["stage"]]
            # Strict schema: no bool-as-int, duplicate IDs, extra/missing cases or fabricated success flag.
            good = isinstance(obs,list) and len(obs)==len(want)
            seen=set()
            if good:
                for row in obs:
                    if not isinstance(row,dict) or set(row)!={"id","value"} or type(row["id"]) is not str:
                        good=False; break
                    key=row["id"]; val=row["value"]
                    if key in seen or key not in want or type(val) is not list or any(type(x) is not int for x in val) or val!=want[key]:
                        good=False; break
                    seen.add(key)
            if not good:
                return self._transition(db,old,"rolled_back",digest(BASELINE),witness,fault)
            next_stage={"shadow":"canary","canary":"promoted","promoted":"promoted"}[old["stage"]]
            active=digest(CANDIDATE) if next_stage=="promoted" else digest(BASELINE)
            return self._transition(db,old,next_stage,active,witness,fault)

    def halt(self, expected_epoch):
        with self.transaction() as db:
            old=self._snapshot(db)
            if old["epoch"]!=expected_epoch:
                raise Denied("stale watchdog")
            return self._transition(db,old,"halted",digest(BASELINE),digest({"reason":"missing or unsafe telemetry"}))

    def route(self, *, shadow=False):
        with self.transaction() as db:
            old=self._snapshot(db)
            # Read-only canary/shadow; no external effects. A halt disallows all new requests.
            if old["stage"]=="halted":
                raise Denied("halted")
            chosen=old["candidate"] if shadow and old["stage"] in ("shadow","canary") else old["active"]
            return chosen,old["epoch"]

    def accept(self, ticket):
        # Receiver-side epoch fence for read result only, no effect atomicity claim.
        with self.transaction() as db:
            s=self._snapshot(db)
            return (s["stage"]!="halted" and ticket[1]==s["epoch"] and
                    ticket[0]==s["active"])


def fixture_evidence(s):
    """Testing helper ONLY: production evidence must derive from actual runner output."""
    return {**{k:s[k] for k in ("stage","epoch","candidate","policy")},
            "observations":[{"id":k,"value":v.copy()} for k,v in INVENTORY[s["stage"]].items()]}
