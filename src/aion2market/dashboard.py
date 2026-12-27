"""Local web UI: every item's price and how much it changed since the previous
market listing, over 7 days and over 30 days.

    python -m aion2market.dashboard            # http://127.0.0.1:8765

Only listens on 127.0.0.1 and only touches data/market.db (item names and the
watchlist are the only things it writes).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import socket
import statistics
import time
import urllib.parse
import webbrowser
from collections import Counter, defaultdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path

from . import __version__, conversions, iteminfo, pricing, updates
from .bound import UNTRADABLE, merge
from .market import sell_fee_pct, world_fee_pct
from .store import Store

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DAY = 86400.0
# Opening the market and then an item gives several snapshots seconds apart;
# anything closer than this to the current value counts as the same listing.
SESSION_GAP = 300.0
# A market scan covers at least this share of the items seen in the last 30 days; an item missing from
# the newest scan isn't for sale. Item searches and small shared updates only tell about their own items.
SCAN_SHARE = 0.5
WINDOWS = {"week": 7 * DAY, "month": 30 * DAY}
SPARK_POINTS = 40
# Bogus listings (a lone 10,000,000 placeholder, a mistyped 1 kinah) would otherwise dominate the
# changes. A price counts as an outlier when it is above HIGH x or below 1/LOW x the item's 30-day
# median; items with fewer than MIN_POINTS recent prices are left alone.
OUTLIER_HIGH = 3.0
OUTLIER_LOW = 4.0
OUTLIER_MIN_POINTS = 5
# The reference price everything is compared with ("7 gün ort." in the UI): the mean of the last
# TYPICAL_DAYS days' prices, outliers left out.
TYPICAL_DAYS = 7
TYPICAL_MIN_POINTS = 3


def typical_bounds(prices: list[float]) -> tuple[float, float, float] | None:
    """(median, lowest normal price, highest normal price), or None with too little data."""
    if len(prices) < OUTLIER_MIN_POINTS:
        return None
    med = statistics.median(prices)
    return med, med / OUTLIER_LOW, med * OUTLIER_HIGH


def typical_price(points: list[tuple[float, float]], now: float) -> float | None:
    """Mean of the last TYPICAL_DAYS days' (ts, price) points, outliers against the 30-day median
    left out; None without a 30-day median or with fewer than TYPICAL_MIN_POINTS such prices."""
    bounds = typical_bounds([p for t, p in points if t >= now - 30 * DAY])
    if not bounds:
        return None
    week = [p for t, p in points if t >= now - TYPICAL_DAYS * DAY and bounds[1] <= p <= bounds[2]]
    return round(statistics.fmean(week), 2) if len(week) >= TYPICAL_MIN_POINTS else None


def _pct(now: float, base: float | None) -> float | None:
    return None if not base else round((now - base) / base * 100, 2)


def _downsample(points: list, n: int) -> list:
    if len(points) <= n:
        return points
    step = (len(points) - 1) / (n - 1)
    return [points[round(i * step)] for i in range(n)]


def _base(series: list[tuple], cutoff: float, current_ts: float) -> tuple[tuple | None, bool]:
    """Value at ``cutoff`` (last point at or before it); if history is shorter, the oldest
    point from an earlier listing, flagged partial."""
    before = [p for p in series if p[0] <= cutoff]
    if before:
        return before[-1], False
    first = series[0]
    return (first, True) if first[0] < current_ts - SESSION_GAP else (None, True)


def last_scan(series: dict[str, list[tuple]], now: float) -> float | None:
    """Time of the newest snapshot of the newest market scan (see SCAN_SHARE), or None without one."""
    recent = [(p[0], key) for key, s in series.items() for p in s if p[0] >= now - 30 * DAY]
    need = max(1, math.ceil(len({key for _, key in recent}) * SCAN_SHARE))
    recent.sort(reverse=True)
    window, newest = Counter[str](), 0
    for ts, key in recent:
        window[key] += 1
        while recent[newest][0] - ts > SESSION_GAP:
            old = recent[newest][1]
            window[old] -= 1
            if not window[old]:
                del window[old]
            newest += 1
        if len(window) >= need:
            return recent[newest][0]
    return None


def default_server(store: Store) -> int | None:
    """This computer's own market server, else the one with the newest data."""
    home = store.home_server()
    if home:
        return home
    servers = [s for s in store.servers() if not s["world"]] or store.servers()
    return servers[0]["server_id"] if servers else None


def load_series(store: Store, server_id: int | None) -> dict[str, list[tuple[float, float, int]]]:
    series: dict[str, list[tuple[float, float, int]]] = defaultdict(list)
    for key, ts, price, count in store.db.execute(
            "SELECT item_key, ts, min_unit_price, sale_count FROM price_snapshots WHERE server_id = ? ORDER BY ts",
            (server_id,)):
        series[key].append((ts, price, count))
    return series


def world_compare(r: dict | None, w: dict | None, fee_pct: float, world_fee_pct: float) -> dict | None:
    """Server market vs. World Market for one item: where it is cheaper to buy now, and where a sale nets more.

    Buyers pay the listed price on both, so buying compares prices alone. Selling compares what is left after
    each market's tax, at the price one would list at there (the cheapest listing; its 7-day average when that
    listing is a bogus far-above-normal one)."""
    if not w:
        return None
    here = bool(r and r["count"])
    there = bool(w["count"])

    def ask(x):
        return x["typical"] if x.get("suspect") == "high" and x.get("typical") else x["price"]

    out = {"price": w["price"], "count": w["count"], "ts": w["ts"], "listed": there,
           "typical": w.get("typical"), "suspect": w.get("suspect"),
           "buy": None, "buy_saving": None, "buy_pct": None,
           "sell": None, "sell_net": None, "sell_net_server": None, "sell_gain": None}
    if r and here and there:
        a, b = r["price"], w["price"]
        out["buy"] = "world" if b < a else "server" if a < b else "same"
        out["buy_saving"] = round(abs(a - b))
        out["buy_pct"] = round(abs(a - b) / max(a, b) * 100, 1)
    elif there:
        out["buy"] = "world"            # only the World Market has it
    elif here:
        out["buy"] = "server"
    net_world = ask(w) * (1 - world_fee_pct / 100) if there else None
    net_server = ask(r) * (1 - fee_pct / 100) if here and r else None
    out["sell_net"] = round(net_world) if net_world is not None else None
    out["sell_net_server"] = round(net_server) if net_server is not None else None
    if net_world is not None and net_server is not None:
        out["sell"] = "world" if net_world > net_server else "server"
        out["sell_gain"] = round(abs(net_world - net_server))
    elif net_world is not None:
        out["sell"] = "world"
    elif net_server is not None:
        out["sell"] = "server"
    return out


def world_rows(store: Store, server_id: int | None, now: float | None = None) -> tuple[int | None, dict[str, dict]]:
    """(World Market id, its item rows by key) to compare ``server_id`` against; nothing when that is the World
    Market itself or it has never been seen."""
    world = store.world_server()
    if world is None or server_id == world:
        return None, {}
    rows = item_rows(store, now=now, server_id=world, compare=False)["items"]
    return world, {r["item_key"]: r for r in rows}


