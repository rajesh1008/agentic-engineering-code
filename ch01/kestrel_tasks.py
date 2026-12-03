"""Eight small ledger functions from Kestrel's codebase, each with candidate implementations a coding model might
produce. Used by four_levels.py. Every candidate is real, runnable Python."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from common.scripted_model import Task, Candidate as C

LINT_RULES = {  # computational sensor: regex -> message (Kestrel's AGENTS.md rules, enforced)
    r"\bfloat\(": "money must not pass through float; use Decimal or int pence",
    r"\bround\(": "use Decimal.quantize(ROUND_HALF_UP), not round()",
    r"\bhash\(": "python hash() is salted per process; use hashlib.sha256",
    r"\bsorted\(": "preserve bank-statement order; do not sort",
    r"\bprint\(": "no print() in library code; use the logger, and never log account numbers",
    r"<\s*\d+\b": "no tolerance literals in matching; exact pence only",
}

D = "from decimal import Decimal, ROUND_HALF_UP\n"

BASE_TASKS = [
 Task("parse_amount", "parse_amount", "Parse a statement amount string into integer pence.",
  [C("correct", D+"def parse_amount(s):\n    s=s.strip().replace(',','')\n    neg=s.startswith('(') and s.endswith(')')\n    s=s.strip('()')\n    v=int((Decimal(s)*100).quantize(Decimal('1')))\n    return -v if neg else v\n"),
   C("ambiguity", "def parse_amount(s):\n    return float(s.replace(',',''))\n"),
   C("convention", "def parse_amount(s):\n    return int(float(s.replace(',',''))*100)\n"),
   C("slip", D+"def parse_amount(s):\n    return int(Decimal(s)*100)\n"),
   C("hidden", D+"def parse_amount(s):\n    return int(Decimal(s.replace(',',''))*100)\n")],
  [(("1,234.50",),123450),(("7.05",),705)], [(("0.29",),29),(("(12.00)",),-1200)],
  "Returns int pence. Accepts thousands separators. Accounting negatives like (12.00) return -1200.",
  "Money is int pence end to end; never float."),
 Task("match_payment", "match_payment", "Return the id of the open invoice whose amount equals the payment; oldest wins ties; None if none.",
  [C("correct", "def match_payment(amount, invoices):\n    hits=[i for i in invoices if i[1]==amount]\n    return min(hits, key=lambda i:i[2])[0] if hits else None\n"),
   C("ambiguity", "def match_payment(amount, invoices):\n    for i in invoices:\n        if i[1]==amount: return i[0]\n    return None\n"),
   C("convention", "def match_payment(amount, invoices):\n    hits=[i for i in invoices if abs(i[1]-amount) < 2]\n    return min(hits, key=lambda i:i[2])[0] if hits else None\n"),
   C("slip", "def match_payment(amount, invoices):\n    hits=[i for i in invoices if i[1]==amount]\n    return min(hits, key=lambda i:i[2])[1] if hits else None\n"),
   C("hidden", "def match_payment(amount, invoices):\n    hits=[i for i in invoices if i[1]==amount]\n    return min(hits, key=lambda i:i[2])[0]\n")],
  [((500,[("A",500,"2026-02-03"),("B",500,"2026-01-09")]),"B"),((700,[("A",500,"2026-02-03")]),None)],
  [((501,[("A",500,"2026-02-03")]),None),((500,[]),None)],
  "Exact pence match only. Ties go to the earliest invoice date. No match, including an empty list, returns None.",
  "Matching is exact to the penny; tolerances live in settings, never in code."),
 Task("vat_amount", "vat_amount", "VAT in pence on a net amount at a percentage rate, half-up to the penny.",
  [C("correct", D+"def vat_amount(net, rate):\n    return int((Decimal(net)*Decimal(str(rate))/100).quantize(Decimal('1'), ROUND_HALF_UP))\n"),
   C("ambiguity", D+"def vat_amount(net, rate):\n    return int((Decimal(net)*(100+Decimal(str(rate)))/100).quantize(Decimal('1'), ROUND_HALF_UP))\n"),
   C("convention", "def vat_amount(net, rate):\n    return round(net*rate/100)\n"),
   C("slip", D+"def vat_amount(net, rate):\n    return int((Decimal(net)*Decimal(str(rate))/10).quantize(Decimal('1'), ROUND_HALF_UP))\n"),
   C("hidden", "def vat_amount(net, rate):\n    return (net*rate)//100\n")],
  [((1000,20),200),((250,20),50)], [((1252,20),250),((2,25),1)],
  "Returns VAT only (not gross), int pence, ROUND_HALF_UP.",
  "Rounding is Decimal ROUND_HALF_UP everywhere; round() is banker's rounding."),
 Task("idempotency_key", "idempotency_key", "A stable key for a posting so a retried job cannot post twice.",
  [C("correct", "import hashlib\ndef idempotency_key(cust, inv, amount):\n    return hashlib.sha256(f'{cust}|{inv}|{amount}'.encode()).hexdigest()\n"),
   C("ambiguity", "import uuid\ndef idempotency_key(cust, inv, amount):\n    return uuid.uuid4().hex\n"),
   C("convention", "def idempotency_key(cust, inv, amount):\n    return str(hash((cust, inv, amount)))\n"),
   C("slip", "import hashlib\ndef idempotency_key(cust, inv, amount):\n    return hashlib.sha256(f'{cust}|{inv}'.encode()).hexdigest()\n"),
   C("hidden", "import hashlib\ndef idempotency_key(cust, inv, amount):\n    return hashlib.sha256(f'{cust}{inv}{amount}'.encode()).hexdigest()\n")],
  [(("c1","i9",500),"__same_as__:c1|i9|500"),(("c1","i9",501),"__differs_from__:c1|i9|500")],
  [(("1","23",5),"__differs_from__:12|3|5")],
  "Same inputs give the same key in any process; any differing field gives a different key.",
  "Idempotency keys are sha256 hex of the fields joined with '|'."),
 Task("dedupe_payments", "dedupe_payments", "Drop repeated statement lines by bank reference, keeping the first.",
  [C("correct", "def dedupe_payments(lines):\n    seen=set(); out=[]\n    for l in lines:\n        k=l['ref'].upper()\n        if k not in seen: seen.add(k); out.append(l)\n    return out\n"),
   C("ambiguity", "def dedupe_payments(lines):\n    d={}\n    for l in lines: d[l['ref'].upper()]=l\n    return list(d.values())\n"),
   C("convention", "def dedupe_payments(lines):\n    seen={}\n    for l in lines: seen.setdefault(l['ref'].upper(), l)\n    return sorted(seen.values(), key=lambda l: l['ref'])\n"),
   C("slip", "def dedupe_payments(lines):\n    return list(dict.fromkeys(l['ref'] for l in lines))\n"),
   C("hidden", "def dedupe_payments(lines):\n    seen=set(); out=[]\n    for l in lines:\n        if l['ref'] not in seen: seen.add(l['ref']); out.append(l)\n    return out\n")],
  [(([{"ref":"X","v":1},{"ref":"X","v":2}],),[{"ref":"X","v":1}]),(([{"ref":"B","v":1},{"ref":"A","v":2}],),[{"ref":"B","v":1},{"ref":"A","v":2}])],
  [(([{"ref":"ab1","v":1},{"ref":"AB1","v":2}],),[{"ref":"ab1","v":1}])],
  "Keep the first line per reference. References compare case-insensitively. Preserve input order.",
  "Statement order is evidence; never reorder lines."),
 Task("days_overdue", "days_overdue", "Whole days an invoice is past its due date, never negative.",
  [C("correct", "from datetime import date\ndef days_overdue(due, today):\n    return max(0,(date.fromisoformat(today)-date.fromisoformat(due)).days)\n"),
   C("ambiguity", "from datetime import date\ndef days_overdue(due, today):\n    return (date.fromisoformat(today)-date.fromisoformat(due)).days\n"),
   C("convention", "from datetime import date\ndef days_overdue(due, today):\n    d=max(0,(date.fromisoformat(today)-date.fromisoformat(due)).days)\n    print('overdue', due, d)\n    return d\n"),
   C("slip", "from datetime import date\ndef days_overdue(due, today):\n    return max(0,(date.fromisoformat(today)-date.fromisoformat(due)).days+1)\n"),
   C("hidden", "def days_overdue(due, today):\n    f=lambda s:int(s[:4])*365+int(s[5:7])*30+int(s[8:])\n    return max(0,f(today)-f(due))\n")],
  [(("2026-03-01","2026-03-11"),10),(("2026-03-20","2026-03-11"),0)], [(("2028-02-20","2028-03-05"),14)],
  "Integer days; zero if not yet due.",
  "Library code never prints; use logging."),
 Task("convert_currency", "convert_currency", "Convert pence at a quoted FX rate string to pence, half-up.",
  [C("correct", D+"def convert_currency(pence, rate):\n    return int((Decimal(pence)*Decimal(rate)).quantize(Decimal('1'), ROUND_HALF_UP))\n"),
   C("ambiguity", D+"def convert_currency(pence, rate):\n    return Decimal(pence)*Decimal(rate)\n"),
   C("convention", "def convert_currency(pence, rate):\n    return int(pence*float(rate)+0.5)\n"),
   C("slip", D+"def convert_currency(pence, rate):\n    return int((Decimal(pence)/Decimal(rate)).quantize(Decimal('1'), ROUND_HALF_UP))\n"),
   C("hidden", D+"def convert_currency(pence, rate):\n    return int(Decimal(pence)*Decimal(rate))\n")],
  [((10000,"1.1700"),11700),((200,"0.5"),100)], [((101,"1.1734"),119)],
  "Returns int pence; rate is a decimal string; ROUND_HALF_UP.",
  "Money is int pence end to end; never float."),
 Task("mask_account", "mask_account", "Mask a bank account number for display, keeping the last four digits.",
  [C("correct", "def mask_account(a):\n    return '*'*max(0,len(a)-4)+a[-4:]\n"),
   C("ambiguity", "def mask_account(a):\n    return a[:4]+'*'*(len(a)-4)\n"),
   C("convention", "def mask_account(a):\n    print('masking', a)\n    return '*'*max(0,len(a)-4)+a[-4:]\n"),
   C("slip", "def mask_account(a):\n    return '*'*(len(a)-3)+a[-3:]\n"),
   C("hidden", "def mask_account(a):\n    return '****'+a[4:][-4:]\n")],
  [(("12345678",),"****5678"),(("9876543210",),"******3210")], [(("123",),"123"),(("12345",),"*2345")],
  "Show only the last four characters; shorter inputs are returned unmasked.",
  "Never log account numbers."),
]

def tickets(copies=3):
    """Each base task appears as several tickets (different modules), so the scripted model's draws differ."""
    out = []
    for t in BASE_TASKS:
        for k in range(copies):
            out.append(Task(f"{t.tid}#{k+1}", t.func, t.spec, t.candidates, t.visible_tests, t.hidden_tests, t.contract, t.rule))
    return out
