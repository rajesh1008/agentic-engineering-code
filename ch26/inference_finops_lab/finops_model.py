"""Chapter 26 Model Engineering, KV-Cache Mathematics & AI FinOps Laboratory.

Implements exact reproducible formulas for:
1. Transformer KV-cache memory footprint (bytes & GiB) with GQA & PagedAttention savings.
2. Quantised weight VRAM estimation (FP16, INT8, INT4) for local/self-hosted capacity sizing.
3. Cost per independently verified task including retry amplification & human review cost.
4. Self-hosted GPU vs managed API break-even utilisation sensitivity analysis.
5. Tiered confidence/complexity model router with budget fallback.

All prices and utilisation curves are explicitly labelled illustrative assumptions unless
substituted with live invoice data. Offline, deterministic, Python 3.10+ stdlib only.
"""
from __future__ import annotations

from dataclasses import dataclass


def kv_cache_gib(
    num_layers: int,
    num_kv_heads: int,
    head_dim: int,
    seq_len: int,
    batch_size: int,
    bytes_per_elem: int = 2,
) -> float:
    """Exact KV-cache size in GiB: 2 (K&V) * L * n_kv * d_head * S * B * bytes / 2^30."""
    total_bytes = 2 * num_layers * num_kv_heads * head_dim * seq_len * batch_size * bytes_per_elem
    return round(total_bytes / (1024 ** 3), 6)


def model_weights_gib(params_billions: float, bits_per_weight: int, overhead_factor: float = 1.15) -> float:
    """Approximate model weights + activation/runtime overhead in GiB."""
    raw_bytes = params_billions * 1e9 * (bits_per_weight / 8.0) * overhead_factor
    return round(raw_bytes / (1024 ** 3), 4)


def cost_per_verified_task(
    inference_cost_gbp: float,
    infra_cost_gbp: float,
    review_cost_gbp: float,
    expected_attempts: float,
    p_verified: float,
) -> float:
    """Full unit economics: ((inference + infra) * expected_attempts + review) / p_verified."""
    if not (0.0 < p_verified <= 1.0):
        raise ValueError("p_verified must be in (0, 1]")
    total = (inference_cost_gbp + infra_cost_gbp) * expected_attempts + review_cost_gbp
    return round(total / p_verified, 4)


def self_host_vs_managed_breakeven_util(
    gpu_hourly_gbp: float,
    peak_tokens_per_sec: float,
    managed_gbp_per_million_tok: float,
) -> float:
    """Minimum sustained utilisation u in (0, 1] at which self-hosting beats managed per-token pricing.

    Self-host cost per million tokens at utilisation u = gpu_hourly / (u * peak_tok_s * 3600 / 1e6).
    Break-even u* = gpu_hourly / (managed_price_per_M * peak_tok_s * 3600 / 1e6).
    """
    max_m_tokens_per_hr = (peak_tokens_per_sec * 3600.0) / 1e6
    u_star = gpu_hourly_gbp / (managed_gbp_per_million_tok * max_m_tokens_per_hr)
    return round(u_star, 6)


@dataclass(frozen=True)
class RouteDecision:
    tier: str
    model: str
    reason: str


def route_model(
    complexity: str,
    remaining_budget_pence: int,
    primary_available: bool = True,
) -> RouteDecision:
    """Budget- and availability-aware model router with deterministic fallback."""
    if remaining_budget_pence < 20:
        return RouteDecision("small_local", "slm-8b-q4", "budget_floor_fallback")
    if complexity == "low":
        return RouteDecision("small_fast", "fast-small-v1", "low_complexity_route")
    if complexity == "high" and primary_available and remaining_budget_pence >= 100:
        return RouteDecision("frontier_reasoning", "frontier-reasoner-v1", "high_complexity_route")
    return RouteDecision("mid_tier", "balanced-coder-v1", "fallback_or_balanced_route")
