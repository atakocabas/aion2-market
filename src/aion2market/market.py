"""Turn decrypted market exchanges (qos-api.g.nc.com server market, api.g.nc.com World Market) into
stored observations."""
from __future__ import annotations

import json
import time
import urllib.parse
from collections import defaultdict
from datetime import datetime

from .http1 import HttpMessage
from .store import Store

MARKET_HOST = "qos-api.g.nc.com"
# The World Market's trade API is on api.g.nc.com (TLS 1.2), the server market's on qos-api.g.nc.com.
WORLD_HOST = "api.g.nc.com"
MARKET_HOSTS = (MARKET_HOST, WORLD_HOST)
TRADE_PREFIX = "/trade/"                 # every trade response body is kept raw, for re-parsing later
SALES_PREFIX = "/trade/v1.0/sales/"
ME_PREFIX = "/trade/v1.0/me/"            # the player's own sales/earnings: stored raw for later use
SUMMARY_PATH = "/trade/v1.0/sales/valid/summary/min_unit_price"
PAGES_PATH = "/trade/v1.0/sales/valid/pages"
POLICIES_PATH = "/trade/v1.0/policies"
DEFAULT_FEE_PCT = 12.0                   # policies list 10 % + 2 %; used until the game sends its own
# World Market (cross-server, same faction and region, since 25 Nov 2026). Its policies (captured
# 30 Nov 2026 for game_server_id 73, "aion2global73") list 20 % + 2 %.
WORLD_FEE_PCT = 22.0
# Market server ids are five digits (12306 ...); the World Market's are small: 73 seen for EU Asmodians.
WORLD_SERVER_IDS = frozenset({73})
WORLD_MAX_ID = 999
# A request that says "world" but carries no server id of its own (or the server market's) is kept
# under this id so its prices never mix with the server market's.
WORLD_FALLBACK_ID = 1


def is_market_host(sni: str | None, host: str = MARKET_HOST) -> bool:
    """Whether a TLS server name is one of the trade APIs (both markets by default, else ``host``)."""
    if not sni:
        return False
    return sni in MARKET_HOSTS if host == MARKET_HOST else host in sni


def sell_fee_pct(store: Store) -> float:
    """Total market fee taken from a sale, in percent (from the latest policies the game loaded)."""
    try:
        return float(store.get_meta("market.fee_pct", str(DEFAULT_FEE_PCT)))
    except ValueError:
        return DEFAULT_FEE_PCT


def world_fee_pct(store: Store) -> float:
    """Sales tax on the World Market, in percent (patch notes, until the game sends its own policies)."""
    try:
        return float(store.get_meta("market.world_fee_pct", str(WORLD_FEE_PCT)))
    except ValueError:
        return WORLD_FEE_PCT


def request_server_id(path: str, req: dict) -> int:
    """game_server_id from a JSON body or, for GET requests, the query string; 0 if absent."""
    value = req.get("game_server_id")
    if value in (None, ""):
        value = urllib.parse.parse_qs(path.partition("?")[2]).get("game_server_id", [""])[0]
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def is_world(path: str, req: dict) -> bool:
    """Whether a trade request is for the World Market rather than the own server's market."""
    sid = request_server_id(path, req)
    if sid in WORLD_SERVER_IDS or 0 < sid <= WORLD_MAX_ID:
        return True
    if "world" in path.lower():
        return True
    for k, v in req.items():
        if "world" in str(k).lower() and v not in (None, False, 0, "", "0", "false", "N"):
            return True
        if isinstance(v, str) and v.lower() in ("world", "world_market", "worldmarket", "global"):
            return True
    return False


def server_time(loaded: str | None) -> float | None:
    try:
        return datetime.fromisoformat(loaded).timestamp() if loaded else None
    except ValueError:
        return None


def fmt_price(v: float) -> str:
    return f"{v:,.0f}".replace(",", ".")


