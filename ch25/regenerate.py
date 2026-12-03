"""Listing 25.6: regenerate the links module from its specification several times and backtest each (Chapter 25).

Live lab: calls a model through code-repo/ch06/skillcraft/llm.py (ANTHROPIC_API_KEY from the
environment; LAB_MODEL overrides the model). Each generated module is run against an archive of
links issued by the reference implementation (links.py). Outputs differ from run to run.
usage: python3 regenerate.py [runs_per_spec]
"""
import collections, datetime, os, random, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "ch06", "skillcraft"))
import links  # reference implementation

SECRET = "not-a-real-secret"
DAYS = ("2030-07-01", "2030-07-20", "2030-07-31")

SPEC = """Write a Python module (standard library only) with two functions.

make_link(customer, invoice, expires, secret) -> str
  value = f"{customer}:{invoice}:{expires}"   (expires is an ISO date string, e.g. "2030-07-31")
  key   = hashlib.sha256(("kestrel.links" + secret).encode()).digest()
  sig   = hmac.new(key, value.encode(), "sha256").hexdigest()
  return f"{value}:{sig}"

check_link(token, today, secret) -> str
  Split the token into customer, invoice, expires, sig on the LAST three colons.
  If expires < today (ISO string comparison) return "expired".
  Return "ok" if sig matches the sha256 signature above.
  Links issued before the upgrade were signed with sha1 in both places (hashlib.sha1 for the key,
  "sha1" for the HMAC). Accept a sha1 signature only while today <= "2030-07-30".
  Otherwise return "bad signature". Compare signatures in constant time.
{case}
Examples:
  check_link(make_link("C0001", "INV-00001", "2030-07-31", "s"), "2030-07-01", "s") == "ok"
  check_link(make_link("C0001", "INV-00001", "2030-06-30", "s"), "2030-07-01", "s") == "expired"
  a token whose customer was changed after signing -> "bad signature"

Reply with the module only, in one ```python block."""
LOOSE = """Write a Python module (standard library only) for signed remittance-upload links.

make_link(customer, invoice, expires, secret) -> str returns a token carrying the customer reference,
the invoice reference and the expiry date (ISO string), signed with HMAC-SHA256 using the secret and
the salt "kestrel.links".
check_link(token, today, secret) -> str returns "ok", "expired" (expiry before today) or
"bad signature". Links issued before 1 July 2030 were signed with SHA-1 instead; accept those until
30 July 2030 inclusive.

Reply with the module only, in one ```python block."""
CASE = ("  Tokens are case-sensitive: customer and invoice references are used exactly as given;"
        " never normalise their case.\n")


def archive(seed=2030):
    """Links in customers' inboxes on 1 July 2030: June links signed sha1 (6.2), July links sha256,
    some invoice references in lower case (as the 2019 links were), plus tampered and expired ones."""
    rnd = random.Random(seed)
    out = []
    for n in range(300):
        day = datetime.date(2030, 6, 1) + datetime.timedelta(days=rnd.randrange(50))
        version = "6.2" if day < datetime.date(2030, 7, 1) else "2028"
        inv = f"inv-{rnd.randrange(10**5):05d}" if rnd.random() < 0.2 else f"INV-{rnd.randrange(10**5):05d}"
        valid = rnd.choice([30] * 8 + [60, -1])  # most links last 30 days; some 60; some already expired
        expires = (day + datetime.timedelta(days=valid)).isoformat()
        tok = links.make_link(f"C{rnd.randrange(1, 900):04d}", inv, expires, SECRET, version)
        if rnd.random() < 0.05:
            tok = "D" + tok[1:]  # customer changed after signing
        out.append(tok)
    return out


def reference(tok, today):
    accept = (None, "sha1") if today <= "2030-07-30" else (None,)
    return links.check_link(tok, today, SECRET, "2028", accept)


def backtest(mod, toks):
    res = collections.Counter()
    for today in DAYS:
        for t in toks:
            try:
                got = mod["check_link"](t, today, SECRET)
            except Exception as e:  # a generated module may raise
                got = f"raised {type(e).__name__}"
            res["agree" if got == reference(t, today) else f"differ: {got} vs {reference(t, today)}"] += 1
    return res


def round_trip(mod):
    """The test the generated module would pass on its own: make a link, then check it."""
    try:
        t = mod["make_link"]("C0001", "INV-00001", "2030-07-31", SECRET)
        return mod["check_link"](t, "2030-07-01", SECRET) == "ok"
    except Exception:
        return False


def main(runs):
    from llm import ask, MODEL
    toks = archive()
    print(f"model {MODEL}; archive {len(toks)} links checked on {', '.join(DAYS)} "
          f"({len(DAYS) * len(toks)} checks per module)")
    specs = (("full spec", SPEC.replace("{case}", CASE)),
             ("no case line", SPEC.replace("{case}", "")),
             ("intent only", LOOSE))
    only = sys.argv[2] if len(sys.argv) > 2 else None
    for label, spec in specs:
        if only and not label.startswith(only):
            continue
        shapes = set()
        for i in range(runs):
            text, usage = ask("You write small, correct Python modules.", spec, max_tokens=4000)
            m = re.search(r"```python\n(.*?)```", text, re.S)
            code = m.group(1) if m else text
            mod = {}
            try:
                exec(compile(code, "generated", "exec"), mod)
                res, rt = backtest(mod, toks), round_trip(mod)
            except Exception as e:
                res, rt = collections.Counter({f"failed to load: {type(e).__name__}": 1}), False
            shapes.add(re.sub(r"\s+|#.*", "", code))
            lines = len([l for l in code.splitlines() if l.strip()])
            other = ", ".join(f"{k} x{v}" for k, v in res.items() if k != "agree")
            print(f"  {label:<16} run {i + 1}: {lines:>3} lines  round trip {'pass' if rt else 'FAIL'}  "
                  f"backtest {res['agree']:>3}/{len(DAYS) * len(toks)} agree")
            if other:
                print(f"{'':<22}{other}")
        print(f"  {label:<16} distinct implementations: {len(shapes)} of {runs}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 3)
