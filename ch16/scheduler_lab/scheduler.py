"""Chapter 16 Advanced Loop Engineering & Scheduling Laboratory.

Provides:
1. Dependency-aware resource-constrained DAG scheduler comparing 4 strategies:
   - fifo
   - critical_path_edf (Graham critical path + Liu-Layland EDF)
   - weighted_fair (Deficit Round-Robin / weighted fairness with Jain index)
   - work_stealing (per-worker local deques with Blumofe-Leiserson stealing + aging)
2. AND/OR graph execution with speculative branching and cancellation propagation.
3. Cycle (deadlock) detection, budget reservation, backpressure queue, circuit breaker,
   and exponential backoff with full jitter (Brooker 2015).
4. Search-based planning comparison: A*, beam search, and UCT Monte Carlo Tree Search.
5. Real local asyncio structured-concurrency runtime benchmark (distinct from discrete simulation).
6. Programmatic verification of Chapter 16 mathematical derivations.

Offline, deterministic (seeded RNG where jitter/MCTS is used), Python 3.10+ stdlib only.
"""
from __future__ import annotations

import asyncio
from collections import defaultdict, deque
from dataclasses import dataclass, field
import heapq
import math
import random
import time
from typing import Any, Callable


@dataclass(frozen=True)
class TaskNode:
    task_id: str
    tenant: str
    tenant_weight: float
    duration_s: float
    cost_pence: int
    deadline_s: float
    deps: tuple[str, ...] = ()
    or_group: str | None = None
    transient_failures: int = 0
    cancel_at_s: float | None = None


@dataclass
class ScheduleMetrics:
    policy: str
    makespan_s: float
    mean_queue_delay_s: float
    throughput_tasks_per_min: float
    utilisation: float
    total_cost_pence: int
    completed: int
    failed: int
    cancelled: int
    deadline_misses: int
    jain_fairness: float
    recovered_failures: int


def jain_fairness_index(allocations: list[float]) -> float:
    """Jain, Chiu & Hawe (1984) fairness index J(x) in [1/n, 1]."""
    if not allocations:
        return 1.0
    s = sum(allocations)
    s2 = sum(x * x for x in allocations)
    if s2 == 0.0:
        return 1.0
    return (s * s) / (len(allocations) * s2)


def detect_cycles(tasks: list[TaskNode]) -> list[str]:
    """Kahn's topological sort cycle check; returns remaining nodes involved in or blocked by a cycle."""
    by_id = {t.task_id: t for t in tasks}
    indeg = {t.task_id: 0 for t in tasks}
    children: dict[str, list[str]] = defaultdict(list)
    for t in tasks:
        for d in t.deps:
            if d not in by_id:
                raise ValueError(f"unknown dependency {d!r} for task {t.task_id!r}")
            indeg[t.task_id] += 1
            children[d].append(t.task_id)
    q = deque(tid for tid, deg in indeg.items() if deg == 0)
    visited = 0
    while q:
        u = q.popleft()
        visited += 1
        for v in children[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)
    if visited == len(tasks):
        return []
    return sorted(tid for tid, deg in indeg.items() if deg > 0)


def compute_critical_path(tasks: list[TaskNode]) -> tuple[float, dict[str, float]]:
    """Compute critical-path span L_cp and remaining longest path to sink for every node."""
    if detect_cycles(tasks):
        raise ValueError("cannot compute critical path on cyclic task graph")
    by_id = {t.task_id: t for t in tasks}
    children: dict[str, list[str]] = defaultdict(list)
    indeg = {t.task_id: len(t.deps) for t in tasks}
    for t in tasks:
        for d in t.deps:
            children[d].append(t.task_id)
    topo: list[str] = []
    q = deque(tid for tid, deg in indeg.items() if deg == 0)
    while q:
        u = q.popleft()
        topo.append(u)
        for v in children[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)
    dist_to_sink: dict[str, float] = {}
    for tid in reversed(topo):
        t = by_id[tid]
        best_child = max((dist_to_sink[c] for c in children[tid]), default=0.0)
        dist_to_sink[tid] = t.duration_s + best_child
    return max(dist_to_sink.values(), default=0.0), dist_to_sink


