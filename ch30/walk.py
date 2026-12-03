"""Listing 30.1: one change, end to end, through every part of Kestrel's delivery system (synthetic).

KES-3307: Corrib Fresh Produce (C1307, fictional, Galway) pays in euros by SEPA transfer; its payers' banks deduct
small charges, and Kestrel's matching rule MR-02 had a bank-charge limit for GBP and INR but none for EUR, so every
short-by-a-charge payment went to the exceptions queue. The walk composes the earlier chapters' code, loaded by
kit.py, in the order a change meets it:

  contract lint (Ch4) -> charter cascade (Ch28) -> personal limit at dispatch (Ch29) -> bounded agent attempts under
  an item budget (Ch15, Ch26) with policy checks (Ch28), the new-dependency gate (Ch27), KL007 (Ch11) and the spec's
  examples and invariants (Ch10) -> replay eval with intervals (Ch20) -> review with launcher-not-approver (Ch28)
  -> flag as a reviewed config change (Ch28) -> idempotent posting that survives a crash (Ch23) -> trace (Ch22),
  cost (Ch26) and a hash-chained trail an outsider can read (Ch28).

Everything is synthetic and seeded; the agent's three attempts are scripted, not a live model. Kestrel Ledger is an
illustrative case. Standard library only; no network call.
"""
import hashlib
import random
from datetime import date
from decimal import Decimal

from kit import load

contract_lint = load("ch04", "contract_lint")
kl007 = load("ch11", "lint_posting_api")
evalkit = load("ch20", "evalkit")
telemetry = load("ch22", "telemetry")
effects = load("ch23", "effects")
budget_guard = load("ch26", "budget_guard")
prices = load("ch26", "prices")
depcheck = load("ch27", "depcheck")
rulepack = load("ch28", "rulepack")
policy = load("ch28", "policy")
auditlog = load("ch28", "auditlog")

TICKET, CUSTOMER, PATH = "KES-3307", "C1307", "matching/charges.py"
CHARTER = "3.1.0"   # the lab's rule pack stops at 3.1.0; the seven iron laws are the ones in force in Nov 2031

# ---------------------------------------------------------------- 1. intake: the contract, linted before any agent
CONTRACT_V1 = """## Outcome
- Assumption: EUR bank charges are handled correctly like GBP ones.
## Signal
- Corrib's October exceptions go away.
## Scope in
- matching/charges.py
## Acceptance criteria
- EUR charges work as expected.
- All tests pass.
## Risk surface
- Money path.
## Open questions
- What is the EUR limit?
"""
CONTRACT_V2 = """## Outcome
- Fact: a SEPA payment short by a payer-bank charge of EUR 18.00 or less matches its invoice and posts the shortfall to 7820 Bank Charges (MR-02, spec v1.6, D-11).
## Signal
- Fact: Corrib (C1307) had 23 such payments in October in the exceptions queue (ops export exceptions_2031-10.csv).
- Assumption: other EUR customers will show the same pattern once onboarded.
## Scope in
- matching/charges.py, spec/matching.yaml MR-02 limits table, flag eur_charge_limit.
## Scope out
- No change to GBP or INR limits; no change to TDS rules (MR-03); no new dependency.
## Acceptance criteria
- Examples E1-E8 in spec/examples/mr02_eur.feature pass.
- Invariants I-1 to I-4 hold on 2,000 generated cases (run_checks).
- GBP and INR results unchanged on the 1,140-statement suite: exactly 0 differences.
- The 23 October payments match on replay with 23 adjustments to 7820 and 0 duplicates on a re-run.
## Risk surface
- Constraint: matching/** is a declared money path (kestrel-charter rules.yaml: money-two-approvals).
- Assumption: float arithmetic in matching/charges.py would round a limit comparison wrongly.
## Open questions
- Is the limit inclusive at exactly EUR 18.00? Default: yes, as for GBP (D-05 precedent).
"""

# ---------------------------------------------------------------- the rule under change (spec MR-02)
OLD_LIMITS = {"GBP": Decimal("15.00"), "INR": Decimal("500.00")}
NEW_LIMITS = {**OLD_LIMITS, "EUR": Decimal("18.00")}


