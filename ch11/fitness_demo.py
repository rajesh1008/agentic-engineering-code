#!/usr/bin/env python3
"""Listing 11.4 output: baseline the fitness function on main, then run it on the tree with two agent PRs applied."""
import os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
tmp = tempfile.mkdtemp(prefix="ff_")
main_tree = os.path.join(tmp, "main", "ledgerd")
shutil.copytree(os.path.join(HERE, "fixture", "ledgerd"), main_tree)
# main, before PR #1511 and PR #1513
p = os.path.join(main_tree, "matching", "rules.py")
open(p, "w").write("".join(l for l in open(p) if "matching.engine" not in l))
os.remove(os.path.join(main_tree, "importers", "starling.py"))
base = os.path.join(tmp, "fitness_baseline.txt")


def run(title, *args):
    r = subprocess.run([sys.executable, os.path.join(HERE, "fitness_layers.py"), *args], capture_output=True, text=True)
    print(f"== {title}\n" + r.stdout.replace(tmp + os.sep, "").replace(HERE + os.sep, "") + f"exit {r.returncode}\n")


run("1. on main: record the two leaks that are already there", "--baseline", base, "--write-baseline", main_tree)
print(open(base).read())
run("2. the branch with PR #1511 and PR #1513", "--baseline", base, os.path.join(HERE, "fixture", "ledgerd"))
shutil.rmtree(tmp)
