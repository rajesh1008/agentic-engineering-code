"""Listings 16.3 and 16.4: Kestrel's nightly dependency loop, v0 (as first run) and v1 (after the spec), over N nights.

Everything is simulated and deterministic: the 'agent run' for each package is an outcome drawn from the release's
shape (feed.py) with Chapter 15's per-run bounds, the review team is a fixed daily capacity, and GitHub's rules are
reduced to three: a PR that touches the lock file conflicts with every other open one once any of them merges; a push
dismisses existing approvals; dependency PRs need two approvals including Anjali or Rahul (Ch 12).
Run: python3 depbot.py night1   |   python3 depbot.py nights"""
import sys, json
from feed import releases

HOLD_H = 72                                  # Ch 12 mirror rule
COST = {"patch": 0.35, "minor": 0.80, "major": 2.60}   # GBP per agent run that finishes; a failing run stops at its bound
FAIL_COST = 3.40
RUN_CEILING = 4.00                           # Ch 15 per-run ceiling: the most one run can cost
INTEGRATION_COST = 0.40                      # the batch's combined test run, reserved before the last agent run
REVIEW_SLOTS = 5                             # dependency-PR reviews Anjali + Rahul (+ a second approver) manage a day
BATCH_MAX, WIP_CAP, MAX_ATTEMPTS, NIGHT_BUDGET = 8, 2, 3, 15.00

def agent_run(rel, night, attempt):
    """What one bounded headless run (Ch 15) does with a release. Returns (passed, cost)."""
    how = rel["how"]
    if how == "poison": return False, FAIL_COST
    if how == "flaky" and (night + attempt) % 3 == 0: return False, FAIL_COST
    return True, COST[rel["kind"]] + (0.9 if how == "fix" else 0)

def eligible(feed, night, approved_fast=()):
    out = []
    for rel in feed:
        if rel["night"] > night: continue
        age = rel["age_h"] + 24 * (night - rel["night"])
        if age >= HOLD_H or rel["pkg"] in approved_fast: out.append(rel)
    return out

class Repo:
    def __init__(self): self.prs, self.merged, self.next_id, self.reviews_wasted = {}, set(), 1, 0
    def open_pr(self, items, kind, red=False, draft=False):
        pid = self.next_id; self.next_id += 1
        self.prs[pid] = {"items": items, "kind": kind, "approvals": 0, "conflicted": False, "red": red, "fast": False,
                         "draft": draft}
        return pid
    def push(self, pid, red=None):
        pr = self.prs[pid]
        if pr["approvals"]: self.reviews_wasted += pr["approvals"]
        pr["approvals"], pr["conflicted"] = 0, False
        if red is not None: pr["red"] = red
    def review_day(self, slots):
        """Reviewers take PRs oldest first; fast-path PRs jump the queue. Two approvals merge a green, clean PR.
        Every merge touches the lock file, so every other open PR conflicts until the loop rebases it."""
        merged_today = []
        for pid in sorted(self.prs, key=lambda p: (not self.prs[p]["fast"], p)):   # approved and rebased: merge first
            pr = self.prs[pid]
            if pr["approvals"] >= 2 and not pr["conflicted"] and not pr["red"]:
                merged_today.append(pid); self.merged.update(i["pkg"] for i in pr["items"]); del self.prs[pid]
                for other in self.prs.values(): other["conflicted"] = True
                break
        order = sorted(self.prs, key=lambda p: (not self.prs[p]["fast"], p))
        for pid in order:
            if slots <= 0: break
            pr = self.prs.get(pid)
            if pr is None or pr["red"] or pr["draft"] or pr["approvals"] >= 2: continue     # red PRs wait; approved ones wait for a rebase
            need = 2 - pr["approvals"]; take = min(need, slots); pr["approvals"] += take; slots -= take
            if pr["approvals"] >= 2 and not pr["conflicted"]:
                merged_today.append(pid); self.merged.update(i["pkg"] for i in pr["items"]); del self.prs[pid]
                for other in self.prs.values(): other["conflicted"] = True
        return merged_today

