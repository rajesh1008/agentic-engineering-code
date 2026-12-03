"""evalkit: the small statistics an agent eval needs. Standard library only.

pass@k and pass^k use the unbiased estimators over n recorded trials with c successes:
  pass@k = 1 - C(n-c, k) / C(n, k)    (chance at least one of k draws succeeds; Chen et al. 2021)
  pass^k = C(c, k) / C(n, k)          (chance all k draws succeed; Yao et al. 2024 for tau-bench)
Intervals are percentile bootstraps that resample TASKS (and, inside each task, trials), because tasks are the
unit you sampled from the world; Wilson intervals are used for a single proportion of labelled cases."""
import math
import random


def pass_at_k(n, c, k):
    if n - c < k:
        return 1.0
    return 1.0 - math.comb(n - c, k) / math.comb(n, k)


def pass_hat_k(n, c, k):
    return math.comb(c, k) / math.comb(n, k) if c >= k else 0.0


def suite_metric(results, k, fn):
    """results: {task: [bool, ...]} -> mean over tasks of fn(n, c, k)."""
    vals = [fn(len(t), sum(t), k) for t in results.values()]
    return sum(vals) / len(vals)


def bootstrap(results, stat, reps=2000, seed=20, trials_too=True):
    """Percentile 95% interval for stat(results) by resampling tasks, then trials within each task."""
    rng = random.Random(seed)
    tasks = list(results)
    out = []
    for _ in range(reps):
        sample = {}
        for j in range(len(tasks)):
            t = tasks[rng.randrange(len(tasks))]
            tr = results[t]
            sample[(j, t)] = [tr[rng.randrange(len(tr))] for _ in tr] if trials_too else tr
        out.append(stat(sample))
    out.sort()
    return out[int(0.025 * reps)], out[int(0.975 * reps) - 1]


def wilson(x, n, z=1.96):
    if n == 0:
        return (0.0, 1.0)
    p = x / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, centre - half), min(1.0, centre + half)


def tasks_for_halfwidth(p, half, z=1.96):
    """Roughly how many independent tasks give a 95% interval of +/- half around a rate p."""
    return math.ceil(z * z * p * (1 - p) / (half * half))


def mcnemar_exact(b, c):
    """Two-sided exact p-value for paired binary outcomes: b = only A right, c = only B right."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def cohen_kappa(pairs, labels):
    """pairs: list of (rater_a, rater_b). Agreement corrected for the agreement chance alone would give."""
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    pe = sum((sum(a == l for a, _ in pairs) / n) * (sum(b == l for _, b in pairs) / n) for l in labels)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0
