# Chapter 25 Technology Homeostasis & Phoenix Regeneration Lab (`ch25/phoenix_lab`)

Demonstrates regenerating identical business intent across two distinct storage backends (in-memory dict V1 vs SQLite transactional V2), verifying differential semantic equivalence and SHA-256 state checksums, and modelling discrete-time proportional homeostasis feedback stability (`|1 - K_p| < 1`).

```bash
python3 -m unittest -v test_phoenix_regen
```