def full_jitter_backoff_s(attempt: int, base_s: float, cap_s: float, rng: random.Random) -> float:
    """Brooker (2015) Full Jitter: Uniform(0, min(cap, base * 2^attempt))."""
    ceiling = min(cap_s, base_s * (2 ** attempt))
    return rng.uniform(0.0, ceiling)


class CircuitBreaker:
    """Three-state circuit breaker (closed -> open -> half_open) preventing retry storms."""

    def __init__(self, failure_threshold: int = 3, reset_after_s: float = 30.0) -> None:
        self.failure_threshold = failure_threshold
        self.reset_after_s = reset_after_s
        self.state = "closed"
        self.consecutive_failures = 0
        self.opened_at_s: float | None = None

    def allow(self, now_s: float) -> bool:
        if self.state == "closed":
            return True
        if self.state == "open":
            assert self.opened_at_s is not None
            if now_s - self.opened_at_s >= self.reset_after_s:
                self.state = "half_open"
                return True
            return False
        return True  # half_open probe

    def record_success(self) -> None:
        self.state = "closed"
        self.consecutive_failures = 0
        self.opened_at_s = None

    def record_failure(self, now_s: float) -> None:
        self.consecutive_failures += 1
        if self.state == "half_open" or self.consecutive_failures >= self.failure_threshold:
            self.state = "open"
            self.opened_at_s = now_s


class BackpressureAdmissionQueue:
    """Bounded admission queue enforcing hard WIP / open-PR ceilings."""

    def __init__(self, max_in_flight: int) -> None:
        self.max_in_flight = max_in_flight
        self.in_flight: set[str] = set()
        self.rejected: list[str] = []

    def try_admit(self, item_id: str) -> bool:
        if len(self.in_flight) >= self.max_in_flight:
            self.rejected.append(item_id)
            return False
        self.in_flight.add(item_id)
        return True

    def release(self, item_id: str) -> None:
        self.in_flight.discard(item_id)


