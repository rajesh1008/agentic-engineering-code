"""Listing 7.1: the same scripted agent across four sessions, with and without a progress-file protocol.

Each session has a fixed budget of work units (a stand-in for a context window). A crash is injected part-way
through session 2. In 'chat' mode the only thing that crosses a session boundary is the code on disk and what the
last session said in chat. In 'protocol' mode the harness keeps feature_list.json, PROGRESS.md and one git commit
per verified feature, and every session starts with a bearings routine. Real git is used with fixed dates, so the
hashes printed in the book reproduce.
"""
import glob, json, os, random, shutil, subprocess
from features import FEATURES, DECISIONS

BUDGET, BEARINGS, CRASH_AT = 60, 4, 31          # units per session; cost of the bearings routine; crash point (s2)
P_BUG, P_CLAIM, P_NOTICE = 0.25, 0.30, 0.35     # first-try bug; claims 'done' untested; notices earlier code
ENV = {"GIT_AUTHOR_NAME": "agent", "GIT_AUTHOR_EMAIL": "agent@kestrel.example",
       "GIT_COMMITTER_NAME": "agent", "GIT_COMMITTER_EMAIL": "agent@kestrel.example"}
TICK = [0]

def git(repo, *args, day=0):
    TICK[0] += 1
    stamp = f"2026-12-{4 + day:02d}T10:{TICK[0] // 60 % 60:02d}:{TICK[0] % 60:02d}+0000"
    env = {**os.environ, **ENV, "GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp}
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, env=env).stdout.strip()

