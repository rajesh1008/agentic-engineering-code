**GOLDEN.** One module per format version under `ledgerd/importers/`; register it in `ledgerd/importers/registry.py`.
Exception: a bank that changes only a header row may share a module, with a test for each header.
<!-- topic=importer-layout paths=ledgerd/importers/** lock= -->
*Traces to: KES-415 (registry key collision, August 2026).*

**IRON.** Never rename or remove an existing registry key.
<!-- topic=registry-keys paths=ledgerd/importers/** lock= -->
*Traces to: KES-415.*

**GOLDEN.** Prefer a maintained parsing library over hand-rolled parsing when one exists.
<!-- topic=dependencies paths=ledgerd/importers/** lock= -->
*Traces to: a 2025 review argument about hand-written CSV quoting.*