def simulate_schedule(
    tasks: list[TaskNode],
    policy: str,
    workers: int = 2,
    budget_pence: int = 10_000,
    max_retries: int = 2,
    seed: int = 16,
) -> ScheduleMetrics:
    """Deterministic discrete-event simulation of dependency-aware RCPSP scheduling."""
    if detect_cycles(tasks):
        raise ValueError("deadlock: task graph contains a dependency cycle")
    if policy not in ("fifo", "critical_path_edf", "weighted_fair", "work_stealing"):
        raise ValueError(f"unknown policy {policy!r}")

    rng = random.Random(seed)
    _, rem_cp = compute_critical_path(tasks)
    by_id = {t.task_id: t for t in tasks}
    dependents: dict[str, list[str]] = defaultdict(list)
    rem_deps = {t.task_id: set(t.deps) for t in tasks}
    for t in tasks:
        for d in t.deps:
            dependents[d].append(t.task_id)

    # Track OR-groups: first branch to finish cancels pending/running siblings in the same OR-group.
    or_won: set[str] = set()
    ready_at: dict[str, float] = {}
    ready_list: list[str] = []
    worker_deques: list[deque[str]] = [deque() for _ in range(workers)]

    def enqueue(tid: str, now_s: float) -> None:
        ready_at[tid] = now_s
        if policy == "work_stealing":
            # Deterministic worker deque assignment; idle workers steal from the back of the busiest deque.
            idx = sum(ord(c) for c in tid) % workers
            worker_deques[idx].append(tid)
        else:
            ready_list.append(tid)

    for idx, t in enumerate(tasks):
        if not t.deps:
            ready_at[t.task_id] = 0.0
            if policy == "work_stealing":
                worker_deques[idx % workers].append(t.task_id)
            else:
                ready_list.append(t.task_id)

    # Event heap: (event_time_s, event_seq, worker_id, task_id)
    events: list[tuple[float, int, int, str]] = []
    ev_seq = 0
    free_workers = list(range(workers))
    now_s = 0.0

    reserved_pence = 0
    spent_pence = 0
    busy_time_s = 0.0
    queue_delays: list[float] = []
    tenant_completed_work: dict[str, float] = defaultdict(float)
    tenant_last_finish: dict[str, float] = defaultdict(float)
    tenant_weights: dict[str, float] = {t.tenant: t.tenant_weight for t in tasks}
    tenant_served_cost: dict[str, float] = defaultdict(float)

    completed_ids: set[str] = set()
    failed_ids: set[str] = set()
    cancelled_ids: set[str] = set()
    deadline_misses = 0
    recovered_failures = 0
    retries_done: dict[str, int] = defaultdict(int)
    task_order_idx = {t.task_id: i for i, t in enumerate(tasks)}

    def pick_next(wid: int) -> str | None:
        if policy == "work_stealing":
            # Pop from own front (LIFO/FIFO local), or steal from back of busiest sibling deque.
            if worker_deques[wid]:
                return worker_deques[wid].popleft()
            busiest = max(range(workers), key=lambda i: len(worker_deques[i]))
            if worker_deques[busiest]:
                return worker_deques[busiest].pop()
            return None

        if not ready_list:
            return None
        if policy == "fifo":
            ready_list.sort(key=lambda tid: (ready_at[tid], task_order_idx[tid]))
            return ready_list.pop(0)
        if policy == "critical_path_edf":
            # Primary: earliest deadline; tie-break: longest critical path to sink.
            ready_list.sort(key=lambda tid: (by_id[tid].deadline_s, -rem_cp[tid], task_order_idx[tid]))
            return ready_list.pop(0)
        # weighted_fair: lowest weighted service ratio (served_work / weight) with starvation aging.
        ready_list.sort(
            key=lambda tid: (
                tenant_served_cost[by_id[tid].tenant] / max(0.1, by_id[tid].tenant_weight)
                - 0.01 * max(0.0, now_s - ready_at[tid]),
                by_id[tid].deadline_s,
                task_order_idx[tid],
            )
        )
        return ready_list.pop(0)

    def dispatch_available() -> None:
        nonlocal ev_seq, reserved_pence
        while free_workers:
            wid = free_workers[0]
            tid = pick_next(wid)
            if tid is None:
                break
            t = by_id[tid]
            if t.or_group and t.or_group in or_won:
                cancelled_ids.add(tid)
                continue
            if t.cancel_at_s is not None and now_s >= t.cancel_at_s:
                cancelled_ids.add(tid)
                continue
            if spent_pence + reserved_pence + t.cost_pence > budget_pence:
                failed_ids.add(tid)
                continue
            free_workers.pop(0)
            reserved_pence += t.cost_pence
            queue_delays.append(max(0.0, now_s - ready_at[tid]))
            finish_s = now_s + t.duration_s
            ev_seq += 1
            heapq.heappush(events, (finish_s, ev_seq, wid, tid))

    dispatch_available()
    while events:
        ev_time, _, wid, tid = heapq.heappop(events)
        now_s = ev_time
        t = by_id[tid]
        free_workers.append(wid)
        free_workers.sort()
        reserved_pence -= t.cost_pence

        # Speculative OR-group already satisfied by another branch -> cancel & refund partial work
        if t.or_group and t.or_group in or_won:
            cancelled_ids.add(tid)
            busy_time_s += t.duration_s * 0.5
            spent_pence += t.cost_pence // 2
            dispatch_available()
            continue

        if t.cancel_at_s is not None and now_s >= t.cancel_at_s:
            cancelled_ids.add(tid)
            busy_time_s += t.duration_s * 0.5
            spent_pence += t.cost_pence // 2
            dispatch_available()
            continue

        spent_pence += t.cost_pence
        busy_time_s += t.duration_s
        tenant_served_cost[t.tenant] += t.duration_s

        # Simulate transient failure & full-jitter retry
        if retries_done[tid] < t.transient_failures:
            if retries_done[tid] < max_retries:
                retries_done[tid] += 1
                backoff = full_jitter_backoff_s(retries_done[tid] - 1, 2.0, 10.0, rng)
                enqueue(tid, now_s + backoff)
                dispatch_available()
                continue
            else:
                failed_ids.add(tid)
                dispatch_available()
                continue

        if retries_done[tid] > 0:
            recovered_failures += 1
        completed_ids.add(tid)
        tenant_completed_work[t.tenant] += t.duration_s
        tenant_last_finish[t.tenant] = max(tenant_last_finish[t.tenant], now_s)
        if now_s > t.deadline_s:
            deadline_misses += 1
        if t.or_group:
            or_won.add(t.or_group)
        for child_id in dependents[tid]:
            rem_deps[child_id].discard(tid)
            if not rem_deps[child_id] and child_id not in completed_ids and child_id not in failed_ids and child_id not in cancelled_ids:
                enqueue(child_id, now_s)
        dispatch_available()

    makespan = max(now_s, 1e-6)
    util = min(1.0, busy_time_s / (workers * makespan))
    # Responsiveness efficiency per tenant (completed work / tenant completion span) for Jain's fairness index.
    norm_allocs = [
        tenant_completed_work[ten] / max(1e-6, tenant_last_finish[ten])
        for ten in sorted(tenant_weights.keys())
        if tenant_completed_work[ten] > 0
    ]
    return ScheduleMetrics(
        policy=policy,
        makespan_s=round(makespan, 2),
        mean_queue_delay_s=round(sum(queue_delays) / max(1, len(queue_delays)), 2),
        throughput_tasks_per_min=round(len(completed_ids) / (makespan / 60.0), 2),
        utilisation=round(util, 4),
        total_cost_pence=spent_pence,
        completed=len(completed_ids),
        failed=len(failed_ids),
        cancelled=len(cancelled_ids),
        deadline_misses=deadline_misses,
        jain_fairness=round(jain_fairness_index(norm_allocs), 4),
        recovered_failures=recovered_failures,
    )


