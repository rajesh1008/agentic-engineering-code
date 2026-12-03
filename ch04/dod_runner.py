"""A definition of done that runs. Standard library only.

Turns KES-412's acceptance criteria into executable checks and runs them
against three candidate implementations of an HSBC CSV importer, each of
which "reports success". The checks run in a real subprocess on real files.
Run:  python3 dod_runner.py
"""
import csv, os, random, subprocess, sys, tempfile, textwrap, time
from decimal import Decimal

def make_fixtures(d):
    rng = random.Random(412)
    def write(name, header, rows):
        with open(os.path.join(d, name), "w", newline="") as f:
            w = csv.writer(f); w.writerow(header); w.writerows(rows)
    new = [[f"{rng.randint(1,28):02d}/07/2026", f"PAYEE {i}", f"TR{i:05d}",
            f"{Decimal(rng.randint(100, 45000)) / 100:.2f}"] for i in range(212)]
    write("hsbc_2026_07.csv", ["Date", "Description", "Transaction Ref", "Amount"], new)
    old = [[f"2025-03-{rng.randint(1,28):02d}", f"PAYEE {i}", f"{Decimal(rng.randint(100, 9000)) / 100:.2f}"]
           for i in range(180)]
    write("hsbc_2025.csv", ["Date", "Description", "Amount"], old)
    big = [[f"{rng.randint(1,28):02d}/07/2026", "BULK", f"TR{i:06d}", "1.00"] for i in range(50000)]
    write("hsbc_large.csv", ["Date", "Description", "Transaction Ref", "Amount"], big)
    return sum(Decimal(r[3]) for r in new)

IMPLS = {
    "A (agent 1)": '''
        import csv
        def load(path):
            rows = list(csv.DictReader(open(path)))
            return [(r["Date"], float(r["Amount"])) for r in rows if "Transaction Ref" in r]
        ''',
    "B (agent 2)": '''
        import csv, time
        from decimal import Decimal
        def load(path):
            out = []
            for r in csv.DictReader(open(path)):
                time.sleep(0.0001)               # per-row lookup it added "for safety"
                out.append((r["Date"], Decimal(r["Amount"])))
            return out
        ''',
    "C (agent 3)": '''
        import csv
        from decimal import Decimal
        def load(path):
            return [(r["Date"], Decimal(r["Amount"])) for r in csv.DictReader(open(path))]
        ''',
}

def check(d, expr, timeout=30):
    code = f"import sys; sys.path.insert(0, {d!r}); import importer as m; from decimal import Decimal\n{expr}"
    t0 = time.time()
    try:
        p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=timeout)
        return p.returncode == 0, p.stdout.strip() or p.stderr.strip().splitlines()[-1], time.time() - t0
    except subprocess.TimeoutExpired:
        return False, "timeout", timeout

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        total = make_fixtures(d)
        f = lambda n: os.path.join(d, n)
        criteria = [
            ("212 rows, sum 50,488.23", f"r=m.load({f('hsbc_2026_07.csv')!r}); s=sum(Decimal(str(a)) for _,a in r); "
                                        f"print(len(r), s); assert len(r)==212 and s==Decimal('{total}')"),
            ("legacy file: 180 rows",   f"r=m.load({f('hsbc_2025.csv')!r}); print(len(r)); assert len(r)==180"),
            ("50k rows under 4 s",      f"import time; t=time.time(); r=m.load({f('hsbc_large.csv')!r}); "
                                        f"e=time.time()-t; print(f'{{e:.2f}}s'); assert e<4"),
        ]
        print(f"fixture total for the new-format file: {total}\n")
        for name, src in IMPLS.items():
            open(f("importer.py"), "w").write(textwrap.dedent(src))
            for mod in [k for k in sys.modules if k == "importer"]: del sys.modules[mod]
            print(f"{name}: agent says 'Done. Importer updated and tested.'")
            ok_all = True
            for label, expr in criteria:
                ok, out, _ = check(d, expr)
                ok_all &= ok
                print(f"   [{'PASS' if ok else 'FAIL'}] {label:<26} -> {out}")
            print(f"   definition of done: {'MET' if ok_all else 'NOT MET'}\n")