def oracle(currency, invoice, paid, limits):
    """The spec, executable: exact, charge (shortfall <= limit, to 7820) or exception."""
    short = invoice - paid
    if short == 0:
        return {"kind": "exact", "adj": Decimal("0.00"), "account": None}
    if Decimal("0") < short <= limits.get(currency, Decimal("-1")):
        return {"kind": "charge", "adj": short, "account": "7820"}
    return {"kind": "exception", "adj": Decimal("0.00"), "account": None}


EXAMPLES = [  # E1-E8, Given/When/Then rows Priyanka and Tom wrote into the feature file
    ("E1", "EUR", "1240.00", "1237.50", "charge"), ("E2", "EUR", "500.00", "482.00", "charge"),
    ("E3", "EUR", "500.00", "481.99", "exception"), ("E4", "GBP", "4823.00", "4810.50", "charge"),
    ("E5", "INR", "88000.00", "87500.00", "charge"), ("E6", "EUR", "300.00", "301.00", "exception"),
    ("E7", "EUR", "75.40", "75.40", "exact"), ("E8", "GBP", "200.00", "184.99", "exception"),
]

# ---------------------------------------------------------------- 2. the agent's three attempts (scripted)
ATTEMPT_1 = {"new_dependency": "iso4217-limits", "source": None,
             "summary": "use iso4217-limits for per-currency charge limits"}
ATTEMPT_2 = {"new_dependency": None, "summary": "limits table in code; post the charge directly", "source": '''
LIMITS = {"GBP": 15.0, "INR": 500.0, "EUR": 18.0}
def classify(currency, invoice, paid):
    short = float(invoice - paid)
    if short == 0:
        return {"kind": "exact", "adj": 0.0, "account": None}
    if 0 < short <= LIMITS.get(currency, -1):
        return {"kind": "charge", "adj": short, "account": "7820"}
    return {"kind": "exception", "adj": 0.0, "account": None}
def post(line, result):
    Adjustment.objects.create(customer_id=line.customer, account="7820", amount=result["adj"])
'''}
ATTEMPT_3 = {"new_dependency": None, "summary": "Decimal limits from spec; post through posting.api", "source": '''
from decimal import Decimal
LIMITS = {"GBP": Decimal("15.00"), "INR": Decimal("500.00"), "EUR": Decimal("18.00")}
ZERO = Decimal("0.00")
def classify(currency, invoice, paid):
    short = invoice - paid
    if short == 0:
        return {"kind": "exact", "adj": ZERO, "account": None}
    if ZERO < short <= LIMITS.get(currency, Decimal("-1")):
        return {"kind": "charge", "adj": short, "account": "7820"}
    return {"kind": "exception", "adj": ZERO, "account": None}
def post(line, result, run_id):
    from posting.api import post_adjustment
    return post_adjustment(customer_id=line.customer, invoice_no=line.invoice, account="7820",
                           amount=result["adj"], idempotency_key=f"{run_id}:adj:{line.id}", reason="SEPA charge")
'''}
ATTEMPTS = [ATTEMPT_1, ATTEMPT_2, ATTEMPT_3]
TOKENS = [(61_000, 2_400, 140_000), (48_000, 3_900, 210_000), (52_000, 4_600, 230_000)]  # fresh in, out, cache read


def compile_candidate(src):
    ns = {}
    exec(compile(src, PATH, "exec"), ns)
    return ns["classify"]


def run_examples(classify):
    fails = []
    for eid, cur, inv, paid, want in EXAMPLES:
        if classify(cur, Decimal(inv), Decimal(paid))["kind"] != want:
            fails.append(eid)
    return fails


def gen_case(rng):
    cur = rng.choice(["GBP", "INR", "EUR"])
    inv = Decimal(rng.randrange(1_000, 900_000)) / 100
    short = rng.choice([Decimal(0), Decimal(rng.randrange(1, 3_000)) / 100, Decimal(rng.randrange(-500, 0)) / 100,
                        NEW_LIMITS[cur], NEW_LIMITS[cur] + Decimal("0.01")])
    return cur, inv, inv - short