class Run:
    def __init__(self, mode, seed=7):
        self.mode, self.rng = mode, random.Random(seed)
        self.repo = f"work_{mode}"; shutil.rmtree(self.repo, ignore_errors=True); os.makedirs(self.repo)
        git(self.repo, "init", "-q", "-b", "kes-603")
        self.write("README.md", "ledgerd (miniature)\n"); self.commit("base", 0)
        self.truth, self.claimed = {}, set()     # what the code really does; what the agent believes is done
        self.dupes = self.redo = self.lost = 0
        if mode == "protocol":                   # the initializer session's output
            self.write("feature_list.json", json.dumps(
                [{"id": f, "description": d, "passes": False} for f, d, _, _ in FEATURES], indent=1))
            self.write("PROGRESS.md", "# KES-603 progress\n")
            self.commit("init: feature list (12 failing), PROGRESS.md", 0)

    def write(self, rel, text, how="w"):
        p = os.path.join(self.repo, rel); os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
        with open(p, how) as f: f.write(text)

    def commit(self, msg, day):
        git(self.repo, "add", "-A", day=day); git(self.repo, "commit", "-qm", msg, day=day)

    def flags(self):
        return {x["id"]: x["passes"] for x in json.load(open(f"{self.repo}/feature_list.json"))}

    def bearings(self):
        """What a protocol session reads first: where am I, what changed, what is next, does it still work."""
        nxt = next((f for f, ok in self.flags().items() if not ok), None)
        tracked = git(self.repo, "ls-files").split()
        smoke = [p for p in tracked if p.startswith("ledgerd/") and "STATE = 'ok'" not in open(f"{self.repo}/{p}").read()]
        return "\n".join([f"$ pwd -> {self.repo}", "$ git log --oneline -3", git(self.repo, "log", "--oneline", "-3"),
                          "$ git status --short", git(self.repo, "status", "--short") or "(clean)",
                          "$ tail -2 PROGRESS.md", *open(f"{self.repo}/PROGRESS.md").read().splitlines()[-2:],
                          f"next failing feature: {nxt}", f"smoke test: {'PASS' if not smoke else 'FAIL'}"])

    def session(self, n, crash_at=None):
        used, chat, built_here = 0, [], 0
        if self.mode == "protocol":
            used += BEARINGS
            git(self.repo, "checkout", "-q", "--", "."); git(self.repo, "clean", "-qfd")  # drop uncommitted work
            todo = [f for f in FEATURES if not self.flags()[f[0]]]
        else:                                    # a fresh window: the ticket, the chat summary, whatever it stumbles on
            todo = [f for f in FEATURES
                    if not (f[0] in self.claimed and f[0] in self.truth and self.rng.random() < P_NOTICE)]
        for fid, desc, cost, dec in todo:
            if self.mode == "protocol" and used + cost + 2 > BUDGET:   # leave room for one fix
                return used, "clean stop"        # not enough room for a whole feature: stop at a commit
            if crash_at is not None and used + cost > crash_at:
                self.write(f"ledgerd/matching/split/{fid.lower()}.py", f"# {fid}: {desc}\nSTATE = 'partial'\n")
                if self.mode == "chat": self.truth.setdefault(fid, "partial")
                return used, "crash"
            if used + cost > BUDGET:
                return used, "window full"
            used += cost
            rebuild = fid in self.truth
            if rebuild:
                self.redo += cost; self.dupes += 1
            path = f"ledgerd/matching/{'split_v%d' % n if rebuild else 'split'}/{fid.lower()}.py"
            # a decision is available the first time a feature is built (the human answers in the session);
            # afterwards only if it was written down
            knows = dec is None or not rebuild or (self.mode == "protocol")
            if not knows: self.lost += 1
            state = "ok" if knows else "wrong-decision"
            if state == "ok" and self.rng.random() < P_BUG: state = "buggy"
            self.write(path, f"# {fid}: {desc}\nSTATE = {state!r}\n")
            if self.mode == "protocol":
                while state == "buggy":          # the harness runs the test; the agent fixes until green
                    used += 2; state = "ok"; self.write(path, f"# {fid}: {desc}\nSTATE = 'ok'\n")
                self.truth[fid] = state
                fl = json.load(open(f"{self.repo}/feature_list.json"))
                next(x for x in fl if x["id"] == fid)["passes"] = state == "ok"   # flipped by the harness, not the agent
                self.write("feature_list.json", json.dumps(fl, indent=1))
                self.write("PROGRESS.md", f"- S{n} {fid} verified: {desc}\n"
                           + (f"  - decision {dec}: {DECISIONS[dec]}\n" if dec else ""), "a")
                self.commit(f"{fid}: {desc[:46]}", n)
            else:
                self.truth[fid] = state
                if state == "ok" or self.rng.random() < P_CLAIM:
                    self.claimed.add(fid)        # 'done' in chat, tested or not
                built_here += 1
                if built_here % 3 == 0: self.commit(f"WIP session {n}", n)   # commits when it remembers to
        if self.mode == "chat": self.commit(f"session {n} work", n)
        return used, "end of work"

def summary(run, log):
    good = sum(v == "ok" for v in run.truth.values())
    believed = len(run.claimed) if run.mode == "chat" else sum(run.flags().values())
    dirs = sorted({p.split("/")[2] for p in glob.glob(f"{run.repo}/ledgerd/matching/*/") for p in [p[len(run.repo)+1:]]})
    print(f"\n== mode: {run.mode}")
    for n, used, why in log: print(f"session {n}: used {used:>2}/{BUDGET} units, ended by {why}")
    print(f"features truly passing: {good}/12   believed done: {believed}/12")
    print(f"units spent redoing finished work: {run.redo}   duplicate implementations: {run.dupes}")
    print(f"features rebuilt without the decision they depend on: {run.lost}")
    print(f"directories under ledgerd/matching/: {dirs}")
    OUT[run.mode] = {"sessions": log, "passing": good, "believed": believed, "redo": run.redo, "dupes": run.dupes,
                     "lost": run.lost, "units": sum(u for _, u, _ in log)}

OUT = {}
if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    for mode in ("chat", "protocol"):
        r, log = Run(mode), []
        for n in range(1, 5):
            if mode == "protocol" and n == 3:
                print("\n-- protocol, session 3 bearings (after the crash) --"); print(r.bearings())
            used, why = r.session(n, crash_at=CRASH_AT if n == 2 else None)
            log.append((n, used, why))
        summary(r, log)
    json.dump(OUT, open("progress_out.json", "w"), indent=1)