# ---------------------------------------------------------------------------
# Search-based planning comparison: A*, Beam Search, and UCT MCTS
# ---------------------------------------------------------------------------

def astar_plan(
    start: str,
    goal: str,
    edges: dict[str, list[tuple[str, float]]],
    heuristic: dict[str, float],
) -> tuple[list[str], float, int]:
    """Optimal A* search over a finite plan graph; returns (path, cost, expansions)."""
    pq: list[tuple[float, float, str, list[str]]] = [(heuristic[start], 0.0, start, [start])]
    best_g: dict[str, float] = {start: 0.0}
    expansions = 0
    while pq:
        _, g, u, path = heapq.heappop(pq)
        expansions += 1
        if u == goal:
            return path, g, expansions
        if g > best_g.get(u, float("inf")):
            continue
        for v, w in edges.get(u, []):
            ng = g + w
            if ng < best_g.get(v, float("inf")):
                best_g[v] = ng
                heapq.heappush(pq, (ng + heuristic[v], ng, v, path + [v]))
    return [], float("inf"), expansions


def beam_search_plan(
    start: str,
    goal: str,
    edges: dict[str, list[tuple[str, float]]],
    heuristic: dict[str, float],
    beam_width: int = 2,
) -> tuple[list[str], float, int]:
    """Fixed-width beam search; bounded memory/expansions at the trade-off of optimality."""
    frontier: list[tuple[float, float, str, list[str]]] = [(heuristic[start], 0.0, start, [start])]
    expansions = 0
    best_goal: tuple[list[str], float] | None = None
    while frontier:
        next_layer: list[tuple[float, float, str, list[str]]] = []
        for _, g, u, path in frontier:
            expansions += 1
            if u == goal:
                if best_goal is None or g < best_goal[1]:
                    best_goal = (path, g)
                continue
            for v, w in edges.get(u, []):
                if v in path:
                    continue
                ng = g + w
                next_layer.append((ng + heuristic[v], ng, v, path + [v]))
        next_layer.sort(key=lambda x: x[0])
        frontier = next_layer[:beam_width]
    if best_goal is None:
        return [], float("inf"), expansions
    return best_goal[0], best_goal[1], expansions


