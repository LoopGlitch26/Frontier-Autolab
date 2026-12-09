"""Worlds: the frozen evaluator a lab is scored against. It is fixed when the lab starts and computed in code, never
typed by a model.

- sim: a simulated market with hidden rules, seeded per lab. A bet's score is its simulated revenue after 24 months
  against the best revenue any bet could earn there: 100 times the square root of that share, so a quarter of the
  best scores 50.
- founder: the live market. A bet's score is an evidence score computed from its verified claims.
- history: replay; scored against frozen answer keys (not wired yet, so it falls back to the evidence score).
"""

import hashlib
import math
import random

LAYERS = ["workflow", "data", "verification", "marketplace", "infrastructure", "service"]
CHANNELS = ["direct", "partners", "self-serve", "community"]
SEGMENTS = ["small businesses", "mid-market", "enterprise", "consumers", "developers"]


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


class SimulatedMarket:
    """Hidden demand by (segment, layer), a price each segment tolerates, channel efficiency, and noise."""

    def __init__(self, seed):
        rng = random.Random(hashlib.sha256(f"market:{seed}".encode()).hexdigest())
        self.demand = {(s, l): rng.uniform(0.1, 1.0) ** 2 for s in SEGMENTS for l in LAYERS}
        self.price = {s: rng.choice([49, 99, 199, 499, 1999]) for s in SEGMENTS}
        self.channel = {c: rng.uniform(0.5, 1.2) for c in CHANNELS}
        self.size = {s: rng.choice([2_000, 8_000, 20_000, 60_000, 200_000]) for s in SEGMENTS}
        self.seed = seed

    def revenue(self, bet, trial=0):
        """Annual revenue after 24 months for a bet {segment, layer, price, channel}; a new trial redraws the noise."""
        seg = bet.get("segment") if bet.get("segment") in SEGMENTS else SEGMENTS[0]
        layer = bet.get("layer") if bet.get("layer") in LAYERS else LAYERS[0]
        channel = bet.get("channel") if bet.get("channel") in CHANNELS else CHANNELS[0]
        price = clamp(float(bet.get("price") or self.price[seg]), 1, 100_000)
        fit = math.exp(-abs(math.log(price / self.price[seg])))  # 1 at the tolerated price, falls off either side
        adoption = 0.08 * self.demand[(seg, layer)] * self.channel[channel] * fit
        noise = random.Random(f"{self.seed}:{trial}:{seg}:{layer}:{channel}:{round(price)}").uniform(0.9, 1.1)
        return self.size[seg] * adoption * price * 12 * noise

    def best(self):
        return max(self.revenue({"segment": s, "layer": l, "channel": c, "price": self.price[s]})
                   for s in SEGMENTS for l in LAYERS for c in CHANNELS)

    def score(self, bet, trial=0):
        rev = self.revenue(bet, trial)
        return round(100 * math.sqrt(min(1.0, rev / self.best())), 1), rev


def evidence_score(quotes, sources, metrics, findings):
    """0-100 from a bet's verified evidence: quotes, the distinct sources behind them, a number read by code, and
    findings that tie claims together."""
    return round(35 * min(1, quotes / 4) + 20 * min(1, sources / 3) + 20 * min(1, metrics) + 25 * min(1, findings / 2), 1)
