# Adapter and composition contracts

Python 3.10+, standard library. Run in this directory:

    python -m unittest -v
    python contracts.py

Compare the deterministic demonstration to `expected.txt`. The tests import the preceding `../kernel_lab/kernel.py` rather than copying or replacing it. `PipelinePort` exercises context assembly, manifest resolution and registry narrowing at the actual local harness's model port; the host's separate ledger still checks business authorisation. The two event dialects are invented fixtures, not OpenAI, Anthropic or Google API schemas. No network, API keys or paid calls are needed. The grammar demonstration is a finite language with character tokens, not a general JSON grammar compiler, an LLM or a BPE implementation. Byte-count budgets are fixture units, not measured provider tokens. Manifest revision strings are host-pinned identifiers, not signature verification. Host metadata and plugin declarations are trusted inputs; no plugin code is executed. The interceptor only intersects sets. It is not a process isolation boundary. The fixture's model ignores the assembled context, so these tests establish plumbing and isolation invariants, not model adherence or context quality. Kernel approval digests are not authentication. Do not connect this lab to real business systems.

Tests cover deterministic context snapshots, tenant/epoch filtering, mandatory budget overflow, duplicate identity rejection, dependency cycles and missing dependencies, revisions and capability grants, monotonic registry narrowing, request correlation, terminal/refusal/truncation handling, duplicate JSON keys, grammar dead ends, wrong-but-well-formed proposals, integration through the original SQLite kernel, and independent ledger verification.