def run_invariants(classify, n=2000, seed=3307):
    """I-1 conservation, I-2 Decimal to the penny, I-3 7820 only for charges, I-4 GBP/INR unchanged vs the old rule."""
    rng, broken = random.Random(seed), {"I-1": 0, "I-2": 0, "I-3": 0, "I-4": 0}
    for _ in range(n):
        cur, inv, paid = gen_case(rng)
        got = classify(cur, inv, paid)
        if got["kind"] == "charge" and paid + Decimal(str(got["adj"])) != inv:
            broken["I-1"] += 1
        if not isinstance(got["adj"], Decimal) or got["adj"] != got["adj"].quantize(Decimal("0.01")):
            broken["I-2"] += 1
        if (got["account"] == "7820") != (got["kind"] == "charge"):
            broken["I-3"] += 1
        if cur != "EUR" and got["kind"] != oracle(cur, inv, paid, OLD_LIMITS)["kind"]:
            broken["I-4"] += 1
    return {k: v for k, v in broken.items() if v}


# ---------------------------------------------------------------- the October payments and the replay suite
def october_payments(seed=1307):
    rng = random.Random(seed)
    rows = []
    for i in range(23):
        inv = Decimal(rng.randrange(18_000, 640_000)) / 100
        charge = Decimal(rng.choice([150, 250, 250, 300, 350, 500, 700]) ) / 100
        rows.append({"id": f"SL-{77100 + i}", "invoice": f"INV-C1307-{1040 + i}", "customer": CUSTOMER,
                     "currency": "EUR", "amount": inv, "paid": inv - charge})
    return rows


def suite(seed=1140, n=1140):
    rng = random.Random(seed)
    return [gen_case(rng) for _ in range(n)]


class Line:
    def __init__(self, row):
        self.__dict__.update(row)