def uct_mcts_select_branch(
    branch_rewards: dict[str, Callable[[random.Random], float]],
    rollouts: int = 120,
    exploration_c: float = 1.41421356237,
    seed: int = 42,
) -> tuple[str, dict[str, tuple[int, float]]]:
    """One-level UCT Monte Carlo Tree Search selecting the highest-value plan branch (Browne et al. 2012)."""
    rng = random.Random(seed)
    names = sorted(branch_rewards.keys())
    counts = {k: 0 for k in names}
    totals = {k: 0.0 for k in names}

    for step in range(1, rollouts + 1):
        unvisited = [k for k in names if counts[k] == 0]
        if unvisited:
            choice = unvisited[0]
        else:
            choice = max(
                names,
                key=lambda k: (totals[k] / counts[k]) + exploration_c * math.sqrt(math.log(step) / counts[k]),
            )
        r = branch_rewards[choice](rng)
        counts[choice] += 1
        totals[choice] += r

    best = max(names, key=lambda k: totals[k] / max(1, counts[k]))
    summary = {k: (counts[k], round(totals[k] / max(1, counts[k]), 4)) for k in names}
    return best, summary


# ---------------------------------------------------------------------------
# Real local asyncio bounded structured-concurrency benchmark (not simulation)
# ---------------------------------------------------------------------------

async def run_local_asyncio_speculative_race(
    delays_ms: dict[str, int],
    max_concurrency: int = 2,
) -> dict[str, Any]:
    """Execute a genuine local asyncio bounded-concurrency speculative OR-race with cancellation."""
    sem = asyncio.Semaphore(max_concurrency)
    cancelled: list[str] = []
    started: list[str] = []
    t0 = time.perf_counter()

    async def worker(name: str, delay_ms: int) -> str:
        async with sem:
            started.append(name)
            try:
                await asyncio.sleep(delay_ms / 1000.0)
                return name
            except asyncio.CancelledError:
                cancelled.append(name)
                raise

    tasks = [asyncio.create_task(worker(name, d)) for name, d in delays_ms.items()]
    done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    winner = next(iter(done)).result()
    for p in pending:
        p.cancel()
    await asyncio.gather(*pending, return_exceptions=True)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "winner": winner,
        "cancelled_count": len(pending),
        "elapsed_ms": elapsed_ms,
        "max_concurrency": max_concurrency,
        "measurement_type": "real_local_asyncio_runtime",
    }