def night_v0(feed, repo, night, log):
    """As first written: every eligible outdated package, one agent and one PR each, every night; no state."""
    cost = runs = 0; opened = 0
    open_by_pkg = {i["pkg"]: pid for pid, pr in repo.prs.items() for i in pr["items"]}
    for rel in eligible(feed, night):
        if rel["pkg"] in repo.merged: continue
        ok, c = agent_run(rel, night, 0); cost += c; runs += 1
        if rel["pkg"] in open_by_pkg: repo.push(open_by_pkg[rel["pkg"]], red=not ok)   # regenerate the branch
        else: repo.open_pr([rel], "single", red=not ok); opened += 1
    log.update(runs=runs, cost=cost, opened=opened)

PAUSE_MIN_RUNS = 4                           # the half-failed pause needs a few runs before it means anything

def night_v1(feed, repo, state, night, log, fast=(), paused=lambda: False):
    """After the spec: dedup by package@version, attempts and a dead letter, mirror hold with a fast path, one batch PR
    (up to 8 items that passed alone and together) plus at most one major, a WIP cap, a budget, and rebase-only nights.
    The pause label is read before anything else; more than half the night's runs failing adds it automatically."""
    cost = runs = opened = fails = 0
    if paused():                                                 # deps-loop:paused on the tracking issue
        log.update(runs=0, cost=0, opened=0, paused=True, dead=sum(1 for v in state.values() if v["status"] == "dead"))
        return
    for pid, pr in list(repo.prs.items()):                       # refresh: rebase conflicted PRs (cheap, no agent)
        if pr["conflicted"]: repo.push(pid); cost += 0.05
    ready = lambda: any(not p["draft"] and p["kind"] != "security" for p in repo.prs.values())
    if not ready():                                              # one lock-file PR in review at a time: a merge queue
        drafts = [pid for pid, p in repo.prs.items() if p["draft"]]
        if drafts: repo.prs[min(drafts)]["draft"] = False
    in_flight = {f"{i['pkg']}@{i['ver']}" for pr in repo.prs.values() for i in pr["items"]}
    todo = []
    for rel in eligible(feed, night, fast):
        key = f"{rel['pkg']}@{rel['ver']}"
        rec = state.setdefault(key, {"attempts": 0, "status": "new"})
        if rel["pkg"] in repo.merged or key in in_flight or rec["status"] in ("done", "dead"): continue
        todo.append(rel)
    todo.sort(key=lambda r: (not r["security"], {"patch": 0, "minor": 1, "major": 2}[r["kind"]], r["night"]))
    for rel in [r for r in todo if r["security"]]:              # fast path: its own PR, not counted in the WIP cap
        ok, c = agent_run(rel, night, 0); cost += c; runs += 1
        if ok:
            pid = repo.open_pr([rel], "security"); repo.prs[pid]["fast"] = True; opened += 1
            state[f"{rel['pkg']}@{rel['ver']}"]["status"] = "done"
    wip = sum(1 for pr in repo.prs.values() if pr["kind"] != "security")
    batch, major = [], None
    for rel in [r for r in todo if not r["security"]]:
        if wip >= WIP_CAP: log["backpressure"] = True; break
        if runs >= 12 or cost + RUN_CEILING + INTEGRATION_COST > NIGHT_BUDGET: log["budget_stop"] = True; break
        if rel["kind"] == "major" and (major or any(pr["kind"] == "major" for pr in repo.prs.values())): continue
        if rel["kind"] != "major" and len(batch) >= BATCH_MAX: continue
        key = f"{rel['pkg']}@{rel['ver']}"; rec = state[key]
        ok, c = agent_run(rel, night, rec["attempts"]); cost += c; runs += 1; rec["attempts"] += 1
        if not ok:
            fails += 1
            if rec["attempts"] >= MAX_ATTEMPTS: rec["status"] = "dead"
            if runs >= PAUSE_MIN_RUNS and 2 * fails > runs: log["paused"] = True; break   # label added; a person removes it
            continue
        rec["status"] = "done"
        if rel["kind"] == "major": major = rel
        else: batch.append(rel)
    if batch and wip < WIP_CAP: repo.open_pr(batch, "batch", draft=ready()); opened += 1; wip += 1; cost += INTEGRATION_COST
    elif batch:
        for rel in batch: state[f"{rel['pkg']}@{rel['ver']}"]["status"] = "new"; state[f"{rel['pkg']}@{rel['ver']}"]["attempts"] -= 1
    if major and wip < WIP_CAP: repo.open_pr([major], "major", draft=ready()); opened += 1
    log.update(runs=runs, cost=cost, opened=opened, dead=sum(1 for v in state.values() if v["status"] == "dead"))

