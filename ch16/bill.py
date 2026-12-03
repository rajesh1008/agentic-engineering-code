"""How bounds compose in a loop of agent runs (Chapter 16).

Johnson's rule: outer iterations x inner turns x fan-out width = model turns the loop can
spend. This prints that product for his migration example and for Kestrel's v1 night, then
asks which bound binds first, and what the budget check must assume to hold.
Run: python3 bill.py
"""
from depbot import NIGHT_BUDGET, RUN_CEILING, INTEGRATION_COST, FAIL_COST, COST

def turns(outer, inner, width=1):
    return outer * inner * width

def adversarial_night(check_cost, run_max=RUN_CEILING, extra=INTEGRATION_COST, budget=NIGHT_BUDGET):
    """The most a night can spend: earlier runs bring the total to just under the point where the
    check still lets one more run start, and that run costs its full ceiling."""
    allowed_start = budget - check_cost          # the last run may start at any total up to here
    return allowed_start + run_max + extra

def worst_night(check_cost, run_max=RUN_CEILING, extra=INTEGRATION_COST, budget=NIGHT_BUDGET, max_runs=12):
    """Spend when every run costs run_max, with a pre-run check that assumes check_cost."""
    cost = runs = 0
    while runs < max_runs and cost + check_cost <= budget:
        cost += run_max; runs += 1
    return runs, cost + extra

if __name__ == "__main__":
    print("Johnson's migration sweep: 200 files x 8 turns x 3 verifiers =", f"{turns(200, 8, 3):,} model turns")
    spec = dict(runs=12, turns=60, concurrency=3, minutes=25, wall=150)
    print(f"Kestrel v1 night: {spec['runs']} runs x {spec['turns']} turns = {turns(spec['runs'], spec['turns']):,} turns at most;"
          f" {spec['runs']} x {spec['minutes']} min / {spec['concurrency']} lanes = {spec['runs'] * spec['minutes'] / spec['concurrency']:.0f} min"
          f" of a {spec['wall']}-min window")
    print(f"  per-run ceilings alone allow {spec['runs']} x £{RUN_CEILING:.2f} = £{spec['runs'] * RUN_CEILING:.2f} a night;"
          f" the night budget is £{NIGHT_BUDGET:.2f}")
    print(f"\nMost a night can spend (runs up to £{RUN_CEILING:.2f}, then the £{INTEGRATION_COST:.2f} integration run):")
    for label, check in (("check assumes an average failing run", FAIL_COST),
                         ("check assumes the run ceiling", RUN_CEILING),
                         ("check reserves ceiling + integration run", RUN_CEILING + INTEGRATION_COST)):
        cost = adversarial_night(check)
        print(f"  {label:<42} £{cost:5.2f}  {'OVER' if cost > NIGHT_BUDGET + 1e-9 else 'within'}")
    print("\nWhich bound binds, by what the night's runs are like:")
    for label, c in (("all patches pass", COST['patch']), ("all minors pass", COST['minor']),
                     ("all majors pass", COST['major']), ("all fail at the ceiling", RUN_CEILING)):
        runs, cost = worst_night(RUN_CEILING + INTEGRATION_COST, run_max=c)
        binds = "run cap (12)" if runs == 12 else "budget"
        print(f"  {label:<26} {runs:>2} runs, £{cost:5.2f}  -> {binds}")