def item_rows(store: Store, now: float | None = None, server_id: int | None = None,
              series: dict | None = None, compare: bool = True) -> dict:
    """Every item on ``server_id`` with its price changes; with ``compare``, each row also carries ``world``
    (see world_compare) once the World Market has been seen."""
    now = now or time.time()
    server_id = server_id or default_server(store)
    if series is None:
        series = load_series(store, server_id)
    out = _item_rows(store, now, server_id, series)
    if not compare:
        return out
    world, wrows = world_rows(store, server_id, now)
    fee, wfee = sell_fee_pct(store), world_fee_pct(store)
    out.update({"world_server": world, "fee_pct": fee, "world_fee_pct": wfee})
    if world is None:
        return out
    for row in out["items"]:
        row["world"] = world_compare(row, wrows.get(row["item_key"]), fee, wfee)
    return out


def latest_origin(store: Store, server_id: int | None) -> str | None:
    """Where the newest price on ``server_id`` came from: 'local' (read from the game on this computer),
    'exchange' (aion2.exchange) or 'shared' (the shared store); None without any."""
    row = store.db.execute("SELECT origin FROM price_snapshots WHERE server_id = ? ORDER BY ts DESC LIMIT 1",
                           (server_id,)).fetchone()
    return row[0] if row else None


def _item_rows(store: Store, now: float, server_id: int | None, series: dict) -> dict:
    if not series:
        return {"items": [], "latest": None, "latest_origin": None, "first": None, "now": now,
                "server_id": server_id}

    names = dict(store.named_items())
    info = store.item_info()
    watch = dict(store.watchlist())
    latest = max(s[-1][0] for s in series.values())
    first = min(s[0][0] for s in series.values())
    scan = last_scan(series, now) or latest
    fee = world_fee_pct(store) if server_id == store.world_server() else sell_fee_pct(store)

    items = []
    for key, s in series.items():
        ts, price, count = s[-1]
        bounds = typical_bounds([p[1] for p in s if p[0] >= now - 30 * DAY])
        if bounds:
            _, lo, hi = bounds
            clean = [p for p in s if lo <= p[1] <= hi]      # bases never come from outliers
            suspect = "high" if price > hi else "low" if price < lo else None
        else:
            clean, suspect = s, None
        # A current price far above normal is a lone bogus listing: no change is shown for it.
        # Far below normal is kept (it may be a real bargain) but flagged.
        current = None if suspect == "high" else price
        prev = next((p for p in reversed(clean) if p[0] < ts - SESSION_GAP), None)
        recent = [p for p in clean if p[0] >= now - 30 * DAY]
        official = info.get(key, {})
        row = {
            "item_key": key, "name": names.get(key) or official.get("name"), "custom_name": key in names,
            "official_name": official.get("name"), "icon": official.get("icon"),
            "grade": official.get("grade"), "grade_name": official.get("grade_name"),
            "category": official.get("category"), "type": official.get("type"),
            # Missing from the newest market scan means nobody sells it now: 0 listings,
            # with the last seen price and count kept for reference.
            "price": price, "count": count if ts >= scan - SESSION_GAP else 0, "last_count": count, "ts": ts,
            "listed": ts >= scan - SESSION_GAP,
            "watched": key in watch, "target": watch.get(key),
            "typical": typical_price([(p[0], p[1]) for p in s], now), "suspect": suspect,
            "median30": bounds[0] if bounds else None,
            # normal (non-outlier) 30-day range and how many days it covers, for the deals page
            "low30": min(p[1] for p in recent) if recent else None,
            "high30": max(p[1] for p in recent) if recent else None,
            "history_days": round((ts - recent[0][0]) / DAY, 1) if recent else 0,
            "prev": {"price": prev[1] if prev else None, "ts": prev[0] if prev else None,
                     "change": _pct(current, prev[1] if prev else None) if current else None,
                     "count": prev[2] if prev else None},
            "spark": [[round(p[0]), p[1]] for p in
                      _downsample([p for p in clean if p[0] >= now - 30 * DAY], SPARK_POINTS)],
        }
        for name, span in WINDOWS.items():
            base, partial = _base(clean, now - span, ts) if clean else (None, True)
            row[name] = {"price": base[1] if base else None, "ts": base[0] if base else None,
                         "change": _pct(current, base[1] if base else None) if current else None,
                         "partial": partial}
        # Where to list it and how likely that sells (see pricing); never from a bogus listing.
        row["plan"] = pricing.sell_plan(clean, price, now, fee) if row["count"] and suspect != "high" else None
        items.append(row)
    return {"items": items, "latest": latest, "latest_origin": latest_origin(store, server_id),
            "first": first, "now": now, "server_id": server_id}


# What makes an item worth buying now; every threshold is shown to the user as a reason.
# scripts/backtest.py replays these rules on the recorded prices; rerun it after changing one.
DEAL_MIN_EXPECTED = 10.0      # buying now and listing at the plan's price returns >= 10 % on average, after the fee
DEAL_MIN_LISTINGS = 5         # thinner markets lost money: nobody trades them, or one listing sets the price
DEAL_MIN_DAYS = 3.0           # enough history for "normal" to mean something
DEAL_MIN_DROP = -5.0          # a drop worth naming as a reason
DEAL_SLIDE = 0.20             # the last week's average this far under the 30-day median: a slide, not a dip
DEAL_FULL_LIQUIDITY = 10      # listings at which liquidity stops adding to the score
CONVERT_MIN_LISTINGS = 2      # converting needs no history, only something to buy
DEAL_MIN_CONVERT = 0.10       # or: converting it and selling the result leaves >= 10 % of its price after the fee