def simulate(version, nights):
    feed, repo, state, rows = releases(nights), Repo(), {}, []
    total = 0.0
    for night in range(1, nights + 1):
        log = {}
        fast = ("urllib3",) if version == "v1" and night >= 6 else ()   # Rahul approves the advisory on day 6
        (night_v0(feed, repo, night, log) if version == "v0" else night_v1(feed, repo, state, night, log, fast))
        total += log["cost"]
        merged = repo.review_day(REVIEW_SLOTS)
        if "urllib3" in repo.merged and "sec_merged" not in locals(): sec_merged = night
        rows.append({"night": night, "runs": log["runs"], "opened": log["opened"], "open_prs": len(repo.prs),
                     "red": sum(1 for p in repo.prs.values() if p["red"]),
                     "merged_prs": len(merged), "pkgs_merged": len(repo.merged), "cost": round(log["cost"], 2),
                     "total_cost": round(total, 2), "wasted_reviews": repo.reviews_wasted,
                     "dead": log.get("dead", 0), "backpressure": log.get("backpressure", False)})
    rows[-1]["security_merged_night"] = locals().get("sec_merged")
    return rows, repo, feed

def night1():
    for version in ("v0", "v1"):
        feed, repo, state, log = [r for r in releases(1) if r["night"] == 1], Repo(), {}, {}
        held = [r for r in feed if r["age_h"] < HOLD_H]
        (night_v0(feed, repo, 1, log) if version == "v0" else night_v1(feed, repo, state, 1, log))
        prs = list(repo.prs.values())
        print(f"{version}: {len(feed)} outdated, {len(held)} held by the mirror (< {HOLD_H} h), {log['runs']} agent runs, "
              f"£{log['cost']:.2f}")
        print(f"    PRs opened {log['opened']}: {sum(1 for p in prs if not p['red'])} green, {sum(1 for p in prs if p['red'])} red; "
              f"packages in PRs {sum(len(p['items']) for p in prs)}; every PR touches requirements/lock.txt")
        print(f"    diff scan: {len(prs)} PR(s) flagged 'dependency change' -> two approvals incl. Anjali or Rahul")
        merged = repo.review_day(REVIEW_SLOTS)
        print(f"    day 1 review ({REVIEW_SLOTS} slots): merged {len(merged)} PR(s); "
              f"{sum(1 for p in repo.prs.values() if p['conflicted'])} of {len(repo.prs)} still open now conflict on the lock file")
        if version == "v1":
            print(f"    loop_state.json: {sum(1 for v in state.values() if v['status']=='done')} done, "
                  f"{sum(1 for v in state.values() if v['attempts'] and v['status']=='new')} failed once (retry tomorrow), "
                  f"{sum(1 for v in state.values() if v['status']=='new' and not v['attempts'])} not reached tonight")

def nights(n=15):
    res = {}
    for version in ("v0", "v1"):
        rows, repo, feed = simulate(version, n); res[version] = rows
        print(f"{version}  night  runs opened  open  red  merged(pkgs)  £night   £total  wasted-approvals  dead")
        for r in rows:
            print(f"      {r['night']:>5} {r['runs']:>5} {r['opened']:>6} {r['open_prs']:>5} {r['red']:>4} "
                  f"{r['merged_prs']:>6} ({r['pkgs_merged']:>3}) {r['cost']:>7.2f} {r['total_cost']:>8.2f} {r['wasted_reviews']:>17} {r['dead']:>5}"
                  f"{'  backpressure' if r['backpressure'] else ''}")
        avail = len([x for x in feed if x['how'] != 'poison'])
        sm = rows[-1]["security_merged_night"]
        print(f"    after {n} nights: {rows[-1]['pkgs_merged']} of {avail} passable releases merged; £{rows[-1]['total_cost']:.2f}; "
              f"urllib3 security fix (released night 6): {'merged night ' + str(sm) if sm else 'not merged'}\n")
    json.dump(res, open("nights_out.json", "w"), indent=1)

if __name__ == "__main__":
    {"night1": night1, "nights": nights}[sys.argv[1] if len(sys.argv) > 1 else "night1"]()
