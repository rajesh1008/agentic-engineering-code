"""Local, read-only scheduling experiment. No model, network or business effect."""
import asyncio
import hashlib
import json
import math
import random
import statistics
import time
from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class Case:
    id: int
    arrival: float
    delays: tuple[float, float]
    fault: str = ""


def cohort(seed, n=48):
    rng = random.Random(seed)
    return [Case(i, i * .004, (rng.uniform(.006, .012), rng.uniform(.007, .014)))
            for i in range(n)]


def expected(case):
    # Independent fixture rule: two revision-bound read values, not a model claim.
    return (case.id * 7 + 3, case.id * 11 + 5)


class Fixture:
    def __init__(self, capacity):
        self.slots = asyncio.BoundedSemaphore(capacity)
        self.active = self.peak = self.calls = 0

    async def read(self, c, branch):
        async with self.slots:
            self.active += 1
            self.peak = max(self.peak, self.active)
            self.calls += 1
            try:
                await asyncio.sleep(c.delays[branch])
                if c.fault == "raise" and branch == 0:
                    raise ValueError("fixture fault")
                value = c.id * (7 if branch == 0 else 11) + (3 if branch == 0 else 5)
                return value + int(c.fault == "wrong" and branch == 1)
            finally:
                self.active -= 1


async def measure(cases, *, parallel, capacity=4, deadline=.5):
    if capacity < 1 or deadline <= 0 or len({c.id for c in cases}) != len(cases):
        raise ValueError("invalid experiment")
    fixture = Fixture(capacity)
    origin = time.monotonic()

    async def request(c):
        due = origin + c.arrival
        await asyncio.sleep(max(0, due - time.monotonic()))
        start = time.monotonic()
        status, result = "held", None
        try:
            # Deadline includes scheduler delay and waiting for branch permits.
            async with asyncio.timeout(max(0, due + deadline - start)):
                if parallel:
                    async with asyncio.TaskGroup() as group:
                        a = group.create_task(fixture.read(c, 0))
                        b = group.create_task(fixture.read(c, 1))
                    result = (a.result(), b.result())
                else:
                    result = (await fixture.read(c, 0), await fixture.read(c, 1))
                if time.monotonic() > due + deadline:
                    status, result = "timeout", None
                else:
                    status = "verified" if result == expected(c) else "held"
        except TimeoutError:
            status = "timeout"
        except (ValueError, ExceptionGroup):
            status = "held"
        return {"id": c.id, "status": status, "value": result,
                "latency_ms": round((time.monotonic()-due)*1000, 3),
                "start_delay_ms": round((start-due)*1000, 3)}

    rows = await asyncio.gather(*(request(c) for c in cases))
    assert fixture.active == 0
    return {"rows": rows, "peak": fixture.peak, "calls": fixture.calls,
            "elapsed_ms": round((time.monotonic()-origin)*1000, 3)}


def summarise(run):
    values = sorted(r["latency_ms"] for r in run["rows"])
    return {"n": len(values), "verified": sum(r["status"] == "verified" for r in run["rows"]),
            "held": sum(r["status"] == "held" for r in run["rows"]),
            "timeout": sum(r["status"] == "timeout" for r in run["rows"]),
            "p50_ms": round(statistics.median(values), 3),
            "p95_ms": values[math.ceil(.95*len(values))-1],
            "peak": run["peak"], "calls": run["calls"], "elapsed_ms": run["elapsed_ms"]}


async def experiment():
    # Fixed parallel-only candidate; not the rejected R12A cheap-route candidate.
    cases = cohort(130212)
    result = []
    for capacity in (4, 2):
        for rep in range(3):
            for parallel in ((False, True) if rep % 2 == 0 else (True, False)):
                result.append({"capacity": capacity, "rep": rep, "parallel": parallel,
                               **summarise(await measure(cases, parallel=parallel, capacity=capacity))})
    return {"seed": 130212, "workload_sha256": hashlib.sha256(json.dumps([asdict(c) for c in cases],sort_keys=True).encode()).hexdigest(),
            "runs": result}

if __name__ == "__main__":
    print(json.dumps(asyncio.run(experiment()), indent=2, sort_keys=True))
