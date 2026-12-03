"""Kestrel's price table for the Chapter 26 labs (fictional vendor tiers, GBP per million tokens).

The cache multipliers match the ones one provider's prompt-caching page listed on 1 December 2026
(write = 1.25 x base input for a 5-minute entry, read = 0.1 x base input). The base prices are invented.
"""
PRICE_TABLE_VERSION = "pt-2030-07"
TIERS = {
    #            input   output   (GBP per 1M tokens)
    "large@2030-04": (4.00, 20.00),
    "mid@2030-02":   (1.20,  6.00),
    "small@2030-05": (0.10,  0.40),
}
CACHE_WRITE, CACHE_READ = 1.25, 0.10
ALIAS = {"large": "large@2030-04", "mid": "mid@2030-02", "small": "small@2030-05"}

def call_cost(model, fresh_in, out, cache_read=0, cache_write=0):
    """Cost in GBP of one call. fresh_in = uncached input tokens."""
    pin, pout = TIERS[ALIAS.get(model, model)]
    return (fresh_in * pin + cache_write * pin * CACHE_WRITE + cache_read * pin * CACHE_READ + out * pout) / 1e6
