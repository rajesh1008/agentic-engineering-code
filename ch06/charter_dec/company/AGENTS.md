# kestrel-charter: rules for every Kestrel repository (v1.3.0)

**IRON.** Never commit secrets, customer statement files or production data dumps.
<!-- topic=secrets paths=** lock=company -->
*Traces to: the 2024 laptop-loss review.*

**IRON.** No new runtime dependency without a ticket that names it and a reviewer from platform.
<!-- topic=dependencies paths=** lock=company -->
*Traces to: KES-140, a transitive package that pulled in a crypto miner during a 2025 audit scare.*

**GOLDEN.** Money is Decimal pence and is rounded once, half-up, at the line level.
Exception: FX conversion rounds at the conversion step and records the rate used.
<!-- topic=money-rounding paths=** lock= -->
*Traces to: ADR-0004 (November 2025).*

**GOLDEN.** Every service emits `request_id` on every log line.
<!-- topic=logging paths=** lock=company -->
*Traces to: Rahul's on-call queries depend on it.*

**PREF.** Commit messages use the imperative mood. Enforced by the commit-msg hook, not by agents.
<!-- topic=commit-style paths=** lock= -->
