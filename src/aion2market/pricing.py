"""What an item can really be sold for: a target price with the chance of it selling, instead of "its average".

A listing lives three days, so the question is whether the market's cheapest listing will be at or above
our price some time in the next three days. The best predictor found in this app's own price history is
how much of the last 7 and last 2 days the price already spent there; CHANCE_* turn that share into a
chance. They were fitted on 5-12 December 2026 and checked on two other periods with scripts/backtest.py;
rerun that after changing anything here.
"""
from __future__ import annotations

from bisect import bisect_left

DAY = 86400.0
LISTING_DAYS = 3                    # how long a market listing stays up
# One observed price speaks for at most this long, so a gap in the data doesn't count as a stable price,
# and many snapshots minutes apart don't outweigh a quiet day.
MAX_HOLD = DAY
WINDOWS = (7, 2)                    # days; the shares of both are averaged
TARGET_QUANTILES = (0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8)
CHANCE_BASE, CHANCE_SLOPE = 0.05, 0.4
RELIST_FEE = 0.02                   # not sold in time: listing it again costs about this share of the price
MIN_RISE = 1.03                     # a target closer to the current price than this isn't worth waiting for


def time_weights(points: list[tuple], now: float, days: float) -> list[tuple[float, float]]:
    """(price, seconds it was the price) within the last ``days``, from time-ordered (ts, price, ...) points."""
    start = now - days * DAY
    out = []
    for i in range(bisect_left(points, start - MAX_HOLD, key=lambda p: p[0]), len(points)):
        ts, price = points[i][0], points[i][1]
        end = points[i + 1][0] if i + 1 < len(points) else now
        held = min(end, now, ts + MAX_HOLD) - max(ts, start)
        if held > 0:
            out.append((price, held))
    return out


def share_at_or_above(weights: list[tuple[float, float]], price: float) -> float:
    total = sum(w for _, w in weights)
    return sum(w for p, w in weights if p >= price) / total if total else 0.0


def quantile(weights: list[tuple[float, float]], q: float) -> float:
    ordered = sorted(weights)
    need, seen = q * sum(w for _, w in ordered), 0.0
    for price, w in ordered:
        seen += w
        if seen >= need:
            return price
    return ordered[-1][0]


def sell_plan(points: list[tuple], price: float, now: float, fee_pct: float) -> dict | None:
    """The price to list at with the best expected result, for a unit bought (or held) at the current ``price``.

    sell_at: that price; chance: of selling there within LISTING_DAYS; profit: per unit if it does;
    expected: per unit on average, when the rest is sold at today's price after paying to list again;
    wait_gain_pct: how much more listing there brings on average than selling now, in % (for items you own).
    None when no recent price is far enough above the current one."""
    week, recent = (time_weights(points, now, d) for d in WINDOWS)
    if not week or price <= 0:
        return None
    keep = 1 - fee_pct / 100
    best = None
    for target in {quantile(week, q) for q in TARGET_QUANTILES}:
        if target < price * MIN_RISE:
            continue
        share = (share_at_or_above(week, target) + share_at_or_above(recent, target)) / 2
        chance = CHANCE_BASE + CHANCE_SLOPE * share
        proceeds = chance * target * keep + (1 - chance) * price * (keep - RELIST_FEE)
        if best is None or proceeds > best[0]:
            best = (proceeds, target, chance)
    if best is None:
        return None
    proceeds, target, chance = best
    return {"sell_at": target, "chance": round(chance, 2), "profit": round(target * keep - price),
            "expected": round(proceeds - price), "expected_pct": round((proceeds / price - 1) * 100, 1),
            "wait_gain_pct": round((proceeds / (price * keep) - 1) * 100, 1)}
