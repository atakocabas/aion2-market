"""World Market (cross-server market, 25 Nov 2026) against the own server's market.

Request shapes are the ones captured on 30 Nov 2026: api.g.nc.com over TLS 1.2, game_server_id 73."""
import json

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from aion2market import crafting, dashboard
from aion2market.http1 import HttpMessage
from aion2market.market import WORLD_FALLBACK_ID, handle_exchange, is_market_host, is_world, sell_fee_pct, world_fee_pct
from aion2market.store import Store
from aion2market.tls13 import TlsConnection, tls12_directions

NOW = 1_800_000_000.0
HOME, WORLD = 12306, 73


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
    s.set_meta("market.world_fee_pct", "20")       # round numbers below; the real policies say 20 + 2
    return s


def test_world_requests_are_recognised():
    # as captured: the id in a GET's query or a POST body
    assert is_world("/trade/v1.0/me/sales?game_server_id=73", {})
    assert is_world("/trade/v1.0/sales/summary/higher/min_unit_price", {"game_server_id": "73"})
    assert not is_world("/trade/v1.0/me/sales?game_server_id=12306", {})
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
    req, resp = _summary("73", [("1", 80, 9)])
    handle_exchange(s, req, resp, now=NOW)
    assert s.world_server() == WORLD and s.home_server() is None
    assert [x["world"] for x in s.servers()] == [True]


def _earnings(s, server, now):
    req = HttpMessage(f"GET /trade/v1.0/me/earnings?game_server_id={server} HTTP/1.1", {}, b"")
    handle_exchange(s, req, HttpMessage("HTTP/1.1 200 OK", {}, b'{"total_count":"0","deliveries":[]}'), now=now)


def test_world_server_stays_where_the_prices_are():
    # the game asks for earnings on 73 and 93 every few minutes; only 73 ever had prices
    s = Store(":memory:")
    handle_exchange(s, *_summary(WORLD, [("1", 80, 9)]), now=NOW)
    _earnings(s, 73, NOW + 1)
    _earnings(s, 93, NOW + 2)
    assert s.world_server() == WORLD
    s.set_world_server(93)                  # left there by 0.3.11 and older: the next earnings check repairs it
    _earnings(s, 73, NOW + 3)
    _earnings(s, 93, NOW + 4)
    assert s.world_server() == WORLD
    handle_exchange(s, *_summary(93, [("1", 70, 2)]), now=NOW + 5)      # prices do move it
    assert s.world_server() == 93


def test_world_policies_set_the_world_fee_only():
    s = Store(":memory:")
    assert world_fee_pct(s) == 22.0
    req = HttpMessage("GET /trade/v1.0/policies?game_server_id=73 HTTP/1.1", {}, b"")
    resp = HttpMessage("HTTP/1.1 200 OK", {}, json.dumps(
        {"fee": [{"fee_type": "1", "fee_rate": "20"}, {"fee_type": "3", "fee_rate": "3"}]}).encode())
    assert handle_exchange(s, req, resp) == ["Dünya marketi kesintisi güncellendi: %23"]
    assert world_fee_pct(s) == 23.0 and sell_fee_pct(s) == 12.0


def test_world_me_responses_never_replace_the_server_markets():
    s = Store(":memory:")
    # the World Market's (empty) answer comes later and must not win
    for query, n, minute in (("", 2, 20), ("?game_server_id=73", 0, 29)):
        req = HttpMessage(f"GET /trade/v1.0/me/sales{query} HTTP/1.1", {}, b"")
        resp = HttpMessage("HTTP/1.1 200 OK", {}, json.dumps(
            {"sales": [{}] * n, "loaded": f"2026-11-30T16:{minute}:00+09:00"}).encode())
        handle_exchange(s, req, resp)
    assert dashboard._latest_body(s, dashboard.MY_SALES)[1]["sales"] == [{}, {}]


def test_both_trade_hosts_are_followed():
    assert is_market_host("qos-api.g.nc.com") and is_market_host("api.g.nc.com")
    assert not is_market_host("sdk.gpa.ncsoft.com") and not is_market_host("nccr-api.global.nc.com")
    assert is_market_host("qos-api.g.nc.com", "qos-api") and not is_market_host("api.g.nc.com", "qos-api")


def _record(typ: int, body: bytes) -> bytes:
    return bytes([typ, 3, 3]) + len(body).to_bytes(2, "big") + body


def test_tls12_aes_gcm_is_decrypted():
    cr, sr, master = b"\x11" * 32, b"\x22" * 32, b"\x33" * 48

    class Keys:
        def get(self, client_random):
            return {"CLIENT_RANDOM": master} if client_random == cr else {}

    ref = tls12_directions(master, cr, sr, 0xC02F)
    hello = b"\x01\x00\x00\x26\x03\x03" + cr
    server_hello = b"\x02\x00\x00\x28\x03\x03" + sr + b"\x00" + b"\xc0\x2f\x00"

    def seal(direction, typ, seq, plain, explicit):
        aad = seq.to_bytes(8, "big") + bytes([typ, 3, 3]) + len(plain).to_bytes(2, "big")
        return _record(typ, explicit + AESGCM(ref[direction].key).encrypt(ref[direction].salt + explicit, plain, aad))

    req = b"GET /trade/v1.0/me/sales?game_server_id=73 HTTP/1.1\r\nHost: api.g.nc.com\r\n\r\n"
    c2s = (_record(22, hello) + _record(20, b"\x01") + seal("c2s", 22, 0, b"\x14fin", b"\x00" * 8)
           + seal("c2s", 23, 1, req, b"\x00" * 7 + b"\x01"))
    s2c = _record(22, server_hello) + _record(20, b"\x01") + seal("s2c", 22, 0, b"\x14fin", b"\x09" * 8) \
        + seal("s2c", 23, 1, b"HTTP/1.1 200 OK\r\n", b"\x0a" * 8)
    conn = TlsConnection(Keys())     # type: ignore[arg-type]
    out = conn.feed("c2s", c2s) + conn.feed("s2c", s2c)    # client stream first, before the suite is known
    assert out == [("c2s", req), ("s2c", b"HTTP/1.1 200 OK\r\n")] and conn.failed == 0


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