def compute_ch16_math_examples() -> dict[str, float]:
    """Programmatically verify every worked Chapter 16 mathematical calculation."""
    # Example 1: Graham's bounds on a 6-task DAG (total work W = 180s, critical path L_cp = 70s, m = 2 workers).
    w_total = 180.0
    l_cp = 70.0
    m = 2
    lower_bound = max(l_cp, w_total / m)
    graham_list_upper = l_cp + (w_total - l_cp) / m
    graham_ratio_bound = (2.0 - 1.0 / m) * lower_bound

    # Example 2: Jain's Fairness Index across 3 tenants:
    # Unfair FIFO allocation [100, 10, 10] vs Weighted Fair [40, 40, 40]
    jain_unfair = jain_fairness_index([100.0, 10.0, 10.0])
    jain_fair = jain_fairness_index([40.0, 40.0, 40.0])

    # Example 3: Retry amplification across k=3 layers each allowing r=3 retries => (3+1)^3 = 64x
    retry_amp = float((3 + 1) ** 3)

    # Example 4: UCT exploration score for child with mean=0.70, N_child=10, N_parent=100, c=sqrt(2)
    uct_val = 0.70 + math.sqrt(2.0) * math.sqrt(math.log(100.0) / 10.0)

    return {
        "graham_lower_bound_s": round(lower_bound, 4),
        "graham_list_upper_s": round(graham_list_upper, 4),
        "graham_ratio_upper_s": round(graham_ratio_bound, 4),
        "jain_unfair": round(jain_unfair, 6),
        "jain_fair": round(jain_fair, 6),
        "retry_amplification_factor": retry_amp,
        "uct_score_example": round(uct_val, 6),
    }


def default_kestrel_workload() -> list[TaskNode]:
    """Controlled 10-task Kestrel multi-tenant dependency & fix DAG with OR-group & transient retry."""
    return [
        # Bulk low-weight nightly dependency bumps (tenant: deps, weight 1.0)
        TaskNode("dep_parse_lock", "deps", 1.0, 25.0, 20, deadline_s=120.0),
        TaskNode("dep_urllib", "deps", 1.0, 30.0, 30, deadline_s=130.0, deps=("dep_parse_lock",)),
        TaskNode("dep_pydantic", "deps", 1.0, 35.0, 35, deadline_s=140.0, deps=("dep_parse_lock",)),
        TaskNode("dep_integration", "deps", 1.0, 20.0, 25, deadline_s=180.0, deps=("dep_urllib", "dep_pydantic")),
        # High-priority security patch (tenant: security, weight 4.0) with tight deadline & 1 transient retry
        TaskNode("sec_cve_scan", "security", 4.0, 12.0, 15, deadline_s=45.0, transient_failures=1),
        TaskNode("sec_patch_apply", "security", 4.0, 15.0, 20, deadline_s=65.0, deps=("sec_cve_scan",)),
        # Speculative OR-group for ledger migration fix (tenant: ledger, weight 2.0)
        TaskNode("fix_fast_branch", "ledger", 2.0, 14.0, 18, deadline_s=90.0, or_group="mig_fix"),
        TaskNode("fix_slow_branch", "ledger", 2.0, 40.0, 30, deadline_s=90.0, or_group="mig_fix"),
        # Normal operational ticket + one cancelled ticket
        TaskNode("ops_digest_tune", "ops", 1.5, 18.0, 15, deadline_s=110.0),
        TaskNode("ops_obsolete_pr", "ops", 1.5, 20.0, 20, deadline_s=150.0, cancel_at_s=5.0),
    ]


def main() -> None:
    wl = default_kestrel_workload()
    print("=== Chapter 16 Math Verification ===")
    for k, v in compute_ch16_math_examples().items():
        print(f"  {k}: {v}")
    print("\n=== Simulated Scheduling Strategy Comparison (2 workers, 10-task Kestrel DAG) ===")
    for pol in ("fifo", "critical_path_edf", "weighted_fair", "work_stealing"):
        m = simulate_schedule(wl, policy=pol, workers=2)
        print(
            f"  {m.policy:18s} | makespan={m.makespan_s:6.1f}s | q_delay={m.mean_queue_delay_s:5.1f}s | "
            f"util={m.utilisation:.3f} | cost={m.total_cost_pence:3d}p | ok={m.completed} canc={m.cancelled} "
            f"miss={m.deadline_misses} | jain={m.jain_fairness:.4f} | recov={m.recovered_failures}"
        )


if __name__ == "__main__":
    main()
