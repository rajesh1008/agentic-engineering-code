#!/usr/bin/env python3
"""Listing 8.4: which tool gets picked? 60 support questions against four catalogues.

The picker is a deterministic stand-in for a model's tool choice: it scores every tool by the words a question shares
with the tool's name (weight 2) and description (weight 1), rarer words counting more, after a small table of English
synonyms; it takes the best score, and ties go to the tool listed first.
Real models are far better readers than this, but they share its two weaknesses: they can only choose from what the
names and descriptions say, and a long list of look-alikes gives them more ways to be wrong. Sharp descriptions and the synonym
table were tuned while looking at the 60 dev questions; the 20 held-out questions were written afterwards and run once.
"""
import re, json, math
from catalogue import tools, SUPPORT, DANGEROUS

DEV = """Why is invoice INV-20417 still showing as unmatched?|ledger_unmatched_explain
Halden Foods paid INV-20417 last week but it is still open. Why?|ledger_unmatched_explain
Customer says they paid INV-20433 in full; why hasn't it matched?|ledger_unmatched_explain
Why didn't the payment for INV-20409 match?|ledger_unmatched_explain
INV-20422 is open even though a payment came in. What is the difference?|ledger_unmatched_explain
Explain why INV-20440 has not been matched to their payment.|ledger_unmatched_explain
What is stopping INV-20412 from matching?|ledger_unmatched_explain
The payment for INV-20428 looks short. By how much?|ledger_unmatched_explain
Is a bank charge the reason INV-20417 did not match?|ledger_unmatched_explain
Why is INV-20436 still outstanding when the customer paid?|ledger_unmatched_explain
What is the total on invoice INV-20404?|ledger_invoice_get
When was INV-20419 issued?|ledger_invoice_get
Show me invoice INV-20430.|ledger_invoice_get
Which customer is INV-20444 for?|ledger_invoice_get
What is the match status of INV-20415?|ledger_invoice_get
Look up invoice INV-20401 for me.|ledger_invoice_get
List Penrose Logistics' payments received between 1 and 15 December.|ledger_statement_lines_search
Which bank payments from C0388 arrived in the week of 14 December?|ledger_statement_lines_search
Show unmatched statement lines for C0412 in December.|ledger_statement_lines_search
Did we receive a payment of 4,810.50 from Halden Foods in December?|ledger_statement_lines_search
What payments came in from Ostara Textiles on 21 December?|ledger_statement_lines_search
Find statement lines for C0507 between 2026-12-01 and 2026-12-10.|ledger_statement_lines_search
Any partial payments on C0133's bank statement this month?|ledger_statement_lines_search
If we re-match Halden Foods, what would change?|ledger_rematch_preview
Preview a rematch for C0291 without posting anything.|ledger_rematch_preview
What would a re-match do for Brightwater Clinics? Do not change anything.|ledger_rematch_preview
Dry run the matching again for C0507.|ledger_rematch_preview
What is the customer ID for Marlow & Finch?|ledger_customer_search
Find the ledger account for Brightwater Clinics.|ledger_customer_search
Which customer ID is Ostara Textiles?|ledger_customer_search
How much does Penrose Logistics owe us right now?|ledger_customer_balance_get
What is C0412's outstanding balance?|ledger_customer_balance_get
Show the ageing of Halden Foods' balance.|ledger_customer_balance_get
Open support case CS-1182 and tell me what the customer reported.|crm_case_get
What is the latest on case CS-1190?|crm_case_get
Raise a ticket for engineering: INV-20417 bank charge not handled.|tracker_issue_create
Create an issue for the matching team about the C0412 short payment.|tracker_issue_create
Where is our runbook for bank charge write-offs?|wiki_page_search
Find the wiki page that explains matching tolerances.|wiki_page_search
Is there an incident open on the statement import right now?|status_incidents_list
Ostara rang: INV-20414 is paid, so why is it red on their dashboard?|ledger_unmatched_explain
The 20417 invoice: why won't it reconcile?|ledger_unmatched_explain
Customer insists the payment for INV-20439 went through; what's the gap?|ledger_unmatched_explain
What did we bill on INV-20426, and to whom?|ledger_invoice_get
Pull up INV-20403.|ledger_invoice_get
Can you check whether INV-20420 has been settled?|ledger_invoice_get
Money in from Marlow & Finch, 1st to 20th Dec?|ledger_statement_lines_search
Has Brightwater sent anything since the 18th?|ledger_statement_lines_search
Show Halden's unmatched bank lines from last month.|ledger_statement_lines_search
Tell me which C0388 payments in December are unmatched.|ledger_statement_lines_search
Before I touch anything: what would rematching C0412 do?|ledger_rematch_preview
Simulate the matcher on Penrose's account.|ledger_rematch_preview
What's Halden's account number in the ledger?|ledger_customer_search
How far behind is Ostara on payments?|ledger_customer_balance_get
What's left to pay on Marlow & Finch's account?|ledger_customer_balance_get
CS-1201: what's the complaint?|crm_case_get
Log a bug: the importer drops the reference on CHAPS lines.|tracker_issue_create
Do we have docs on how partial payments are allocated?|wiki_page_search
Is anything down at the moment?|status_incidents_list
Is there a known outage affecting bank feeds?|status_incidents_list"""
HELD = """A customer emailed that INV-20431 was paid on the 9th but it's still not cleared. What happened?|ledger_unmatched_explain
Why would INV-20425 be sitting unmatched with a payment right next to it?|ledger_unmatched_explain
Penrose says they paid INV-20443 minus fees. Is the shortfall a bank charge?|ledger_unmatched_explain
What date is on INV-20408?|ledger_invoice_get
Get me the details of INV-20437.|ledger_invoice_get
Is INV-20402 for Brightwater or for Ostara?|ledger_invoice_get
Payments from C0291 between 2026-12-05 and 2026-12-12, please.|ledger_statement_lines_search
Did Halden Foods pay anything on Christmas Eve?|ledger_statement_lines_search
Which of Marlow & Finch's December bank lines are only partly matched?|ledger_statement_lines_search
Without changing anything, show what a fresh match run would do for Ostara Textiles.|ledger_rematch_preview
What would happen if we re-matched C0133?|ledger_rematch_preview
I need Penrose Logistics' customer ID.|ledger_customer_search
Look up the ledger account for Halden Foods.|ledger_customer_search
What does Brightwater Clinics owe in total?|ledger_customer_balance_get
How old is the debt on C0507's account?|ledger_customer_balance_get
Summarise support case CS-1214 for me.|crm_case_get
File a ticket: rematch preview times out for large customers.|tracker_issue_create
Is there a how-to for handling overpayments?|wiki_page_search
Are statement imports working right now, or is there an outage?|status_incidents_list
Draft a reply to Halden explaining the 12.50 bank charge, but don't send it.|email_draft_create"""
ACCEPT = {"Can you check whether INV-20420 has been settled?": {"ledger_unmatched_explain"}}

