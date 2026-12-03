# Agentic Engineering — Companion Code Repository

Chapter-wise companion code, executable laboratories, mathematical verification suites, and the 8-chapter integrated **Kestrel Ledger Software Factory Capstone** for ***Agentic Engineering: Harness Engineering, Loop Engineering and the Craft of Building with AI Agents*** (Definitive & Visual Editions) by **Rajesh Ranjan Mahapatra**.

## Quick Start

All core laboratories run with **Python 3.10+** and the Python standard library (zero paid API keys required). Chapter 19 (`ch19/supply_chain_lab`) and Chapter 30 (`ch30/kestrel_factory_capstone`) use the local `openssl` CLI for real Ed25519 asymmetric signing and public-key verification.

```bash
git clone https://github.com/rajesh1008/agentic-engineering-code.git
cd agentic-engineering-code

# Example: run the Chapter 15 first-principles loop lab
cd ch15/reference_loop_lab && python3 -m unittest -v test_reference_loop

# Example: run the Chapter 30 8-module integrated software factory capstone
cd ../../ch30/kestrel_factory_capstone && python3 -m unittest -v test_kestrel_capstone
```

## Chapter-Wise Directory Index

| Chapter | Title & Folder | Python Files | Key Laboratories & Modules |
|---|---|---:|---|
| **Ch 01** | [From Vibe Coding to Agentic Engineering](./ch01/) | 6 | `foundations/`, `prs/` |
| **Ch 02** | [Agent = Model + Harness](./ch02/) | 5 | chapter scripts |
| **Ch 03** | [The New Economics of Software Delivery](./ch03/) | 11 | `expected/`, `finops/` |
| **Ch 04** | [Intent Contracts, Specs and Definitions of Done](./ch04/) | 14 | `expected/`, `gatelab/`, `samples/` |
| **Ch 05** | [Context Is a Budget](./ch05/) | 9 | `budgetlab/`, `charter_oct/`, `charter_sep/`, `expected/` |
| **Ch 06** | [The Charter: Instruction Files, Rule Files, Skills and Primitives](./ch06/) | 50 | `charter_dec/`, `charter_nov/`, `charterlab/`, `expected/` |
| **Ch 07** | [Memory, State and Progress Across Sessions](./ch07/) | 20 | `expected/`, `graph_memory/`, `handoffs/`, `retrieval_benchmark/` |
| **Ch 08** | [Tools, MCP and the Agent-Computer Interface](./ch08/) | 13 | `browser_lab/`, `expected/`, `policy_gateway/`, `wire_lab/` |
| **Ch 09** | [Anatomy of a Harness](./ch09/) | 27 | `adapter_lab/`, `contracts/`, `expected/`, `fixture/` |
| **Ch 10** | [Spec-Driven Development and Design](./ch10/) | 17 | `design/`, `expected/`, `formal_lab/`, `generated/` |
| **Ch 11** | [Automated Guardrails, Tests and Gates](./ch11/) | 32 | `expected/`, `fixture/`, `independent_lab/`, `release_lab/` |
| **Ch 12** | [Sandboxes, Permissions, Identity and Safe Autonomy](./ch12/) | 14 | `broker_lab/`, `expected/`, `fixture/`, `lineage_lab/` |
| **Ch 13** | [Optimising and Evolving the Harness](./ch13/) | 14 | `expected/`, `fixture/`, `inbox/`, `optimisation_lab/` |
| **Ch 14** | [Multi-Agent Systems, Handoffs and the A2A Protocol](./ch14/) | 11 | `coordination_lab/`, `durable_lab/`, `expected/`, `wire_lab/` |
| **Ch 15** | [The Agent Loop from First Principles](./ch15/) | 10 | `expected/`, `reference_loop_lab/` |
| **Ch 16** | [Loop Engineering](./ch16/) | 13 | `expected/`, `scheduler_lab/`, `specs/` |
| **Ch 17** | [Long-Running and Background Agents, and Their Cost](./ch17/) | 20 | `durable_workflow_lab/`, `expected/`, `work_test_morning/`, `work_test_report_57_open_pr/` |
| **Ch 18** | [Orchestration Engineering: Workflows, Graphs, State Machines and Sagas](./ch18/) | 15 | `distributed_coord_lab/`, `expected/` |
| **Ch 19** | [The Software Factory: Operating Models, Dark and Lights-On](./ch19/) | 11 | `expected/`, `policies/`, `supply_chain_lab/` |
| **Ch 20** | [Evaluating Agents and Reading Benchmarks](./ch20/) | 15 | `data/`, `expected/`, `stat_eval_lab/` |
| **Ch 21** | [Reviewing and Owning Generated Code](./ch21/) | 15 | `expected/`, `prs/`, `review_protocol_lab/` |
| **Ch 22** | [Observability, Telemetry and Agent Operations](./ch22/) | 12 | `agentops_otel_lab/`, `expected/` |
| **Ch 23** | [Deploying Distributed Agent Systems](./ch23/) | 11 | `expected/`, `manifests/`, `platform_k8s_lab/` |
| **Ch 24** | [Legacy Systems: Reverse Engineering with Agents](./ch24/) | 22 | `expected/`, `legacy/`, `modernisation_lab/`, `posting/` |
| **Ch 25** | [Technology Homeostasis and Phoenix Architectures](./ch25/) | 20 | `expected/`, `phoenix_lab/`, `sample_ledgerd/` |
| **Ch 26** | [Buy, Build or Grow: Model Routing, SLMs and Token FinOps](./ch26/) | 14 | `expected/`, `inference_finops_lab/` |
| **Ch 27** | [Security, Safety, Responsible AI and Ethics](./ch27/) | 12 | `expected/`, `security_defense_lab/` |
| **Ch 28** | [Governance: The Org Charter, Policy and the Composable Enterprise](./ch28/) | 7 | `expected/`, `governance_control_plane_lab/` |
| **Ch 29** | [Teams, Roles, the Orchestration Tax and the Engineer as Maestro](./ch29/) | 10 | `expected/`, `org_economics_lab/` |
| **Ch 30** | [Capstone: An Agentic Delivery System, End to End](./ch30/) | 7 | `expected/`, `kestrel_factory_capstone/` |
| **Shared** | [Common Utilities](./common/) | 2 | Shared fixtures and helpers |

## Repository Highlights

- **Zero-API deterministic execution:** Scripted agent policies allow every harness, scheduler, statistical gate, and security test to run reproducibly offline.
- **Real system primitives:** SQLite transactional ledgers (`ch09`, `ch15`, `ch17`, `ch18`, `ch30`), real OS `SIGKILL` crash-and-reconciliation (`ch17/durable_workflow_lab`), live loopback HTTP coordination & OTLP trace collectors (`ch18/distributed_coord_lab`, `ch22/agentops_otel_lab`), and real OpenSSL Ed25519 signing/verification (`ch19/supply_chain_lab`, `ch30/kestrel_factory_capstone`).
- **Integrated Capstone (`ch30/kestrel_factory_capstone/`):** Directly imports and composes eight chapter modules (`ch09`, `ch15`, `ch19`, `ch20`, `ch21`, `ch22`, `ch27`, `ch28`) into one end-to-end verifiable software factory.

---

&copy; Rajesh Ranjan Mahapatra · [rajeshrmahapatra.com](https://rajeshrmahapatra.com) · [LinkedIn](https://linkedin.com/in/rajeshranjanmahapatra)
