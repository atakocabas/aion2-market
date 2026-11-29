"""World Market (cross-server market, 25 Nov 2026) against the own server's market."""
import json

from aion2market import crafting, dashboard
from aion2market.http1 import HttpMessage
from aion2market.market import WORLD_FALLBACK_ID, handle_exchange, is_world, world_fee_pct
from aion2market.store import Store

NOW = 1_800_000_000.0
HOME, WORLD = 12306, 19001


def _summary(server, rows, path="/trade/v1.0/sales/valid/summary/min_unit_price", **extra):
    body = {"game_server_id": server, **extra}
    req = HttpMessage(f"POST {path} HTTP/1.1", {}, json.dumps(body).encode())
    resp = HttpMessage("HTTP/1.1 200 OK", {}, json.dumps({"loaded": None, "list": [
        {"game_item_key": k, "min_unit_price": p, "sale_count": n} for k, p, n in rows]}).encode())
    return req, resp


def _store():
    s = Store(":memory:")
    s.add_snapshots(NOW - 60, HOME, [("1", 100.0, 5), ("2", 100.0, 5), ("3", 100.0, 5), ("4", 100.0, 5)])
    s.add_snapshots(NOW - 60, WORLD, [("1", 80.0, 9), ("2", 120.0, 9), ("3", 112.0, 9), ("5", 50.0, 2)])
    s.set_world_server(WORLD)
    return s


def test_world_requests_are_recognised():
    assert is_world("/trade/v1.0/world/sales/valid/pages", {})
    assert is_world("/trade/v1.0/sales/valid/pages", {"market_type": "WORLD"})
    assert is_world("/trade/v1.0/sales/valid/pages", {"is_world_market": True})
    assert not is_world("/trade/v1.0/sales/valid/pages", {"is_world_market": False, "game_server_id": "12306"})
    assert not is_world("/trade/v1.0/sales/valid/summary/min_unit_price", {"game_server_id": 12306})


def test_world_prices_are_kept_apart_and_never_become_home():
    s = Store(":memory:")
    req, resp = _summary(HOME, [("1", 100, 5)])
    handle_exchange(s, req, resp, now=NOW - 100)
    # a World Market request reusing the home id still lands under its own id
    req, resp = _summary(HOME, [("1", 80, 9)], path="/trade/v1.0/world/sales/valid/summary/min_unit_price")
    handle_exchange(s, req, resp, now=NOW)
    assert s.world_server() == WORLD_FALLBACK_ID
    assert s.home_server() == HOME
    assert s.latest_snapshot("1", WORLD_FALLBACK_ID)[1] == 80


def test_world_server_id_is_learned_from_the_request():
    s = Store(":memory:")
    req, resp = _summary(WORLD, [("1", 80, 9)], market_type="world")
    handle_exchange(s, req, resp, now=NOW)
    assert s.world_server() == WORLD and s.home_server() is None
    assert [x["world"] for x in s.servers()] == [True]


def test_world_policies_set_the_world_fee():
    s = Store(":memory:")
    assert world_fee_pct(s) == 20.0
    req = HttpMessage("GET /trade/v1.0/world/policies HTTP/1.1", {}, b"")
    resp = HttpMessage("HTTP/1.1 200 OK", {}, json.dumps({"fee": [{"fee_rate": "18"}, {"fee_rate": "2"}]}).encode())
    handle_exchange(s, req, resp)
    req = HttpMessage("GET /trade/v1.0/world/policies HTTP/1.1", {}, b"")
    resp = HttpMessage("HTTP/1.1 200 OK", {}, json.dumps({"fee": [{"fee_rate": "21"}]}).encode())
    assert handle_exchange(s, req, resp) == ["Dünya marketi kesintisi güncellendi: %21"]
    assert world_fee_pct(s) == 21.0 and s.get_meta("market.fee_pct") is None


def test_compare_buy_and_sell():
    rows = {r["item_key"]: r for r in dashboard.item_rows(_store(), NOW)["items"]}
    one, two, three = rows["1"]["world"], rows["2"]["world"], rows["3"]["world"]
    assert one["buy"] == "world" and one["buy_saving"] == 20 and one["buy_pct"] == 20.0
    assert two["buy"] == "server"
    # selling: 100 × 0.88 = 88 here; 120 × 0.80 = 96 on the World Market, 112 × 0.80 = 89.6
    assert two["sell"] == "world" and two["sell_gain"] == 8
    assert three["sell"] == "world" and three["sell_gain"] == 2
    assert one["sell"] == "server" and one["sell_net"] == 64 and one["sell_net_server"] == 88
    assert rows["4"]["world"] is None                # the World Market never listed it


def test_world_rows_are_not_compared_with_themselves():
    s = _store()
    out = dashboard.item_rows(s, NOW, server_id=WORLD)
    assert out["world_server"] is None and all("world" not in r for r in out["items"])
    assert dashboard.default_server(s) == HOME


def test_cross_market_after_tax():
    rows = dashboard.item_rows(_store(), NOW)["items"]
    cross = {c["item_key"]: c for c in dashboard.cross_market(rows, 12.0, 20.0)}
    # 1: buy at 80 on the World Market, sell here at 100 × 0.88 = 88 → +8
    assert cross["1"]["direction"] == "to_server" and cross["1"]["profit"] == 8 and cross["1"]["profit_pct"] == 10.0
    # 2: buy here at 100, sell there at 120 × 0.80 = 96 → loss; 3 likewise → neither listed
    assert set(cross) == {"1"}


def test_crafting_buys_materials_on_the_cheaper_market():
    prices = {"m": {"price": 100.0, "count": 3, "world_price": 70.0}}
    assert crafting.material_cost("m", prices) == {"price": 70.0, "via": "world", "via_key": "m"}
    prices["m"]["world_price"] = 130.0
    assert crafting.material_cost("m", prices)["via"] == "market"


def test_inventory_says_where_to_sell():
    s = _store()
    s.set_inventory(NOW, {"2": 3, "1": 1})
    inv = {i["item_key"]: i for i in dashboard.inventory_view(s)["items"]}
    assert inv["2"]["sell_where"] == "world" and inv["1"]["sell_where"] == "server"
    assert dashboard.inventory_view(s)["world_gain"] == 3 * 8
