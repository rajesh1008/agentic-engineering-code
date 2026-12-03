"""Chapter 29 Organisational Economics, Orchestration Tax & Review-Queue Modelling Laboratory.

Models:
1. Human review queue stability (M/M/c / bottleneck throughput):
   effective_delivery_rate(N) = min(N * agent_rate * p_verified, human_review_capacity)
   showing diminishing marginal returns once N agents saturate senior review bandwidth!
2. Orchestration tax & net organisational output:
   NetOutput(N) = EffectiveVerified(N) - coord_overhead(N) - rework_cost(N)
   computing the optimal fleet size N* where adding another agent turns marginal benefit negative!
3. Multi-dimensional SPACE scorecard rejecting raw PR/LOC volume as a proxy for productivity.

Offline, deterministic, Python 3.10+ stdlib only.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class OrgCapacityPoint:
    agents: int
    raw_prs_per_day: float
    verified_prs_per_day: float
    delivered_prs_per_day: float
    review_queue_growth_per_day: float
    net_value_units: float


def model_orchestration_tax(
    max_agents: int,
    prs_per_agent_day: float = 4.0,
    p_first_pass_verified: float = 0.75,
    human_review_cap_per_day: float = 12.0,
    value_per_merged_pr: float = 10.0,
    rework_penalty_per_failed_pr: float = 3.0,
    coordination_tax_coeff: float = 0.65,
) -> tuple[list[OrgCapacityPoint], int]:
    """Sweep fleet size N=1..max_agents and find optimal N* maximising net organisational value."""
    pts: list[OrgCapacityPoint] = []
    for n in range(1, max_agents + 1):
        raw = n * prs_per_agent_day
        verified = raw * p_first_pass_verified
        failed = raw - verified
        delivered = min(verified, human_review_cap_per_day)
        queue_growth = max(0.0, verified - human_review_cap_per_day)
        # Quadratic pairwise coordination overhead + review-queue triage tax
        coord_tax = coordination_tax_coeff * n * (n - 1) / 2.0 + 1.5 * queue_growth
        net_val = delivered * value_per_merged_pr - failed * rework_penalty_per_failed_pr - coord_tax
        pts.append(
            OrgCapacityPoint(
                agents=n,
                raw_prs_per_day=round(raw, 2),
                verified_prs_per_day=round(verified, 2),
                delivered_prs_per_day=round(delivered, 2),
                review_queue_growth_per_day=round(queue_growth, 2),
                net_value_units=round(net_val, 2),
            )
        )
    best_n = max(pts, key=lambda p: p.net_value_units).agents
    return pts, best_n
