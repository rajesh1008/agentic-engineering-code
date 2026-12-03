#!/usr/bin/env python3
"""Set off a test fire: every gate must fail on a planted violation and must refuse to pass when it found nothing.
usage: python3 selftest_gates.py      (run weekly with harness_map; a gate that misses its plant is broken)"""
import os, subprocess, sys, tempfile, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lint_posting_api import lint_source

PLANTS = {   # one planted violation per kind of write KL007 claims to catch
    "objects.create": "from posting.models import Adjustment\nAdjustment.objects.create(amount=1)\n",
    "alias": "from posting.models import Adjustment\nA = Adjustment\nA.objects.create(amount=1)\n",
    "import-as": "from posting.models import Adjustment as Adj\nAdj.objects.bulk_create([])\n",
    "manager alias": "from posting.models import Adjustment\nm = Adjustment.objects\nm.update(account='7820')\n",
    "save": "from posting.models import Adjustment\na = Adjustment(amount=1)\na.save()\n",
    "sql": "q = 'insert into posting_adjustment (amount) values (1)'\n",
    "getattr": "from posting.models import Adjustment\ngetattr(Adjustment.objects, 'create')(amount=1)\n",
}
missed = 0
for name, src in PLANTS.items():
    hit = lint_source(src, "ledgerd/importers/plant.py", "broad", "terse")
    print(f"KL007 plant {name:<14} {'caught' if hit else 'MISSED'}")
    missed += not hit
# a gate that checks nothing must not pass: run the fitness function on an empty tree
empty = tempfile.mkdtemp(prefix="empty_")
r = subprocess.run([sys.executable, os.path.join(HERE, "fitness_layers.py"), empty], capture_output=True, text=True)
shutil.rmtree(empty)
last = r.stdout.strip().splitlines()[-1]
print(f"fitness on an empty tree: exit {r.returncode}: {last}")
print(f"-- {missed} plants missed" + ("; KL007 is weaker than its message claims" if missed else ""))