WEEKDAYS = {"tr": ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"],
            "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]}

# Texts the API hands to the UI, per language (?lang=tr|en); Turkish is the default.
TEXTS = {
    "tr": {
        "under_avg": "7 gün ortalamasının %{p:.0f} altında",
        "fell_week": "7 günde %{p:.0f} düştü",
        "fell_prev": "son listelemeden beri %{p:.0f} düştü",
        "near_bottom": "30 günün en dibine yakın",
        "plan": "{t} fiyatından listele: 3 günde satılma ihtimali yaklaşık %{c:.0f}, satılırsa vergi sonrası adet başı +{v}",
        "wait": "{t} fiyatından listele: 3 günde satılma ihtimali yaklaşık %{c:.0f}; şimdi satmaktan ortalama %{p:.0f} fazla bırakır",
        "listings": "{n} ilan",
        "suspect_low": "30 günlük medyanın çok altında: fırsat da olabilir, hatalı ilan da",
        "sliding": "Bir haftadır düşüşte; dip daha aşağıda olabilir",
        "check": "En ucuz ilan uydurma görünüyor; 7 gün ortalamasından sat",
        "over_avg": "7 gün ortalamasının %{p:.0f} üstünde",
        "rose_week": "7 günde %{p:.0f} yükseldi",
        "hold": "7 gün ortalamasının %{p:.0f} altında; yükselmesini bekle",
        "normal": "7 gün ortalaması civarında",
        "note_drop": "son listelemede %{p:.0f} düştü",
        "note_bottom": "30 günün dibinde",
        "note_suspect": "hatalı ilan olabilir",
        "note_sliding": "haftadır düşüyor",
        "world_cheaper": "Dünya marketinde %{p:.0f} daha ucuz ({v})",
        "note_world": "dünya marketinde %{p:.0f} daha ucuz",
        "sell_world": "Dünya marketinde satmak vergi sonrası adet başı +{v} fazla bırakır",
        "convert": "{n} × {name} yapıp satarsan vergi sonrası adet başı +{v}",
        "note_convert": "→ {n} × {name}",
        "rebuy": "{name} ile geri al: adet başı ~{b}; şimdi satıp geri alırsan vergi sonrası +{v} (toplam +{t})",
        "rebuy_market": "marketten adet başı ~{b}'den geri al; şimdi satıp geri alırsan vergi sonrası +{v} (toplam +{t})",
        "keep": "Şimdi satıp geri almak vergiyi karşılamıyor",
        "keep_normal": "Fiyat normalinin belirgin üstünde değil (sıçrama yok), satarsan pahalıya geri alabilirsin",
        "thin": "elindeki {n} adet, markette {c} ilan var; hepsini satmak fiyatı düşürebilir",
    },
    "en": {
        "under_avg": "{p:.0f}% under its 7-day average",
        "fell_week": "fell {p:.0f}% in 7 days",
        "fell_prev": "fell {p:.0f}% since the last listing",
        "near_bottom": "near its 30-day bottom",
        "plan": "list at {t}: about {c:.0f}% chance to sell within 3 days, netting +{v} each after tax if it does",
        "wait": "list at {t}: about {c:.0f}% chance to sell within 3 days; brings {p:.0f}% more than selling now on average",
        "listings": "{n} listings",
        "suspect_low": "far under the 30-day median: could be a bargain or a mistyped listing",
        "sliding": "Falling for a week; the bottom may be lower",
        "check": "The cheapest listing looks bogus; sell at the 7-day average",
        "over_avg": "{p:.0f}% over its 7-day average",
        "rose_week": "rose {p:.0f}% in 7 days",
        "hold": "{p:.0f}% under its 7-day average; wait for it to recover",
        "normal": "around its 7-day average",
        "note_drop": "dropped {p:.0f}% at the last listing",
        "note_bottom": "at its 30-day bottom",
        "note_suspect": "may be a mistyped listing",
        "note_sliding": "falling all week",
        "world_cheaper": "{p:.0f}% cheaper on the World Market ({v})",
        "note_world": "{p:.0f}% cheaper on the World Market",
        "sell_world": "Selling on the World Market leaves +{v} more each after tax",
        "convert": "turned into {n} × {name} and sold, nets +{v} each after tax",
        "note_convert": "→ {n} × {name}",
        "rebuy": "buy back via {name} at ~{b} each; selling now and buying back nets +{v} each after tax (+{t} total)",
        "rebuy_market": "buy back on the market at ~{b} each; selling now and buying back nets +{v} each after tax (+{t} total)",
        "keep": "Selling now and buying back doesn't cover the tax",
        "keep_normal": "The price isn't clearly above its normal (no spike), so you may buy back higher",
        "thin": "you hold {n}, the market has {c} listings; selling all may push the price down",
    },
}


def lang_of(value: str | None) -> str:
    return value if value in TEXTS else "tr"


def text(lang: str, key: str, **kw) -> str:
    return TEXTS[lang_of(lang)][key].format(**kw)


def fmt_int(v: float, lang: str) -> str:
    return f"{v:,.0f}".replace(",", "." if lang_of(lang) == "tr" else ",")
PATTERN_MIN_POINTS = 20        # an item needs this many 30-day prices to count in a weekday pattern


def weekday_pattern(series: dict[str, list[tuple]], now: float,
                    min_per_day: int = PATTERN_MIN_POINTS) -> list[float | None]:
    """Typical price per local weekday (Mon..Sun) relative to the week's average, in percent.

    Each price is divided by its own item's 30-day median (outliers dropped), so cheap and expensive
    items weigh the same. Per weekday the ratios are averaged with the top and bottom 10 % cut off (a
    plain median sits at exactly 1.0 because many prices don't move for days), then shown against the
    mean over all days."""
    ratios: list[list[float]] = [[] for _ in range(7)]
    for points in series.values():
        recent = [(t, p) for t, p, *_ in points if t >= now - 30 * DAY]
        bounds = typical_bounds([p for _, p in recent])
        if not bounds or len(recent) < PATTERN_MIN_POINTS:
            continue
        med, lo, hi = bounds
        for t, p in recent:
            if lo <= p <= hi:
                ratios[time.localtime(t).tm_wday].append(p / med)
    means = [_trimmed_mean(r) if len(r) >= min_per_day else None for r in ratios]
    known = [m for m in means if m is not None]
    if not known:
        return [None] * 7
    week = statistics.mean(known)
    return [None if m is None else round((m / week - 1) * 100, 1) for m in means]


def _trimmed_mean(values: list[float], cut: float = 0.1) -> float:
    v = sorted(values)
    k = int(len(v) * cut)
    return statistics.mean(v[k:len(v) - k] or v)


def pattern_summary(pattern: list[float | None], lang: str = "tr") -> dict | None:
    known = [(v, i) for i, v in enumerate(pattern) if v is not None]
    if len(known) < 5:
        return None
    (lo, lo_day), (hi, hi_day) = min(known), max(known)
    days = WEEKDAYS[lang_of(lang)]
    return {"by_day": pattern, "cheapest": days[lo_day], "dearest": days[hi_day],
            "cheapest_day": lo_day, "dearest_day": hi_day, "spread": round(hi - lo, 1)}


def sell_price(r: dict | None) -> float | None:
    """What to count on for one unit of something made or bought to resell: the cheapest listing, but never more
    than its 7-day average (a lone high listing is a wish, not a price); None when nobody lists it."""
    if not r or not r["count"]:
        return None
    typical = r.get("typical")
    if r.get("suspect") == "high":
        return typical
    return min(r["price"], typical) if typical else r["price"]


def cheapest_source(key: str, by_key: dict[str, dict]) -> tuple[dict, int, float] | None:
    """(source row, units of ``key`` per source, cost per unit of ``key``) of the cheapest listed item that
    converts into ``key`` (see conversions), or None."""
    best = None
    for src, y in conversions.sources(key):
        r = by_key.get(src)
        if r and r["count"] and r.get("suspect") != "high" and (best is None or r["price"] / y < best[2]):
            best = (r, y, r["price"] / y)
    return best


def best_output(key: str, by_key: dict[str, dict], fee_pct: float) -> tuple[dict, int, float] | None:
    """(output row, units per ``key``, what they sell for after the fee) of the most valuable thing ``key``
    converts into, among items listed now; None when nothing it converts into is listed."""
    best = None
    for dst, y in conversions.outputs(key):
        r = by_key.get(dst)
        price = sell_price(r)
        if r and price:
            net = price * y * (1 - fee_pct / 100)
            if best is None or net > best[2]:
                best = (r, y, net)
    return best


def _label(r: dict) -> str:
    return r.get("name") or r.get("official_name") or r["item_key"]


def _brief(r: dict) -> dict:
    return {k: r.get(k) for k in ("item_key", "name", "price", "count", "icon", "grade_name")}


def conversion_table(rows: list[dict], fee_pct: float) -> list[dict]:
    """Every crafting material vs. the cheapest thing that converts into it (Odyle of its grade, or itself /
    Odyle a grade or more higher, broken down): whether converting beats buying it (for crafting) or leaves a
    profit after selling it (per unit of the material)."""
    by_key = {r["item_key"]: r for r in rows}
    out = []
    for key in conversions.PLACE:
        mat = by_key.get(key)
        src = cheapest_source(key, by_key)
        sell = sell_price(mat)
        if not mat or not sell or not src:
            continue
        srow, y, unit = src
        sell_net = sell * (1 - fee_pct / 100) - unit
        out.append({"material": _brief(mat), "source": {**_brief(srow), "yield": y},
                    "unit_cost": round(unit, 1),
                    "craft_saving": round(mat["price"] - unit),       # convert instead of buying it
                    "sell_profit": round(sell_net),                   # buy the source, convert, sell
                    "sell_profit_pct": round(sell_net / unit * 100, 1)})
    return sorted(out, key=lambda m: -m["sell_profit_pct"])


def deals(rows: list[dict], fee_pct: float = 12.0, lang: str = "tr") -> list[dict]:
    """Items worth buying now, best first. Two kinds, an item can be both:

    dip: listed at its plan's price (see pricing.sell_plan) it returns at least DEAL_MIN_EXPECTED on average,
      counting the chance that it doesn't sell
    convert: a crafting material that, converted (see conversions) and sold at today's prices, leaves at least
      DEAL_MIN_CONVERT after the fee

    score = expected return % (capped at 100, beyond that it's mostly mistyped listings) x liquidity (0.5-1.0)"""
    by_key = {r["item_key"]: r for r in rows}
    out = []
    for r in rows:
        typical, price, plan = r.get("typical"), r["price"], r.get("plan")
        if not r["count"] or r["count"] < CONVERT_MIN_LISTINGS or r.get("suspect") == "high":
            continue
        conv = best_output(r["item_key"], by_key, fee_pct)
        conv_profit = conv[2] - price if conv else None
        convert = conv_profit is not None and conv_profit >= price * DEAL_MIN_CONVERT
        dip = bool(plan and typical and r["count"] >= DEAL_MIN_LISTINGS and r.get("history_days", 0) >= DEAL_MIN_DAYS
                   and plan["expected_pct"] >= DEAL_MIN_EXPECTED)
        if not dip and not convert:
            continue
        low, high = r.get("low30"), r.get("high30")
        position = 0.0 if not low or high is None or high <= low else max(0.0, min(1.0, (price - low) / (high - low)))
        liquidity = min(1.0, r["count"] / DEAL_FULL_LIQUIDITY)
        sliding = bool(typical and r.get("median30") and typical < r["median30"] * (1 - DEAL_SLIDE))
        score, reasons = 0.0, []
        note: list[dict] = []
        discount = (typical - price) / typical if typical else 0.0
        saving = typical - price if typical else 0.0
        if dip and plan:
            score = min(100.0, plan["expected_pct"]) * (0.5 + 0.5 * liquidity)
            if discount > 0:
                reasons.append(text(lang, "under_avg", p=discount * 100))
            reasons.append(text(lang, "plan", t=fmt_int(plan["sell_at"], lang), c=plan["chance"] * 100,
                                v=fmt_int(plan["profit"], lang)))
        convert_info = None
        if conv and conv_profit is not None and convert:
            out_row, y, net = conv
            if not dip:     # compared with what the conversion lists for, before the fee, like the dip's average
                worth = y * (sell_price(out_row) or 0)
                discount, saving = (worth - price) / worth, worth - price
            score = max(score, min(100.0, conv_profit / price * 100) * (0.5 + 0.5 * liquidity))
            reasons.append(text(lang, "convert", n=y, name=_label(out_row), v=fmt_int(conv_profit, lang)))
            note.append({"text": text(lang, "note_convert", n=y, name=_label(out_row))})
            convert_info = {"item_key": out_row["item_key"], "name": _label(out_row), "yield": y,
                            "sell_price": sell_price(out_row), "net": round(net), "profit": round(conv_profit)}
        if r["week"]["change"] is not None and r["week"]["change"] <= DEAL_MIN_DROP:
            reasons.append(text(lang, "fell_week", p=-r["week"]["change"]))
        if r["prev"]["change"] is not None and r["prev"]["change"] <= DEAL_MIN_DROP:
            reasons.append(text(lang, "fell_prev", p=-r["prev"]["change"]))
        if position <= 0.15:
            reasons.append(text(lang, "near_bottom"))
        # What to count on per unit: the plan's average result, or converting and selling now.
        profits = [p for p in (plan["expected"] if dip and plan else None, conv_profit if convert else None) if p is not None]
        net_profit = max(profits)
        reasons.append(text(lang, "listings", n=r["count"]))
        warnings = []
        if r.get("suspect") == "low":
            warnings.append(text(lang, "suspect_low"))
        if sliding:
            warnings.append(text(lang, "sliding"))
        warning = " · ".join(warnings) or None
        # One short line for the table: only what its columns don't already show.
        if r["prev"]["change"] is not None and r["prev"]["change"] <= DEAL_MIN_DROP:
            note.append({"text": text(lang, "note_drop", p=-r["prev"]["change"])})
        if position <= 0.15:
            note.append({"text": text(lang, "note_bottom")})
        if r.get("suspect") == "low":
            note.append({"text": text(lang, "note_suspect"), "warn": True})
        if sliding:
            note.append({"text": text(lang, "note_sliding"), "warn": True})
        w = r.get("world")
        if w and w["buy"] == "world" and w["buy_saving"]:
            reasons.append(text(lang, "world_cheaper", p=w["buy_pct"], v=fmt_int(w["price"], lang)))
            note.append({"text": text(lang, "note_world", p=w["buy_pct"]), "warn": True})
        out.append({**r, "deal": {"score": round(score, 1), "discount": round(discount * 100, 1),
                                  "saving": round(saving), "position": round(position, 2),
                                  "reasons": reasons, "warning": warning, "sliding": sliding, "note": note,
                                  "kinds": [k for k, on in (("dip", dip), ("convert", convert)) if on],
                                  "convert": convert_info,
                                  "profit_via": "convert" if convert_info and net_profit == conv_profit else "flip",
                                  "plan": plan if dip else None,
                                  "net_profit": round(net_profit),
                                  "profit_pct": round(net_profit / price * 100, 1)}})
    return sorted(out, key=lambda r: -r["deal"]["score"])


CROSS_MIN_SELL_LISTINGS = 2   # a market with a single listing has no price to sell at
CROSS_MAX_AGE = 2 * DAY       # older prices on either side say nothing about now
FULL_CONFIDENCE = 5           # listings on the selling side at which a profit counts fully when ranking


def confidence(listings: int | None) -> float:
    """How far a profit is trusted when ranking, from the number of listings where the item would be sold."""
    return min(1.0, (listings or 0) / FULL_CONFIDENCE)


def cross_market(rows: list[dict], fee_pct: float, world_fee_pct: float, limit: int = 60,
                 now: float | None = None) -> list[dict]:
    """Items that pay to buy on one market and sell on the other right now, after the selling market's tax.

    The selling side counts at sell_price() and needs CROSS_MIN_SELL_LISTINGS; bogus far-above-normal listings are
    never used on either side. Most Kinah per unit first, thin selling markets ranked down (see confidence)."""
    now = now or time.time()
    ranked: list[tuple[float, dict]] = []
    for r in rows:
        w = r.get("world")
        if (not w or not r["count"] or not w["count"] or r.get("suspect") == "high" or w.get("suspect") == "high"
                or now - min(r["ts"], w["ts"]) > CROSS_MAX_AGE):
            continue
        a, b = r["price"], w["price"]
        sell_here, sell_there = sell_price(r) or 0.0, sell_price(w) or 0.0
        options = []
        if w["count"] >= CROSS_MIN_SELL_LISTINGS:       # buy on the server market, sell on the World Market
            options.append((sell_there * (1 - world_fee_pct / 100) - a, "to_world", a, sell_there, w["count"]))
        if r["count"] >= CROSS_MIN_SELL_LISTINGS:       # buy on the World Market, sell here
            options.append((sell_here * (1 - fee_pct / 100) - b, "to_server", b, sell_here, r["count"]))
        if not options:
            continue
        profit, direction, cost, sell_at, listings = max(options)
        if profit <= 0:
            continue
        found = ({k: r[k] for k in ("item_key", "name", "official_name", "icon", "grade_name", "category",
                                    "watched", "price", "count", "typical")}
                   | {"world": w, "direction": direction, "profit": round(profit), "sell_at": round(sell_at),
                      "ts": min(r["ts"], w["ts"]), "profit_pct": round(profit / cost * 100, 1)})
        ranked.append((profit * confidence(listings), found))
    ranked.sort(key=lambda x: -x[0])
    return [found for _, found in ranked[:limit]]


SELL_PREMIUM = 0.10     # "sell": at least 10 % above the item's 7-day average ...
SELL_RISE = 15.0        # ... or up at least 15 % over 7 days
HOLD_DISCOUNT = 0.10    # "wait": at least 10 % under that average
WAIT_GAIN = 5.0         # ... or listing at the plan's higher price brings at least 5 % more than selling now


# Crafting materials: sell a spike and buy back later only when it clears the tax by this share of the buy-back cost.
REBUY_MIN_GAIN = 0.05
# ... and only into a spike: at least this much over the item's own 7-day average and above its 30-day median.
# Without it a structurally cheaper conversion route would say "sell" at any normal price.
REBUY_SPIKE = 0.10


def rebuy_advice(r: dict, by_key: dict[str, dict], fee_pct: float, owned: int, lang: str = "tr") -> dict | None:
    """For a held crafting material: sell it now and buy it back later ("rebuy"), or keep it for crafting ("keep").

    Selling at the cheapest listing S pays when S x (1 - fee) - B >= REBUY_MIN_GAIN x B and S is a spike: at least
    REBUY_SPIKE over the item's own 7-day average and above its 30-day median (not a new normal). B, the buy-back cost per unit, is the cheapest normal (7-day average) route:
    the item itself or anything that converts into it, divided by its yield. None for anything else, items without a
    7-day average or a listing, and items whose cheapest listing is bogus."""
    key = r["item_key"]
    if (not conversions.is_material(key) or not r.get("typical") or not r["count"]
            or r.get("suspect") == "high"):
        return None
    route = (r["typical"], r, 1)
    for src, y in conversions.sources(key):
        sr = by_key.get(src)
        if sr and sr.get("typical") and sr["typical"] / y < route[0]:
            route = (sr["typical"] / y, sr, y)
    buy_back, via, y = route
    listed = r["price"]
    sell = max(1.0, listed - 1)          # what the page tells you to list at: one under the cheapest listing
    profit = sell * (1 - fee_pct / 100) - buy_back
    median = r.get("median30")
    pays = profit >= REBUY_MIN_GAIN * buy_back
    spike = median is not None and listed > median and listed >= r["typical"] * (1 + REBUY_SPIKE)
    rebuy = pays and spike
    amounts = {"b": fmt_int(buy_back, lang), "v": fmt_int(profit, lang), "t": fmt_int(profit * owned, lang)}
    if not rebuy:
        why = text(lang, "keep" if not pays else "keep_normal")
    elif via is r:
        why = text(lang, "rebuy_market", **amounts)
    else:
        why = text(lang, "rebuy", name=f"{_label(via)} ÷{y}" if y > 1 else _label(via), **amounts)
    thin = owned > r["count"]
    if thin:
        why += " · " + text(lang, "thin", n=fmt_int(owned, lang), c=fmt_int(r["count"], lang))
    return {"signal": "rebuy" if rebuy else "keep", "why": why, "sell_price": sell,
            "buy_back": round(buy_back, 1), "via_key": via["item_key"], "via_name": _label(via), "yield": y,
            "profit_unit": round(profit), "profit_total": round(profit * owned), "thin": thin}


INVENTORY_PLACES = ("bag", "warehouse", "all")


def inventory_place(value: str) -> str:
    """A requested inventory place, or "bag" for anything else."""
    return value if value in INVENTORY_PLACES else "bag"


def owned_total(store: Store) -> tuple[float | None, dict[str, int]]:
    """(when it last changed, item key -> count) over the bag and the warehouse together."""
    bag_ts, bag = store.latest_inventory()
    wh_ts, warehouse = store.latest_warehouse()
    owned = dict(bag)
    for key, count in warehouse.items():
        owned[key] = owned.get(key, 0) + count
    return max((t for t in (bag_ts, wh_ts) if t is not None), default=None), owned


def inventory_view(store: Store, server_id: int | None = None, lang: str = "tr", place: str = "bag",
                   now: float | None = None) -> dict:
    """The latest bag, warehouse or both (summed per item) priced at this server's current market,
    with a sell/wait signal per item."""
    place = inventory_place(place)
    bag_ts, bag = store.latest_inventory()
    wh_ts, warehouse = store.latest_warehouse()
    if place == "bag":
        ts, owned = bag_ts, bag
    elif place == "warehouse":
        ts, owned = wh_ts, warehouse
    else:
        ts, owned = owned_total(store)
    owned = {k: n for k, n in owned.items() if k not in UNTRADABLE}      # this page is about selling
    sid = server_id or default_server(store)
    series = load_series(store, sid)
    rows = {r["item_key"]: r for r in item_rows(store, now=now, server_id=sid, series=series)["items"]}
    fee = sell_fee_pct(store)
    pattern = pattern_summary(weekday_pattern(series, now or time.time()), lang)
    items, unpriced = [], []
    for key, count in owned.items():
        r = rows.get(key)
        if not r or not r["count"]:
            unpriced.append({"item_key": key, "name": store.name(key), "count": count,
                             "last_price": r["price"] if r else None,
                             "world_price": r["world"]["price"]
                             if r and r.get("world") and r["world"]["listed"] else None})
            continue
        typical, price = r.get("typical"), r["price"]
        bogus = r.get("suspect") == "high"          # a lone silly listing is not a price you can sell at
        plan = r.get("plan")
        # Nor is a far-too-cheap one a price to undercut: list at the plan's price instead.
        mistyped = r.get("suspect") == "low"
        ask = typical if bogus and typical else plan["sell_at"] if mistyped and plan else price
        premium = (price - typical) / typical if typical and not bogus else None
        week = r["week"]["change"]
        wait = bool(plan and plan["wait_gain_pct"] >= WAIT_GAIN and (premium is None or premium < 0))
        if bogus:
            signal, why = "check", text(lang, "check")
        elif plan and wait:
            signal, ask = "hold", plan["sell_at"]
            why = text(lang, "wait", t=fmt_int(ask, lang), c=plan["chance"] * 100, p=plan["wait_gain_pct"])
        elif (premium is not None and premium >= SELL_PREMIUM) or (week is not None and week >= SELL_RISE):
            signal = "sell"
            why = text(lang, "over_avg", p=premium * 100) if premium is not None and premium >= SELL_PREMIUM \
                else text(lang, "rose_week", p=week)
        elif premium is not None and premium <= -HOLD_DISCOUNT:
            signal, why = "hold", text(lang, "hold", p=-premium * 100)
        else:
            signal, why = "normal", text(lang, "normal")
        advice = rebuy_advice(r, rows, fee, count, lang)
        if advice:
            signal, why = advice["signal"], advice["why"]
        w = r.get("world")
        world_value = round(count * w["sell_net"]) if w and w["sell_net"] is not None else None
        if w and w["sell"] == "world" and w["sell_gain"]:
            why += " · " + text(lang, "sell_world", v=fmt_int(w["sell_gain"], lang))
        items.append({**r, "owned": count, "premium": None if premium is None else round(premium * 100, 1),
                      "signal": signal, "why": why, "world_value_net": world_value, "rebuy": advice,
                      "sell_where": w["sell"] if w else "server",
                      # undercut the cheapest listing by one, unless waiting pays or that listing is bogus
                      "suggest_price": max(1, round(ask) - (1 if ask == price else 0)),
                      "value_net": round(count * (typical if bogus and typical else price) * (1 - fee / 100))})
    return {"ts": ts, "place": place, "bag_ts": bag_ts, "warehouse_ts": wh_ts,
            "fee_pct": fee, "world_fee_pct": world_fee_pct(store), "world_server": store.world_server(),
            # extra Kinah from selling each item where it nets more (World Market vs. here)
            "world_gain": sum(i["owned"] * i["world"]["sell_gain"] for i in items
                              if i.get("world") and i["world"]["sell"] == "world" and i["world"]["sell_gain"]),
            "server_id": sid, "weekdays": pattern, "items": items,
            "unpriced": sorted(unpriced, key=lambda u: -(u["count"])),
            "total_value": sum(i["value_net"] for i in items),
            # worth selling now: "sell", and crafting materials to sell now and buy back later
            "sell_count": sum(1 for i in items if i["signal"] in ("sell", "rebuy")),
            "sell_value": sum(i["value_net"] for i in items if i["signal"] in ("sell", "rebuy")),
            "rebuy_value": sum(i["rebuy"]["profit_total"] for i in items if i["signal"] == "rebuy")}


MY_SALES = "/trade/v1.0/me/sales"
MY_SETTLED = "/trade/v1.0/me/earnings/changes"
MY_PENDING = "/trade/v1.0/me/earnings"


def _latest_body(store: Store, path: str) -> tuple[float | None, dict]:
    """The newest successful response to ``path`` as a dict, or (None, {}) if there is none or it's unreadable."""
    row = store.db.execute("SELECT ts, body FROM responses WHERE path = ? AND status = 200 "
                           "ORDER BY ts DESC LIMIT 1", (path,)).fetchone()
    if not row:
        return None, {}
    try:
        body = json.loads(row[1])
    except ValueError:
        return row[0], {}
    return row[0], body if isinstance(body, dict) else {}


def _rows_of(body: dict, key: str) -> list[dict]:
    rows = body.get(key)
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []


def _epoch(iso) -> float | None:
    """An ISO timestamp from the game API (e.g. "2026-11-07T15:29:29.281+09:00") as epoch seconds."""
    from datetime import datetime
    try:
        return datetime.fromisoformat(str(iso)).timestamp()
    except ValueError:
        return None


def my_sales_view(store: Store, server_id: int | None = None, lang: str = "tr") -> dict:
    """The player's own market listings and settled sales from the newest /me responses, each set against
    the item's current lowest price on this server."""
    sid = server_id or default_server(store)
    rows = {r["item_key"]: r for r in item_rows(store, server_id=sid)["items"]}
    info = store.item_info()
    fee = sell_fee_pct(store)

    def item(key: str) -> dict:
        r = rows.get(key)
        official = info.get(key, {})
        listed = bool(r and r["count"])
        return {"item_key": key, "name": (r["name"] if r else None) or store.name(key),
                "official_name": official.get("name"), "icon": official.get("icon"),
                "grade_name": official.get("grade_name"), "category": official.get("category"),
                "watched": bool(r and r["watched"]),
                "lowest": r["price"] if r and listed else None, "lowest_ts": r["ts"] if r and listed else None,
                "market_count": r["count"] if r else 0, "_suspect": r.get("suspect") if r else None,
                "world": r.get("world") if r else None}

    listings_ts, body = _latest_body(store, MY_SALES)
    listings = []
    for s in _rows_of(body, "sales"):
        try:
            key = str(s["game_item_key"])
            quantity, unit = int(s["game_item_quantity"]), float(s["unit_price"])
            sale_price = int(float(s["sale_price"]))
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        if quantity <= 0 or not math.isfinite(unit):
            continue
        row = item(key)
        lowest, suspect = row["lowest"], row.pop("_suspect")
        status = "unknown" if lowest is None else "lowest" if unit <= lowest else "undercut"
        listings.append({"sale_id": s.get("sale_id"), **row, "quantity": quantity, "unit_price": unit,
                         "sale_price": sale_price, "expires": _epoch(s.get("effective_to")), "status": status,
                         "gap_pct": round((unit - lowest) / lowest * 100, 1) if lowest else None,
                         # undercut the cheapest listing by one, unless that listing is bogus
                         "suggest_price": max(1, round(lowest) - 1)
                         if status == "undercut" and lowest is not None and suspect is None else None})
    order = {"undercut": 0, "lowest": 1, "unknown": 2}
    listings.sort(key=lambda x: (order[x["status"]], -(x["gap_pct"] if x["gap_pct"] is not None else -math.inf)))
    total = sum(x["sale_price"] for x in listings)
    try:
        net = int(float(body["total_estimated_earnings"]))
    except (KeyError, TypeError, ValueError, OverflowError):
        net = round(total * (1 - fee / 100))

    _, pending_body = _latest_body(store, MY_PENDING)
    pending = {d.get("delivery_id") for d in _rows_of(pending_body, "deliveries")} - {None}
    settled_ts, body = _latest_body(store, MY_SETTLED)
    settled = []
    for d in _rows_of(body, "deliveries"):
        try:
            key = str(d["game_item_key"])
            quantity, sale_price = int(d["game_item_quantity"]), int(float(d["sale_price"]))
            earnings = int(float(d["earnings"]))
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        if quantity <= 0:
            continue
        row = item(key)
        row.pop("_suspect")
        row.pop("official_name")
        unit = sale_price / quantity
        lowest = row["lowest"]
        settled.append({"delivery_id": d.get("delivery_id"), **row, "quantity": quantity, "sale_price": sale_price,
                        "unit_price": unit, "earnings": earnings, "sold": _epoch(d.get("registered")),
                        "pending": d.get("delivery_id") in pending,
                        "diff_pct": round((lowest - unit) / unit * 100, 1) if lowest is not None and unit else None})
    settled.sort(key=lambda x: -(x["sold"] or 0))
    return {"server_id": sid, "fee_pct": fee, "world_fee_pct": world_fee_pct(store),
            "world_server": store.world_server(),
            "listings_ts": listings_ts, "listings": listings, "listings_total": total, "listings_net": net,
            "settled_ts": settled_ts, "settled": settled,
            "settled_total": sum(x["earnings"] for x in settled),
            "pending_total": sum(x["earnings"] for x in settled if x["pending"])}


def _craft_prices(store: Store, server_id: int | None) -> tuple[dict, dict[str, dict], str | None]:
    """(item rows, prices crafting is costed at, the race whose equipment this market shows)."""
    from .crafting import detect_race
    rows = item_rows(store, server_id=server_id)
    # Only items on the market now, and never a bogus far-above-normal listing as "the price". A far-too-cheap one
    # can't supply a recipe's dozens of units, so those cost their 7-day average. "sell" is what to count on when
    # selling the result.
    prices = {r["item_key"]: {"price": r["typical"] if r.get("suspect") == "low" and r.get("typical") else r["price"],
                              "count": r["count"], "sell": sell_price(r)} for r in rows["items"]
              if r["count"] and r.get("suspect") != "high"}
    # A material can also be bought on the World Market (buyers pay no tax on either market).
    for r in rows["items"]:
        w = r.get("world")
        if r["item_key"] in prices and w and w["listed"] and w.get("suspect") != "high":
            prices[r["item_key"]]["world_price"] = w["price"]
    return rows, prices, detect_race(prices) or detect_race({r["item_key"]: r for r in rows["items"]})


def recipe_view(store: Store, key: str, server_id: int | None = None) -> dict:
    """How one item is crafted, at this server's prices (the same ones crafting_view uses), and how much of
    each material the character has (``owned``; None when no inventory was ever recorded)."""
    from .crafting import recipes_of
    _, prices, race = _craft_prices(store, server_id)
    info = store.item_info()
    recipes = recipes_of(key, prices, sell_fee_pct(store), race)
    inventory_ts, items = owned_total(store)
    owned = merge(items)
    for r in recipes:
        for m in r["materials"]:
            m["icon"] = info.get(m["item_key"], {}).get("icon")
            m["grade_name"] = info.get(m["item_key"], {}).get("grade_name")
            m["owned"] = None if inventory_ts is None else owned.get(m["item_key"], 0)
    return {"item_key": key, "recipes": recipes, "inventory_ts": inventory_ts}


THIN_LISTINGS = 3       # fewer than this and the price of a crafted item is one or two sellers' guess


def craft_rank(sale: dict) -> tuple[bool, float]:
    """Sort key for craft-and-sell: most Kinah first, but items hardly anyone sells after all others."""
    listings = sale.get("listings") or 0
    return listings < THIN_LISTINGS, -sale["sell_profit"] * confidence(listings)


def crafting_view(store: Store, server_id: int | None = None, lang: str = "tr") -> dict:
    """Buy-or-craft for every chain and craft-and-sell for every single recipe, at this server's prices."""
    from .crafting import plan, singles
    rows, prices, race = _craft_prices(store, server_id)
    info = store.item_info()
    fee = sell_fee_pct(store)
    chains = plan(prices, fee, lang, race)
    recipes = singles(prices, fee, race)

    def decorate(x):
        x.setdefault("world_price", prices.get(x["item_key"], {}).get("world_price"))
        x["icon"] = info.get(x["item_key"], {}).get("icon")
        x["grade_name"] = info.get(x["item_key"], {}).get("grade_name")

    best_sales = []
    for chain in chains:
        for step in chain["steps"]:
            for key in ("result", "normal_result"):
                t = step.get(key)
                if not t:
                    continue
                decorate(t)
                if t["sell_profit"] and t["sell_profit"] > 0:
                    best_sales.append({"slot": chain["slot"], "step": step["step"], **t, "npc": chain["npc"],
                                       "craft_cost": t["sell_cost"],
                                       "profit_pct": round(t["sell_profit"] / t["sell_cost"] * 100, 1)})
            for m in step["materials"]:
                decorate(m)
    for r in recipes:
        decorate(r)
        for m in r["materials"]:
            decorate(m)
        if r["profit"] and r["profit"] > 0:
            best_sales.append({**r, "slot": r["category"], "step": None, "craft_cost": r["cost"],
                               "market_price": r["market_price"], "sell_profit": r["profit"]})
    return {"chains": chains, "recipes": recipes, "race": race, "fee_pct": fee, "server_id": rows["server_id"],
            "world_server": rows.get("world_server"), "world_fee_pct": rows.get("world_fee_pct"),
            "latest": rows["latest"],
            "best_sales": sorted(best_sales, key=craft_rank)}


def item_detail(store: Store, key: str, server_id: int | None = None, lang: str = "tr") -> dict:
    server_id = server_id or default_server(store)
    history = store.snapshot_history(key, 0, server_id)
    ts, listings = store.latest_listings(key, server_id)
    state = store.watch_state(key)
    custom = dict(store.named_items()).get(key)
    bounds = typical_bounds([p for t, p, _ in history if t >= time.time() - 30 * DAY])
    return {
        "item_key": key, "name": store.name(key), "custom_name": custom is not None,
        "info": store.item_info().get(key),
        "typical": {"median": bounds[0], "low": bounds[1], "high": bounds[2],
                    "avg7": typical_price([(t, p) for t, p, _ in history], time.time())} if bounds else None,
        "weekdays": pattern_summary(weekday_pattern({key: history}, time.time(), min_per_day=6), lang),
        "history": [[t, p, c] for t, p, c in history],
        "searches": [[t, n, u, s] for t, n, u, s in store.listing_history(key, 0, server_id)],
        "ranges": [list(r) for r in store.ranges(key, server_id, time.time() - 31 * DAY)] if server_id else [],
        "listings": {"ts": ts or None, "rows": [[q, s, u] for q, s, u in listings[:20]], "total": len(listings)},
        "watch": {"target": state[0]} if state else None,
        "sold": sold_stats(store, key, server_id),
    }


def sold_stats(store: Store, key: str, server_id: int | None) -> dict | None:
    """The game's own 28-day sales figures for an item (average, lowest and highest sold price, units sold per day),
    from the newest time its price window was open in game; None if never."""
    path = f"/trade/v1.0/prices/{key}"
    if server_id is not None and server_id == store.world_server():
        path += f"?game_server_id={server_id}"
    elif server_id != store.home_server():
        return None                     # stored without a server id: only ever the own server's
    ts, body = _latest_body(store, path)
    try:
        sold = int(body["game_item_quantity"])
        avg, low, high = (float(body[f"{k}_unit_price"]) for k in ("average", "min", "max"))
        start, end = _epoch(body["total_from"]), _epoch(body["total_to"])
    except (KeyError, TypeError, ValueError):
        return None
    if sold <= 0 or not start or not end or end <= start:
        return None
    return {"ts": ts, "avg": avg, "low": low, "high": high, "sold": sold,
            "days": round((end - start) / DAY), "per_day": round(sold / ((end - start) / DAY), 1)}


EXCLUDE_KEY = "ui.exclude"


def clean_exclude(data) -> dict:
    """Validated hide settings: rules match on grade AND category (an empty list matches anything);
    items are hidden one by one."""
    def strings(v, limit, size=60):
        return [str(x)[:size] for x in v if isinstance(x, str) and x.strip()][:limit] if isinstance(v, list) else []
    data = data if isinstance(data, dict) else {}
    rules = []
    for r in data.get("rules", [])[:50] if isinstance(data.get("rules"), list) else []:
        if isinstance(r, dict):
            rule = {"grades": strings(r.get("grades"), 20), "categories": strings(r.get("categories"), 100)}
            if rule["grades"] or rule["categories"]:
                rules.append(rule)
    items = [k for k in strings(data.get("items"), 2000, 12) if k.isdigit()]
    return {"rules": rules, "items": items, "show_hidden": bool(data.get("show_hidden"))}


def get_exclude(store: Store) -> dict:
    try:
        return clean_exclude(json.loads(store.get_meta(EXCLUDE_KEY) or "{}"))
    except ValueError:
        return clean_exclude({})


def sync_status(store: Store) -> dict:
    """What the UI shows about the shared store: whether there is one, whether it's on and when it last synced."""
    from . import sync
    last = store.get_meta("sync.last_ok")
    return {"configured": bool(sync.share_url(store)), "enabled": sync.enabled(store),
            "last_ok": float(last) if last else None, "last_error": store.get_meta("sync.last_error")}


def npcap_status(store: Store | None = None) -> dict:
    """Whether live capture is possible and working: without Npcap the app only has the background sources.
    ``error`` is why live capture isn't running (no key file yet, capture failed); ``names_error`` why
    official item names can't be looked up on this computer."""
    from .app import NPCAP_URL, npcap_installed
    status = {"installed": npcap_installed(), "url": NPCAP_URL}
    if store is not None:
        status |= {"error": store.get_meta("capture.error"), "names_error": store.get_meta("iteminfo.last_error")}
    return status


def db_path() -> Path:
    return Path(os.environ.get("AION2_DB") or PROJECT_ROOT / "data" / "market.db")


# How much of a refused request is still read (and thrown away), and for how long at most.
REFUSED_MAX_BYTES = 65_536
REFUSED_MAX_SECONDS = 1.0


class Handler(BaseHTTPRequestHandler):
    server_version = "aion2market"

    def log_message(self, fmt, *args):      # keep the console quiet
        pass

    def _send(self, status: int, body: bytes, ctype: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data, status: int = 200) -> None:
        self._send(status, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _refuse(self) -> None:
        """403, then read what the client is still sending: closing with unread data resets the connection, and
        Windows then drops the answer before the client has read it. The body is never looked at."""
        self._send(HTTPStatus.FORBIDDEN, b"forbidden", "text/plain")
        self.close_connection = True
        deadline = time.monotonic() + REFUSED_MAX_SECONDS
        left = REFUSED_MAX_BYTES
        try:
            self.connection.shutdown(socket.SHUT_WR)        # the answer is complete; the client closes its side
            while left > 0 and (wait := deadline - time.monotonic()) > 0:
                self.connection.settimeout(wait)
                chunk = self.rfile.read1(min(left, 8192))
                if not chunk:
                    break
                left -= len(chunk)
        except OSError:                                     # timed out, or the client is already gone
            pass

    def _host_ok(self) -> bool:
        # Blocks DNS-rebinding: only our own address may be used to reach us.
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        return host in ("127.0.0.1", "localhost")

    def do_GET(self):
        if not self._host_ok():
            return self._refuse()
        path, _, query = self.path.partition("?")
        params = urllib.parse.parse_qs(query)
        server = params.get("server", [""])[0]
        server_id = int(server) if server.isdigit() else None
        lang = lang_of(params.get("lang", [""])[0])
        if path in ("/", "/index.html"):
            html = resources.files("aion2market").joinpath("web/index.html").read_bytes()
            html = html.replace(b"__VERSION__", __version__.encode())
            return self._send(200, html, "text/html; charset=utf-8")
        # Static assets: a fixed allowlist, so no request path ever reaches the file system.
        if path[1:] in ("app.css", "i18n.js", "core.js", "pages.js", "views.js", "detail.js", "tooltip.js", "main.js"):
            body = resources.files("aion2market").joinpath("web" + path).read_bytes()
            ctype = "text/css" if path.endswith(".css") else "text/javascript"
            return self._send(200, body, ctype + "; charset=utf-8")
        with _open() as store:
            if path == "/api/items":
                return self._json(item_rows(store, server_id=server_id))
            if path == "/api/deals":
                sid = server_id or default_server(store)
                series = load_series(store, sid)
                rows = item_rows(store, server_id=sid, series=series)
                fee = sell_fee_pct(store)
                return self._json({**rows, "items": deals(rows["items"], fee, lang), "fee_pct": fee,
                                   "conversions": conversion_table(rows["items"], fee),
                                   "cross": cross_market(rows["items"], fee, rows["world_fee_pct"]),
                                   "weekdays": pattern_summary(weekday_pattern(series, rows["now"]), lang),
                                   "rules": {"min_expected": DEAL_MIN_EXPECTED,
                                             "min_listings": DEAL_MIN_LISTINGS, "min_days": DEAL_MIN_DAYS,
                                             "min_convert": DEAL_MIN_CONVERT * 100}})
            if path == "/api/settings":
                return self._json({"exclude": get_exclude(store)})
            if path == "/api/inventory":
                place = inventory_place(params.get("place", [""])[0])
                return self._json(inventory_view(store, server_id, lang, place))
            if path == "/api/my-sales":
                return self._json(my_sales_view(store, server_id, lang))
            if path == "/api/crafting":
                return self._json(crafting_view(store, server_id, lang))
            if path == "/api/servers":
                return self._json({"servers": store.servers(), "home": store.home_server(),
                                   "world": store.world_server(), "fee_pct": sell_fee_pct(store),
                                   "world_fee_pct": world_fee_pct(store),
                                   "sync": sync_status(store), "npcap": npcap_status(store),
                                   "update": updates.status()})
            if path.startswith("/api/item/") and path[10:].isdigit():
                return self._json(item_detail(store, path[10:], server_id, lang))
            if path.startswith("/api/tooltip/") and path[13:].isdigit():
                # May wait a few seconds for NC; each request has its own thread and connection.
                return self._json(iteminfo.tooltip(store, path[13:]))
            if path.startswith("/api/recipe/") and path[12:].isdigit():
                return self._json(recipe_view(store, path[12:], server_id))
        self._send(HTTPStatus.NOT_FOUND, b"not found", "text/plain")

    def do_POST(self):
        # A JSON content type can't be sent cross-site without a CORS preflight, which we never allow.
        if not self._host_ok() or not (self.headers.get("Content-Type") or "").startswith("application/json"):
            return self._refuse()
        try:
            body = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 10_000)) or b"{}")
            key = str(body.get("item_key", ""))
        except (ValueError, AttributeError):
            return self._json({"error": "bad request"}, 400)
        if self.path == "/api/settings":
            exclude = clean_exclude(body.get("exclude"))
            with _open() as store:
                store.set_meta(EXCLUDE_KEY, json.dumps(exclude, ensure_ascii=False))
            return self._json({"exclude": exclude})
        if self.path == "/api/server-name":
            sid, name = str(body.get("server_id", "")), str(body.get("name") or "").strip()[:40]
            if not sid.isdigit() or not name:
                return self._json({"error": "server_id/name"}, 400)
            with _open() as store:
                store.set_server_name(int(sid), name)
            return self._json({"ok": True})
        if self.path == "/api/world-server":
            # Marks which market server is the World Market (null: none); found by itself once captured.
            sid = body.get("server_id")
            if sid is not None and not str(sid).isdigit():
                return self._json({"error": "server_id"}, 400)
            with _open() as store:
                store.set_world_server(None if sid is None else int(sid))
                return self._json({"world": store.world_server()})
        if self.path == "/api/sync":
            if not isinstance(body.get("enabled"), bool):
                return self._json({"error": "enabled"}, 400)
            from . import sync
            with _open() as store:
                sync.set_enabled(store, body["enabled"])
                return self._json(sync_status(store))
        if not key.isdigit():
            return self._json({"error": "item_key"}, 400)
        with _open() as store:
            if self.path == "/api/name":
                name = str(body.get("name") or "").strip()[:80]
                if name:
                    store.set_name(key, name)
                else:
                    store.clear_name(key)            # back to the official name, if any
                return self._json({"ok": True, "name": store.name(key)})
            if self.path == "/api/watch":
                target = body.get("target")
                if body.get("watch") is False:
                    store.unwatch(key)
                else:
                    store.watch(key, float(target) if target not in (None, "") else None, time.time())
                return self._json({"ok": True})
        self._send(HTTPStatus.NOT_FOUND, b"not found", "text/plain")


class _open:
    def __enter__(self) -> Store:
        self.store = Store(db_path())
        return self.store

    def __exit__(self, *exc) -> None:
        self.store.close()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Aion 2 market fiyat arayüzü (yerel web sayfası).")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true", help="tarayıcıyı otomatik açma")
    args = ap.parse_args(argv)
    httpd = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Arayüz: {url}  — durdurmak için Ctrl+C")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
