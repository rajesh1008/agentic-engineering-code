"""The morning report (Chapter 16, Listing 16.8).

Replays v1 for the fifteen nights of Listing 16.4 and prints the comment the loop edits on its
tracking issue each morning for the nights asked for: five lines, plus the approvals line Tom
asked for after the first week.
Run: python3 report.py 1 6 7 13
"""
import sys
import depbot
from depbot import Repo, night_v1, eligible, releases, HOLD_H, NIGHT_BUDGET, MAX_ATTEMPTS

def replay(nights=15):
    feed, repo, state = releases(nights), Repo(), {}
    calls, real = [], depbot.agent_run
    def recording(rel, night, attempt):
        ok, cost = real(rel, night, attempt)
        calls.append((night, rel, attempt, ok)); return ok, cost
    depbot.agent_run = recording
    try:
        for night in range(1, nights + 1):
            log, dead_before = {}, {k for k, v in state.items() if v["status"] == "dead"}
            fast = ("urllib3",) if night >= 6 else ()
            night_v1(feed, repo, state, night, log, fast)
            yield night, feed, repo, state, log, [c for c in calls if c[0] == night], dead_before, fast
            repo.review_day(depbot.REVIEW_SLOTS)
    finally:
        depbot.agent_run = real

def report(night, feed, repo, state, log, runs, dead_before, fast):
    arrived = [r for r in feed if r["night"] <= night]
    ok_now = eligible(feed, night, fast)
    held = len(arrived) - len(ok_now)
    in_flight = {f"{i['pkg']}@{i['ver']}" for pr in repo.prs.values() for i in pr["items"]}
    key = lambda r: f"{r['pkg']}@{r['ver']}"
    todo = [r for r in ok_now if r["pkg"] not in repo.merged and key(r) not in in_flight
            and state.get(key(r), {}).get("status") not in ("done", "dead")]
    passed = [c for c in runs if c[3]]
    failed = [f"{c[1]['pkg']} ({c[2] + 1}/{MAX_ATTEMPTS})" for c in runs if not c[3]]
    prs = list(repo.prs.values())
    untried = [r for r in todo if key(r) not in {key(c[1]) for c in runs}]   # failures tonight retry tomorrow
    new_dead = sorted(k for k, v in state.items() if v["status"] == "dead" and k not in dead_before)
    stop = ("paused" if log.get("paused") else "budget" if log.get("budget_stop")
            else "backpressure (2 open)" if log.get("backpressure")
            else "batch and major slots full" if untried else "list exhausted")
    waiting = sum(2 - p["approvals"] for p in prs if not p["red"] and not p["draft"])
    lines = [f"deps loop, night {night}",
             f"  cleared the mirror {len(ok_now)}, held (<{HOLD_H} h) {held}; still to do after tonight {len(todo)}",
             f"  attempted {len(runs)}: passed {len(passed)}, failed {len(failed)}" + (f" [{', '.join(failed)}]" if failed else ""),
             f"  open PRs {len(prs)}: " + (", ".join(f"{p['kind']}({len(p['items'])})" + (" queued" if p['draft'] else "") for p in prs) or "none"),
             f"  dead letter tonight: {', '.join(k.split('@')[0] for k in new_dead) if new_dead else 'none'}",
             f"  cost £{log['cost']:.2f} of £{NIGHT_BUDGET:.2f}; stopped: {stop}",
             f"  approvals waiting on reviewers: {waiting}"]
    return "\n".join(lines)

if __name__ == "__main__":
    want = {int(a) for a in sys.argv[1:]} or {1, 6, 7, 13}
    for args in replay():
        if args[0] in want:
            print(report(*args)); print()