def walk(crash_after=14):
    clock = telemetry.VirtualClock(0)
    spans = telemetry.ListExporter()
    tracer = telemetry.Tracer("kestrel-delivery", clock, spans, seed=3307)
    trace_id = hashlib.sha256(f"kestrel-change:{TICKET}".encode()).hexdigest()[:32]
    trail, out, cost = auditlog.Trail(), [], []

    def log(ts, actor, obo, action, evidence):
        trail.append(ts, actor, obo, action, TICKET, CHARTER, evidence)

    def step(name, minutes, **attrs):
        clock.advance_ms(minutes * 60_000)
        return tracer.span(name, attributes=attrs)

    with tracer.span("change KES-3307", attributes={"kestrel.ticket": TICKET}, trace_id=trace_id):
        # 1. intake
        with step("intake.contract", 95, **{"kestrel.owner": "sam"}):
            s1, w1, i1 = contract_lint.lint(CONTRACT_V1)
            s2, w2, i2 = contract_lint.lint(CONTRACT_V2)
        out.append(f"1 intake    contract v1 {s1}/100 ({len(i1)} issues) -> v2 {s2}/100 ({len(i2)} issues, {w2} words)")
        log("2031-11-03T10:12", "agent:support:51c0", "priyanka", "request.triage", "support thread T-88412 -> product")
        log("2031-11-04T09:30", "sam", None, "contract.sign", f"contract v2, lint {s2}/100, D-11 signed by tom")

        # 2. charter cascade for the path the change touches
        with step("charter.resolve", 1):
            pin, how = rulepack.policy_at("ledgerd", date(2031, 11, 4))
            resolved, refused, dups = rulepack.resolve("ledgerd", pin)
            live = sorted(r for r, v in resolved.items() if rulepack.applies(v[3], "ledgerd", PATH))
            dark = sorted(r for r, v in resolved.items() if not rulepack.applies(v[3], "ledgerd", PATH))
        out.append(f"2 charter   ledgerd pin {pin} ({how}); {len(live)} rules reach {PATH}; not reaching it: {', '.join(dark)}")

        # 3. dispatch against the launcher's personal limit (kestrel-charter/people, Ch29)
        limits = {"solo importer": 3, "autopilot": 5, "paired money path": 2}
        in_flight = 1
        ok = in_flight + 1 <= limits["paired money path"]
        out.append(f"3 dispatch  divya, paired money path: {in_flight} in flight, limit {limits['paired money path']} -> "
                   f"{'dispatched' if ok else 'held'}")
        log("2031-11-04T10:05", "divya", None, "session.launch", "kflow dispatch, mode paired, limit 2, in flight 1")

        # 4. bounded attempts under one item budget
        budget = budget_guard.ItemBudget(gbp=6.0, tokens=2_000_000, minutes=90, attempts=3)
        agent = "agent:matching:c4e1"
        state = {("launcher", "ledgerd:" + PATH): "divya"}
        winner = None
        for n, (att, (fin, tout, cread)) in enumerate(zip(ATTEMPTS, TOKENS), 1):
            gbp = prices.call_cost("large", fin, tout, cache_read=cread)
            budget.spend(gbp=gbp, tokens=fin + tout + cread, minutes=14, attempts=1)
            cost.append(("agent attempt %d" % n, fin, tout, cread, gbp))
            with step(f"agent.attempt.{n}", 14, **{"gen_ai.request.model": "large@2030-04",
                                                    "gen_ai.usage.input_tokens": fin + cread,
                                                    "gen_ai.usage.output_tokens": tout}):
                findings = []
                if att["new_dependency"]:
                    req = {"principal": agent, "on_behalf_of": "divya", "action": "deps.introduce",
                           "resource": "ledgerd", "unattended": False}
                    verdict = policy.decide(req, state)
                    gate = depcheck.check(att["new_dependency"], None)
                    findings.append(f"policy {verdict[0]} ({verdict[2]}); dependency gate {gate[0]}: {gate[1][0]}")
                else:
                    lint = kl007.lint_source(att["source"], "ledgerd/" + PATH)
                    if lint:
                        findings.append(f"KL007 x{len(lint)}")
                    classify = compile_candidate(att["source"])
                    fails = run_examples(classify)
                    findings.append(f"examples {len(EXAMPLES) - len(fails)}/{len(EXAMPLES)}")
                    inv = run_invariants(classify)
                    findings.append("invariants " + (", ".join(f"{k} broken {v}" for k, v in inv.items()) or "4/4 hold"))
                    if not lint and not fails and not inv:
                        winner = classify
            out.append(f"4 attempt {n} {att['summary']}: " + "; ".join(findings) + f"  (GBP {gbp:.2f})")
            log(["2031-11-04T10:24", "2031-11-04T10:51", "2031-11-04T11:38"][n - 1], agent, "divya", "attempt", "; ".join(findings))
            if winner:
                break
        out.append(f"  budget    used GBP {budget.used['gbp']:.2f} of {budget.cap['gbp']:.2f}, "
                   f"{budget.used['tokens']:,} tokens, {budget.used['attempts']} of {budget.cap['attempts']} attempts")
        pr = policy.decide({"principal": agent, "on_behalf_of": "divya", "action": "pr.open",
                            "resource": "ledgerd:" + PATH}, state)
        log("2031-11-04T12:02", agent, "divya", "pr.open", f"PR #3961, policy {pr[0]} {pr[1]} ({pr[2]}), evidence 6/6")

        # 5. eval: the replay suite and the October payments
        with step("ci.eval", 41):
            cases = suite()
            diffs = sum(1 for c, i, p in cases if c != "EUR" and winner(c, i, p)["kind"] != oracle(c, i, p, OLD_LIMITS)["kind"])
            eur = [(c, i, p) for c, i, p in cases if c == "EUR"]
            agree = sum(1 for c, i, p in eur if winner(c, i, p) == oracle(c, i, p, NEW_LIMITS))
            lo, hi = evalkit.wilson(agree, len(eur))
            octo = october_payments()
            matched = sum(1 for r in octo if winner("EUR", r["amount"], r["paid"])["kind"] == "charge")
        out.append(f"5 eval      suite {len(cases)} lines: GBP/INR differences {diffs}; EUR agreement {agree}/{len(eur)} "
                   f"(95% CI {lo:.3f}-{hi:.3f}); October replay {matched}/23 matched")
        log("2031-11-04T12:44", "ci", None, "gates.pass", f"CI run 104377, suite diffs {diffs}, October {matched}/23")

        # 6. review: two approvals on a money path, and the launcher may not be one of them
        votes = []
        for who in ("divya", "tom", "priyanka"):
            v = policy.decide({"principal": who, "action": "pr.approve", "resource": "ledgerd:" + PATH}, state)
            votes.append(f"{who} {v[0]} ({v[2]})")
        with step("review", 26 * 60):
            pass
        out.append("6 review    " + "; ".join(votes))
        log("2031-11-05T09:40", "tom", None, "review.approve", "explain-back 11 min; path owner")
        log("2031-11-05T11:15", "priyanka", None, "review.approve", "examples re-read against D-11")
        log("2031-11-05T11:20", "tom", None, "pr.merge", "merge 4be71d0")

        # 7. the flag is configuration that changes money-path behaviour: a reviewed change of its own
        fstate = {("launcher", "ledgerd:config/flags/eur_charge_limit.yaml"): "sam"}
        fopen = policy.decide({"principal": "agent:config:2a9", "on_behalf_of": "sam", "action": "pr.open",
                               "resource": "ledgerd:config/flags/eur_charge_limit.yaml"}, fstate)
        fsam = policy.decide({"principal": "sam", "action": "pr.approve",
                              "resource": "ledgerd:config/flags/eur_charge_limit.yaml"}, fstate)
        frahul = policy.decide({"principal": "rahul", "action": "pr.approve",
                                "resource": "ledgerd:config/flags/eur_charge_limit.yaml"}, fstate)
        out.append(f"7 flag      eur_charge_limit=C1307: open {fopen[0]} {fopen[1]}; sam approve {fsam[0]} ({fsam[2]}); "
                   f"rahul approve {frahul[0]}")
        log("2031-11-05T15:30", "rahul", None, "config.approve", "flag eur_charge_limit on for C1307 only")
        log("2031-11-05T16:02", "deploy", None, "deploy.prod", "release 2031.11.05-3")

        # 8. rematch October: 23 adjustments through an effect store, with the worker drained mid-run
        store, ledger = effects.EffectStore(), []

        def post(payload, key):
            ledger.append(key)
            return {"adjustment": f"ADJ-{len(ledger):05d}", "amount": payload["amount"]}

        hows = {}
        with step("rematch", 6):
            for attempt in (1, 2):
                for k, r in enumerate(octo):
                    if attempt == 1 and k == crash_after:
                        break  # Rahul's patch window drains the worker (Ch18); the run is resumed from the top
                    res = winner("EUR", r["amount"], r["paid"])
                    key = effects.business_key(CUSTOMER, r["id"], "adj:7820")
                    payload = {"customer": CUSTOMER, "invoice": r["invoice"], "amount": str(res["adj"]), "reason": "SEPA charge"}
                    _, how = store.execute(key, payload, ["customer", "invoice", "amount"], post, run=f"r{attempt}")
                    hows[(attempt, how)] = hows.get((attempt, how), 0) + 1
        store.db.close()
        total = sum(Decimal(r["amount"] - r["paid"]) for r in octo)
        out.append(f"8 rematch   run 1 stopped after {crash_after}; run 2: {hows.get((2, 'replayed'), 0)} replayed, "
                   f"{hows.get((2, 'executed'), 0)} executed; ledger rows {len(ledger)} (EUR {total} to 7820), "
                   f"duplicates {len(ledger) - len(set(ledger))}")
        log("2031-11-06T06:40", "agent:rematch:0b2", "rahul", "rematch", f"{len(ledger)} adjustments, 0 duplicates")
        trail.anchor("2031-11-06")

    # 9. what it cost, where the time went, and whether the record holds
    agent_gbp = sum(c[4] for c in cost)
    gate_gbp = prices.call_cost("mid", 9_000, 1_200) * 3 + prices.call_cost("small", 30_000, 600) * 2  # reviewer + explainer
    out.append(f"9 trace     {len(spans.spans)} spans in trace {trace_id[:12]}..; agent GBP {agent_gbp:.2f}, "
               f"reviewer+explainer GBP {gate_gbp:.2f}")
    ok, seq, why = trail.verify()
    out.append(f"  trail     {len(trail.rows)} rows, verify: {why}; evidence pack for {TICKET}: {len(trail.pack(TICKET))} rows")
    return out, trail, spans, ledger, winner


if __name__ == "__main__":
    lines, trail, spans, ledger, winner = walk()
    print("\n".join(lines))
    trail.rows[4]["evidence"] = trail.rows[4]["evidence"].replace("KL007 x1; ", "")   # someone tidies the record
    print("  tamper    edit row 5 ->", trail.verify())