def handle_exchange(store: Store, request: HttpMessage, response: HttpMessage,
                    now: float | None = None, observed: dict[str, float] | None = None) -> list[str]:
    """Store one request/response pair; returns human-readable log lines (empty if ignored).

    If given, ``observed`` is filled with the lowest unit price seen per item key."""
    if observed is None:
        observed = {}
    path, target = request.path, request.target         # target keeps the query (game_server_id on GETs)
    if not path.startswith(TRADE_PREFIX):
        return []
    if path.endswith("/policies"):
        return _policies(store, response, is_world(target, {}))
    try:
        req = json.loads(request.body or b"{}")
        resp = json.loads(response.body or b"{}")
    except ValueError:
        return []
    if not isinstance(req, dict) or not isinstance(resp, dict):
        return []
    world = is_world(target, req)
    ts = server_time(resp.get("loaded")) or now or time.time()
    # World Market responses are stored under "<path>?game_server_id=<id>", so lookups of the server market's
    # own /me/sales etc. (stored without a query) never pick them up.
    stored = f"{path}?game_server_id={request_server_id(target, req)}" if world else path
    if not store.add_response(ts, stored, request.body.decode("utf-8", "replace"),
                              response.status, response.body.decode("utf-8", "replace")):
        return []                                           # already stored (replay)
    if response.status != 200:
        return []
    server_id = request_server_id(target, req)
    if world:
        if not server_id or (server_id > WORLD_MAX_ID and server_id == store.home_server()):
            server_id = WORLD_FALLBACK_ID
        # The game also checks /me/earnings on World Market servers the player doesn't trade on (73 and 93 seen),
        # so only prices move the World Market away from a server that has some.
        current = store.world_server()
        prices = path.endswith("/sales/valid/summary/min_unit_price") and bool(resp.get("list"))
        if current != server_id and (prices or current is None or not store.has_prices(current)):
            store.set_world_server(server_id)
    stamp = datetime.fromtimestamp(ts).strftime("%H:%M:%S")

    # The World Market's search also asks /sales/summary/higher/min_unit_price with item-level filters; that is
    # the cheapest among filtered listings, not the item's price, so it is only kept raw (it has not been seen
    # succeed yet).
    if path.endswith("/sales/valid/summary/min_unit_price"):
        rows = []
        for i in resp.get("list") or []:
            try:
                rows.append((str(i["game_item_key"]), float(i["min_unit_price"]), int(i.get("sale_count") or 0)))
            except (KeyError, TypeError, ValueError):
                continue
        if not rows:
            return []
        store.add_snapshots(ts, server_id, rows)
        observed.update({key: price for key, price, _ in rows})
        if len(rows) == 1:
            key, price, count = rows[0]
            return [f"{stamp} {_label(store, key)}: en düşük birim fiyat {fmt_price(price)} ({count} ilan)"]
        return [f"{stamp} {len(rows)} item'ın en düşük fiyatı kaydedildi"]

    if path.endswith("/sales/valid/pages"):
        sales = resp.get("sales", [])
        store.add_listings(ts, server_id, sales)
        by_item = defaultdict(list)
        for s in sales:
            by_item[s["game_item_key"]].append(s)
        lines = []
        for key, items in by_item.items():
            single = [int(s["sale_price"]) for s in items if s["game_item_quantity"] == "1"]
            cheapest = min(float(s["unit_price"]) for s in items)
            observed[key] = cheapest
            extra = f", 1 adet en ucuz {fmt_price(min(single))}" if single else ""
            lines.append(f"{stamp} {_label(store, key)}: {len(items)} ilan, birim en ucuz {fmt_price(cheapest)}{extra}")
        return lines
    return []


def _policies(store: Store, response: HttpMessage, world: bool = False) -> list[str]:
    try:
        fees = json.loads(response.body or b"{}").get("fee") or []
        total = sum(float(f["fee_rate"]) for f in fees)
    except (ValueError, KeyError, TypeError, AttributeError):
        return []
    key = "market.world_fee_pct" if world else "market.fee_pct"
    if 0 < total < 100 and str(total) != store.get_meta(key):
        store.set_meta(key, str(total))
        return [f"{'Dünya marketi' if world else 'Market'} kesintisi güncellendi: %{total:g}"]
    return []


def _label(store: Store, key: str) -> str:
    name = store.name(key)
    return f"{name} ({key})" if name else key
