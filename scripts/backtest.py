"""Replays the Deals page's rules on the recorded prices: would its suggestions have made money?

    .venv\\Scripts\\python scripts\\backtest.py [--db market.db] [--start 2026-12-05 --end 2026-12-19] [--step 8]

For every ``step`` hours it builds the page as it was then (only older prices) and follows each "dip" for three
days, the life of a listing. A deal counts as sold when the market's cheapest listing was at or above our price in
at least two later snapshots; otherwise the unit goes at the final price, minus the fee for listing it again.
That is an approximation: it knows prices, not whether a buyer came, and it assumes one unit per deal.
The database is only read. Takes about ten seconds per simulated week.
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import statistics
import time
from bisect import bisect_right
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

from aion2market import dashboard, pricing
from aion2market.market import sell_fee_pct
from aion2market.store import Store

DAY = 86400.0


def open_copy(path: str) -> Store:
    """An in-memory copy, so the app's own database is never written to."""
    store = Store(":memory:")
    src = sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True)
    try:
        src.backup(store.db)
    finally:
        src.close()
    return store


def outcome(price: float, sell_at: float, future: list[tuple], fee_pct: float) -> tuple[bool, float]:
    """(sold at our price, return on the money spent)."""
    keep = 1 - fee_pct / 100
    if sum(p >= sell_at for _, p, _ in future) >= 2:
        return True, sell_at * keep / price - 1
    last = min(statistics.median(p for _, p, _ in future[-3:]), sell_at)
    return False, last * (keep - pricing.RELIST_FEE) / price - 1


def replay(path: str, times: list[float]) -> list[dict]:
    store = open_copy(path)
    server, fee = dashboard.default_server(store), sell_fee_pct(store)
    full = dashboard.load_series(store, server)
    out = []
    for now in times:
        known = {k: s[:i] for k, s in full.items() if (i := bisect_right(s, now, key=lambda p: p[0]))}
        rows = dashboard.item_rows(store, now=now, server_id=server, series=known, compare=False)["items"]
        for r in dashboard.deals(rows, fee):
            plan = r["deal"]["plan"]
            series = full[r["item_key"]]
            future = [p for p in series[len(known[r["item_key"]]):] if p[0] <= now + pricing.LISTING_DAYS * DAY]
            if not plan or now - r["ts"] > DAY / 2 or len(future) < 4 or future[-1][0] < now + DAY * 1.5:
                continue                # not a dip, a stale price, or too few later prices to judge it
            sold, gain = outcome(r["price"], plan["sell_at"], future, fee)
            out.append({"ts": now, "key": r["item_key"], "price": r["price"], "chance": plan["chance"],
                        "expected": plan["expected_pct"] / 100, "sold": sold, "gain": gain})
    store.close()
    return out


def report(name: str, deals: list[dict]) -> None:
    if not deals:
        print(f"{name}: no deals to judge")
        return
    # One mistyped bargain can return 50x; capped so it can't carry the average.
    gains = [min(d["gain"], 2.0) for d in deals]
    spent = [min(d["price"], 2e6) for d in deals]
    print(f"{name}: {len(deals)} deals, {len({d['key'] for d in deals})} items | "
          f"sold {statistics.mean(d['sold'] for d in deals):.0%} (predicted {statistics.mean(d['chance'] for d in deals):.0%}) | "
          f"profitable {statistics.mean(g > 0 for g in gains):.0%} | return: median {statistics.median(gains):+.1%}, "
          f"mean {statistics.mean(gains):+.1%}, per Kinah spent {sum(g * s for g, s in zip(gains, spent, strict=True)) / sum(spent):+.1%}")


def main() -> int:
    default = Path(os.environ.get("LOCALAPPDATA", "")) / "aion2market" / "market.db"
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", default=str(default))
    ap.add_argument("--start", help="YYYY-MM-DD (default: 17 days ago)")
    ap.add_argument("--end", help="YYYY-MM-DD (default: 3 days ago)")
    ap.add_argument("--step", type=float, default=8, help="hours between replayed moments")
    args = ap.parse_args()
    start = datetime.fromisoformat(args.start).timestamp() if args.start else time.time() - 17 * DAY
    end = datetime.fromisoformat(args.end).timestamp() if args.end else time.time() - 3 * DAY
    times = [start + i * args.step * 3600 for i in range(int((end - start) / (args.step * 3600)) + 1)]
    if not times:
        ap.error("--end is before --start")
    workers = min(4, os.cpu_count() or 1, len(times))
    size = -(-len(times) // workers)
    chunks = [times[i:i + size] for i in range(0, len(times), size)]
    with ProcessPoolExecutor(workers) as pool:
        deals = [d for part in pool.map(replay, [args.db] * len(chunks), chunks) for d in part]
    half = start + (end - start) / 2
    report("first half ", [d for d in deals if d["ts"] < half])
    report("second half", [d for d in deals if d["ts"] >= half])
    report("all        ", deals)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
