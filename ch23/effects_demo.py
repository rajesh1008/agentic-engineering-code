"""Listing 23.4 output: four ways a side effect gets repeated, and what the effect store does with each.
Targets are in-process fakes: LedgerAPI honours an Idempotency-Key (Kestrel's ledger API has accepted one since
January 2027); Mailer does not, so the harness must hold the key for it."""
import itertools
import time
import threading
import uuid
from effects import EffectStore, business_key, Conflict, InFlight, OutcomeUnknown

CREDIT_FIELDS = ("customer", "invoice", "amount", "reason")
EMAIL_FIELDS = ("customer", "dispute", "kind")


class LedgerAPI:
    def __init__(self):
        self.notes, self.by_key, self.n = [], {}, itertools.count(9001)
        self.lose_next_response = False

    def post_credit_note(self, p, key):
        if key in self.by_key:
            return self.by_key[key]
        note = {"note": f"CN-{next(self.n)}", "amount": p["amount"]}
        self.notes.append(note); self.by_key[key] = note
        if self.lose_next_response:
            self.lose_next_response = False
            raise TimeoutError("response lost after commit")
        return note

    def lookup(self, key):
        return self.by_key.get(key)


class Mailer:
    def __init__(self):
        self.sent = []

    def send(self, p, key):
        self.sent.append(p["body"][:38]); return {"message": len(self.sent)}


def drafts(n):
    """Two runs of the same dispute: same decision, different words (a re-run is not a replay)."""
    words = ["The difference is the bank charge of GBP 14.60 on 2 Nov.", "Your balance differs by a GBP 14.60 bank fee (2 Nov)."]
    return {"customer": "C1092", "dispute": "D-4630", "kind": "explanation", "invoice": "INV-77812",
            "amount": "14.60", "reason": "bank_charge", "body": words[n % 2]}


if __name__ == "__main__":
    print("1. Operator presses 'Retry draft' while the first run is still going: two runs finish")
    for label, keyer in [("model-minted key", lambda r: f"llm-{uuid.UUID(int=r + 1)}"),
                         ("business key", lambda r: business_key("C1092", "D-4630", "explanation"))]:
        store, mail = EffectStore(), Mailer()
        for run in (0, 1):
            _, how = store.execute(keyer(run), drafts(run), EMAIL_FIELDS, mail.send, run=f"run-{run}")
            print(f"   {label:<17} run {run}: {how:<9} emails sent so far: {len(mail.sent)}")
    print("2. Re-run decides a different amount: same key, different decision")
    store, ledger = EffectStore(), LedgerAPI()
    k = business_key("C1092", "D-4630", "credit_note")
    print("   run 0:", store.execute(k, drafts(0), CREDIT_FIELDS, ledger.post_credit_note)[1])
    try:
        store.execute(k, dict(drafts(1), amount="41.60"), CREDIT_FIELDS, ledger.post_credit_note)
    except Conflict as e:
        print("   run 1: Conflict ->", e, "-> operator queue")
    print("   run 1 with same amount, new wording:", store.execute(k, drafts(1), CREDIT_FIELDS, ledger.post_credit_note)[1],
          f"| credit notes in ledger: {len(ledger.notes)}")
    print("3. Eight replicas pick up the same dispute at once")
    store, ledger = EffectStore(), LedgerAPI()
    out, start = [], threading.Barrier(8)

    def slow_post(p, key):
        time.sleep(0.05); return ledger.post_credit_note(p, key)

    def worker(i):
        start.wait(); time.sleep(0.01 * (i // 4) * 8)     # pods 0-3 together, pods 4-7 after 80 ms
        try:
            out.append(store.execute(k, drafts(i), CREDIT_FIELDS, slow_post, run=f"pod-{i}")[1])
        except InFlight:
            out.append("in flight")
    ts = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
    [t.start() for t in ts]; [t.join() for t in ts]
    print("   outcomes:", {o: out.count(o) for o in sorted(set(out))}, f"| credit notes in ledger: {len(ledger.notes)}")
    print("4. Timeout after the ledger committed (late commit, response lost)")
    store, ledger = EffectStore(), LedgerAPI(); ledger.lose_next_response = True
    try:
        store.execute(k, drafts(0), CREDIT_FIELDS, ledger.post_credit_note)
    except TimeoutError as e:
        print("   attempt 1: TimeoutError:", e)
    try:
        store.execute(k, drafts(0), CREDIT_FIELDS, ledger.post_credit_note)
    except OutcomeUnknown as e:
        print("   attempt 2 without read-back: OutcomeUnknown, not retried:", e)
    res, how = store.execute(k, drafts(0), CREDIT_FIELDS, ledger.post_credit_note, read_back=ledger.lookup)
    print(f"   attempt 3 with read-back: {how}: {res['note']} | credit notes in ledger: {len(ledger.notes)}")