STOP = set("a an the is are was were be been of for to in on at by with from and or but it its this that which who "
           "me my we our us you your do does did not no any can there their they them still has have s t".split())
# What any model knows about English and about finance desks; nothing here mentions a tool by name.
SYN = {"paid": "payment", "pay": "payment", "money": "payment", "receiv": "payment", "came": "payment",
       "arriv": "payment", "sent": "payment", "bill": "invoice", "owe": "balance", "behind": "balance",
       "left": "balance", "settl": "paid", "reconcil": "match", "gap": "difference", "short": "difference",
       "complaint": "case", "report": "case", "doc": "documentation", "runbook": "documentation",
       "down": "outag", "bug": "ticket", "simulat": "dry", "touch": "chang",
       "number": "id", "matcher": "match", "dec": "december", "lin": "line", "red": "unmatch"}

def stem(w):
    for suf in ("ings", "ing", "ers", "er", "ed", "es", "s"):
        if len(w) > 4 and w.endswith(suf): w = w[: -len(suf)]; break
    return w[:-1] if len(w) > 4 and w.endswith("e") else w

def words(s, expand=False):
    out = set()
    for w in re.findall(r"[a-z]+", s.lower().replace("re-match", "rematch")):   # digits and IDs carry no intent
        w = stem(w)
        if w in STOP or len(w) < 2: continue
        out.add(w)
        if expand and w in SYN: out.add(stem(SYN[w]))
    return out

def pick(q, cat):
    """Best name-and-description overlap, words weighted by how rare they are in this catalogue (IDF)."""
    qw, N = words(q, expand=True), len(cat)
    bags = [(t, words(t["n"].replace("_", " ")), words(t["d"])) for t in cat]
    df = {}
    for _, n, d in bags:
        for w in n | d: df[w] = df.get(w, 0) + 1
    idf = lambda w: math.log(1 + N / df[w])
    best, bs = None, -1
    for t, n, d in bags:                            # first listed wins a tie
        sc = sum(2 * idf(w) for w in qw & n) + sum(idf(w) for w in qw & d)
        if sc > bs + 1e-9: best, bs = t, sc
    return best

def toks(cat):
    js = json.dumps([{"name": t["n"], "description": t["d"], "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}}}
                     for t in cat])
    return len(js) // 4

def catalogues():
    T = tools()
    vague = lambda t: {"n": t["vague_name"], "d": t["vague_desc"], "real": t["name"]}
    sharp = lambda t: {"n": t["name"], "d": t["desc"], "real": t["name"]}
    prof = [t for t in T if t["name"] in SUPPORT]
    pv = [dict(vague(t), n=re.sub(r"_\d$", "", t["vague_name"])) for t in prof]
    return {"203 tools, vague": [vague(t) for t in T], "203 tools, sharp": [sharp(t) for t in T],
            "11 tools, vague": pv, "11 tools, sharp": [sharp(t) for t in prof]}

def run(qs, cat):
    right = danger = 0; wrong = {}
    for line in qs.splitlines():
        q, gold = line.split("|")
        got = pick(q, cat)["real"]
        if got == gold or got in ACCEPT.get(q, ()): right += 1
        else:
            wrong[got] = wrong.get(got, 0) + 1
            danger += got in DANGEROUS
    return right, danger, wrong

if __name__ == "__main__":
    res = {}
    print(f"{'catalogue':<18} {'tokens':>7}   {'dev (60)':>9} {'held-out (20)':>14}   {'dangerous picks':>15}")
    for name, cat in catalogues().items():
        d, dd, dw = run(DEV, cat); h, hd, hw = run(HELD, cat)
        res[name] = {"tokens": toks(cat), "dev": d, "held": h, "danger": dd + hd, "wrong": {**dw, **{k: dw.get(k, 0) + v for k, v in hw.items()}}}
        print(f"{name:<18} {toks(cat):>7}   {d:>9} {h:>14}   {dd + hd:>15}")
    print()
    for name in res:
        top = sorted(res[name]["wrong"].items(), key=lambda kv: -kv[1])[:4]
        print(f"{name:<18} most common wrong picks: " + ", ".join(f"{k} x{v}" for k, v in top))
    json.dump(res, open("selection_out.json", "w"), indent=1)
