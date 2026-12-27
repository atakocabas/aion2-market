import http.client
import json
import re
import socket
import threading
import time
from html.parser import HTMLParser
from http.server import ThreadingHTTPServer
from importlib import resources
from pathlib import Path

import pytest

from aion2market import dashboard, iteminfo, updates
from aion2market.store import Store

DAY = 86400
NOW = 1_800_000_000.0


def _store():
    s = Store(":memory:")
    s.set_name("1", "Pure Odyle")
    # item 1: 40 days of history; item 2 only appears today
    s.add_snapshots(NOW - 40 * DAY, 12306, [("1", 100.0, 5)])
    s.add_snapshots(NOW - 8 * DAY, 12306, [("1", 90.0, 5)])
    s.add_snapshots(NOW - 2 * DAY, 12306, [("1", 80.0, 6)])
    s.add_snapshots(NOW - 3600, 12306, [("1", 75.0, 7), ("2", 50.0, 1)])
    s.add_snapshots(NOW - 60, 12306, [("1", 60.0, 8), ("2", 55.0, 2)])
    s.add_snapshots(NOW - 55, 12306, [("1", 60.0, 8)])   # same market opening, seconds later
    return s


def test_changes_per_period():
    rows = {r["item_key"]: r for r in dashboard.item_rows(_store(), NOW)["items"]}
    one = rows["1"]
    assert one["price"] == 60 and one["name"] == "Pure Odyle" and one["listed"]
    assert one["prev"]["price"] == 75 and one["prev"]["change"] == -20.0      # skips the 5 s apart duplicate
    assert one["week"]["price"] == 90 and one["week"]["change"] == -33.33 and not one["week"]["partial"]
    assert one["month"]["price"] == 100 and one["month"]["change"] == -40.0


def test_short_history_is_partial_and_new_items_have_no_base():
    rows = {r["item_key"]: r for r in dashboard.item_rows(_store(), NOW)["items"]}
    two = rows["2"]
    assert two["prev"]["change"] == 10.0
    assert two["week"]["partial"] and two["week"]["price"] == 50      # oldest point stands in for 7 days ago
    s = Store(":memory:")
    s.add_snapshots(NOW, 1, [("3", 10.0, 1)])
    (only,) = dashboard.item_rows(s, NOW)["items"]
    assert only["prev"]["change"] is None and only["week"]["change"] is None


def test_item_missing_from_latest_listing_is_not_listed():
    s = _store()
    s.add_snapshots(NOW - 10, 12306, [("1", 60.0, 8)])
    s.add_snapshots(NOW - 30 * 60 + 0.5, 12306, [("4", 5.0, 1)])
    rows = {r["item_key"]: r for r in dashboard.item_rows(s, NOW)["items"]}
    assert rows["1"]["listed"] and not rows["4"]["listed"]
    assert rows["4"]["count"] == 0 and rows["4"]["last_count"] == 1 and rows["1"]["count"] == 8


def test_small_update_after_a_scan_does_not_unlist_the_scan():
    s = Store(":memory:")
    s.add_snapshots(NOW - 3600, 12306, [(str(k), 10.0, 3) for k in range(10)])     # full market scan
    s.add_snapshots(NOW - 1800, 12306, [("0", 9.0, 4), ("10", 5.0, 2)])            # an item search, shared data
    rows = {r["item_key"]: r for r in dashboard.item_rows(s, NOW)["items"]}
    assert all(r["listed"] for r in rows.values())
    assert rows["5"]["count"] == 3 and rows["0"]["count"] == 4
    s.add_snapshots(NOW - 60, 12306, [(str(k), 10.0, 3) for k in range(1, 10)])    # a newer scan without 0 and 10
    rows = {r["item_key"]: r for r in dashboard.item_rows(s, NOW)["items"]}
    assert not rows["0"]["listed"] and not rows["10"]["listed"] and rows["5"]["listed"]


def _series(store, key, points):
    for ts, price in points:
        store.add_snapshots(ts, 12306, [(key, price, 3)])


def test_bogus_listings_are_not_used_as_change_bases():
    s = Store(":memory:")
    # Normal ~100; a lone 10M placeholder sat on the market exactly 7 days ago.
    _series(s, "1", [(NOW - 20 * DAY, 100.0), (NOW - 7 * DAY - 10, 10_000_000.0), (NOW - 6 * DAY, 105.0),
                     (NOW - 2 * DAY, 98.0), (NOW - 3600, 10_000_000.0), (NOW - 60, 90.0)])
    r = {x["item_key"]: x for x in dashboard.item_rows(s, NOW)["items"]}["1"]
    assert r["suspect"] is None and r["median30"] == 102.5          # median of 90, 98, 100, 105, 10M, 10M
    assert r["typical"] == 97.67                                    # 7-day mean of 105, 98, 90; 10M left out
    assert r["week"]["price"] == 100 and r["week"]["change"] == -10.0      # not -99.99 % from the 10M point
    assert r["prev"]["price"] == 98.0                                       # skips the 10M an hour ago
    assert all(p[1] < 1000 for p in r["spark"])


def test_current_outlier_is_flagged():
    s = Store(":memory:")
    _series(s, "hi", [(NOW - d * DAY, 100.0) for d in (6, 5, 4, 3)] + [(NOW - 60, 9_999_999.0)])
    _series(s, "lo", [(NOW - d * DAY, 100.0) for d in (6, 5, 4, 3)] + [(NOW - 60, 1.0)])
    _series(s, "few", [(NOW - 2 * DAY, 100.0), (NOW - 60, 9_999_999.0)])      # too little data: untouched
    rows = {x["item_key"]: x for x in dashboard.item_rows(s, NOW)["items"]}
    assert rows["hi"]["suspect"] == "high" and rows["hi"]["week"]["change"] is None
    assert rows["lo"]["suspect"] == "low" and rows["lo"]["week"]["change"] == -99.0
    assert rows["few"]["suspect"] is None and rows["few"]["prev"]["change"] > 1000


def test_deals_pick_recent_drops_below_normal_and_explain_why():
    s = Store(":memory:")
    days = (20, 15, 10, 8, 6, 4, 2)
    _series(s, "dip", [(NOW - d * DAY, 100.0) for d in days] + [(NOW - 60, 60.0)])         # sudden 40 % dip
    _series(s, "slide", [(NOW - d * DAY, p) for d, p in zip(days, (100, 100, 100, 100, 70, 65, 62), strict=True)]
            + [(NOW - 60, 50.0)])                                                            # week-long slide
    _series(s, "flat", [(NOW - d * DAY, 100.0) for d in days] + [(NOW - 60, 99.0)])         # no real discount
    _series(s, "new", [(NOW - 2 * DAY, 100.0), (NOW - DAY, 100.0), (NOW - 3600, 100.0),
                       (NOW - 1800, 100.0), (NOW - 60, 50.0)])                              # < 3 days of history
    for key in ("dip", "slide", "flat", "new"):
        s.db.execute("UPDATE price_snapshots SET sale_count = 12 WHERE item_key = ?", (key,))
    rows = dashboard.item_rows(s, NOW)["items"]
    picked = {r["item_key"]: r["deal"] for r in dashboard.deals(rows)}
    assert set(picked) == {"dip"}               # the slide rarely gets back to a price that pays the fee
    # 7-day average of 100, 100, 100 and the current 60 is 90
    assert picked["dip"]["discount"] == 33.3 and picked["dip"]["saving"] == 30
    assert "7 gün ortalamasının %33 altında" in picked["dip"]["reasons"] and "12 ilan" in picked["dip"]["reasons"]
    assert not picked["dip"]["sliding"]
    # the one-line note skips what the table's columns already show (discount, listings)
    assert [n["text"] for n in picked["dip"]["note"]] == ["son listelemede %40 düştü", "30 günün dibinde"]
    # a slide that still pays is listed with the warning
    for r in rows:
        if r["item_key"] == "slide":
            r["plan"] = {**r["plan"], "expected_pct": dashboard.DEAL_MIN_EXPECTED}
    picked = {r["item_key"]: r["deal"] for r in dashboard.deals(rows)}
    assert picked["slide"]["sliding"] and "düşüşte" in picked["slide"]["warning"]
    assert {"text": "haftadır düşüyor", "warn": True} in picked["slide"]["note"]
    assert [r["item_key"] for r in dashboard.deals(rows)][0] == "dip"
    # too few listings to trust the price
    for r in rows:
        r["count"] = dashboard.DEAL_MIN_LISTINGS - 1
    assert dashboard.deals(rows) == []


def test_deal_profit_counts_the_fee_and_the_chance_of_selling():
    s = Store(":memory:")
    days = (20, 15, 10, 8, 6, 4, 2)
    _series(s, "dip", [(NOW - d * DAY, 100.0) for d in days] + [(NOW - 60, 60.0)])
    s.db.execute("UPDATE price_snapshots SET sale_count = 12")
    (d,) = [r["deal"] for r in dashboard.deals(dashboard.item_rows(s, NOW)["items"], fee_pct=12)]
    assert d["plan"]["sell_at"] == 100 and d["plan"]["profit"] == 28      # 100 * 0.88 - 60 if it sells
    assert d["net_profit"] == d["plan"]["expected"] == 8                  # 45 % of the time; else 60 * 0.86
    assert any("+28" in reason and f"%{d['plan']['chance'] * 100:.0f}" in reason for reason in d["reasons"])


def _mat_rows(*items):
    """Bare current-listing rows (no history) for conversion tests: (key, name, price[, count])."""
    out = []
    for k, n, p, *c in items:
        out.append({"item_key": k, "name": n, "price": p, "count": c[0] if c else 5, "icon": None, "grade_name": None,
                    "typical": None, "suspect": None, "median30": None, "low30": None, "high30": None,
                    "history_days": 0, "prev": {"change": None}, "week": {"change": None}})
    return out


def test_conversion_rules():
    from aion2market import conversions as c
    # Fine Ruby: Fine Odyle 1:1, Pure Ruby / Pure Odyle 1:3, Radiant 1:9; never ore or other gems
    assert dict(c.sources("610660030")) == {"610610014": 1, "610660033": 3, "610610015": 3,
                                            "610660036": 9, "610610016": 9}
    # Fine Odyle breaks down into base Odyle and morphs into every Fine material, but nothing makes it but Odyle
    assert dict(c.sources("610610014")) == {"610610015": 3, "610610016": 9}
    outs = dict(c.outputs("610610015"))                                    # Pure Odyle
    assert outs["610650016"] == 1 and outs["610660028"] == 3 and outs["610620013"] == 9 and "610610015" not in outs
    assert dict(c.outputs("610620016")) == {"610620015": 3, "610620014": 9, "610620013": 27}   # Radiant ore


def test_conversion_table_picks_the_cheapest_source():
    rows = _mat_rows(("610610014", "Fine Odyle", 2000.0), ("610660030", "Fine Ruby Gemstone", 4000.0),
                     ("610620014", "Fine Orichalcum Ore", 1500.0))
    table = {m["material"]["item_key"]: m for m in dashboard.conversion_table(rows, 12)}
    ruby, ore = table["610660030"], table["610620014"]
    assert (ruby["craft_saving"], ruby["sell_profit"], ruby["sell_profit_pct"]) == (2000, 1520, 76.0)
    assert ore["craft_saving"] == -500 and ore["sell_profit"] < 0
    assert list(table) == ["610660030", "610620014"]                      # best first
    # a Radiant Odyle at 9000 gives 9 Fine Rubies at 1000 each: cheaper than the Fine Odyle
    rows += _mat_rows(("610610016", "Radiant Odyle", 9000.0))
    ruby = {m["material"]["item_key"]: m for m in dashboard.conversion_table(rows, 12)}["610660030"]
    assert ruby["source"]["item_key"] == "610610016" and ruby["source"]["yield"] == 9 and ruby["unit_cost"] == 1000


def test_deals_list_materials_that_pay_to_convert_without_history():
    rows = _mat_rows(("610620015", "Pure Orichalcum Ore", 1000.0, 4),     # breaks into 3 Fine ore
                     ("610620014", "Fine Orichalcum Ore", 500.0),
                     ("610620016", "Radiant Orichalcum Ore", 4000.0))     # 3 Pure = 3000 < 4000: no deal
    (d,) = dashboard.deals(rows, fee_pct=12)
    assert d["item_key"] == "610620015" and d["deal"]["kinds"] == ["convert"]
    assert d["deal"]["net_profit"] == 320 and d["deal"]["profit_via"] == "convert"     # 3 * 500 * 0.88 - 1000
    assert d["deal"]["convert"]["yield"] == 3 and d["deal"]["convert"]["item_key"] == "610620014"
    assert d["deal"]["discount"] == 33.3 and d["deal"]["saving"] == 500             # vs 3 * 500 listed
    assert any("3 × Fine Orichalcum Ore" in reason for reason in d["deal"]["reasons"])
    # below DEAL_MIN_CONVERT after the fee: not a deal
    rows[1]["price"] = 400.0                                              # 3 * 400 * 0.88 = 1056, +5.6 %
    assert dashboard.deals(rows, fee_pct=12) == []


def test_rebuy_when_a_spike_covers_the_tax():
    rows = _mat_rows(("610660030", "Fine Ruby Gemstone", 1500.0, 12))
    rows[0].update(typical=1000.0, median30=1000.0)
    a = dashboard.rebuy_advice(rows[0], {r["item_key"]: r for r in rows}, 12, owned=10)
    assert a["signal"] == "rebuy" and a["buy_back"] == 1000 and a["via_key"] == "610660030" and a["yield"] == 1
    assert a["sell_price"] == 1499 and a["profit_unit"] == 319 and a["profit_total"] == 3191 and not a["thin"]
    # listed 1 under the cheapest: 1499 * 0.88 - 1000


def test_rebuy_buys_back_through_the_cheapest_conversion():
    rows = _mat_rows(("610660030", "Fine Ruby Gemstone", 1500.0, 8), ("610610016", "Radiant Odyle", 9000.0, 3),
                     ("610610015", "Pure Odyle", 9000.0, 3))
    rows[0].update(typical=1000.0, median30=1000.0)
    rows[1].update(typical=4500.0)                # 4500 / 9 = 500 per Fine Ruby
    # rows[2] has no typical: never a route
    a = dashboard.rebuy_advice(rows[0], {r["item_key"]: r for r in rows}, 12, owned=10)
    assert (a["via_key"], a["yield"], a["buy_back"], a["profit_unit"]) == ("610610016", 9, 500, 819)
    assert "Radiant Odyle ÷9" in a["why"]


def test_keep_when_tax_eats_the_gain_or_the_price_is_the_new_normal():
    rows = _mat_rows(("610660030", "Fine Ruby Gemstone", 1150.0, 8))
    rows[0].update(typical=1000.0, median30=1000.0)        # 1012 - 1000 = 12 < 50
    by = {r["item_key"]: r for r in rows}
    assert dashboard.rebuy_advice(rows[0], by, 12, owned=5)["signal"] == "keep"
    rows[0].update(price=1500.0, median30=1600.0)            # not above the 30-day median
    assert dashboard.rebuy_advice(rows[0], by, 12, owned=5)["signal"] == "keep"
    rows[0].update(median30=None)                            # can't tell spike from normal
    assert dashboard.rebuy_advice(rows[0], by, 12, owned=5)["signal"] == "keep"


def test_keep_says_why_when_the_gain_is_there_but_the_price_is_no_spike():
    rows = _mat_rows(("610660030", "Fine Ruby Gemstone", 1500.0, 12))
    rows[0].update(typical=1000.0, median30=None)            # profit +320, but no 30-day median to call it a spike
    a = dashboard.rebuy_advice(rows[0], {r["item_key"]: r for r in rows}, 12, owned=5, lang="en")
    assert a["signal"] == "keep" and "tax" not in a["why"] and "spike" in a["why"]


def test_a_cheap_conversion_route_alone_is_no_reason_to_sell_at_a_normal_price():
    rows = _mat_rows(("610660030", "Fine Ruby Gemstone", 1001.0, 12), ("610610016", "Radiant Odyle", 4500.0, 3))
    rows[0].update(typical=1000.0, median30=1000.0)
    rows[1].update(typical=4500.0)                           # 500 per Fine Ruby: always "cheaper" to rebuy
    by = {r["item_key"]: r for r in rows}
    assert dashboard.rebuy_advice(rows[0], by, 12, owned=5)["signal"] == "keep"
    rows[0]["price"] = 1100.0                                # 10 % over its normal: a spike
    assert dashboard.rebuy_advice(rows[0], by, 12, owned=5)["signal"] == "rebuy"


def test_rebuy_advice_skips_non_materials_bogus_listings_and_warns_on_thin_markets():
    rows = _mat_rows(("610660030", "Fine Ruby Gemstone", 1500.0, 8), ("999", "Sword", 10.0))
    rows[0].update(typical=1000.0, median30=1000.0)
    by = {r["item_key"]: r for r in rows}
    assert dashboard.rebuy_advice(rows[1], by, 12, owned=1) is None
    assert dashboard.rebuy_advice(rows[0], by, 12, owned=20)["thin"]          # 20 held > 8 listings
    rows[0]["suspect"] = "high"
    assert dashboard.rebuy_advice(rows[0], by, 12, owned=5) is None


def test_rebuy_texts_name_the_market_route_skip_the_badge_and_format_counts():
    rows = _mat_rows(("610660030", "Fine Ruby Gemstone", 1500.0, 1200))
    rows[0].update(typical=1000.0, median30=1000.0)
    by = {r["item_key"]: r for r in rows}
    a = dashboard.rebuy_advice(rows[0], by, 12, owned=1500)
    assert "Fine Ruby Gemstone ile" not in a["why"] and "marketten" in a["why"]       # buying the item itself
    assert "1.500 adet" in a["why"] and "1.200 ilan" in a["why"]                       # thin text, TR thousands
    rows[0]["price"] = 1050.0
    keep = dashboard.rebuy_advice(rows[0], by, 12, owned=5)
    assert not keep["why"].startswith("Üretime sakla")                                 # the badge already says it


def test_inventory_view_gives_materials_the_rebuy_signal():
    s = Store(":memory:")
    _series(s, "610660030", [(NOW - d * DAY, 1000.0) for d in range(10, 0, -1)] + [(NOW - 60, 1500.0)])
    s.set_inventory(NOW - 30, {"610660030": 10})
    view = dashboard.inventory_view(s, now=NOW)
    (item,) = view["items"]
    assert item["signal"] == "rebuy" and item["rebuy"]["profit_total"] > 0
    assert view["rebuy_value"] == item["rebuy"]["profit_total"]
    # "worth selling" now counts sell-and-buy-back items too
    assert view["sell_count"] == 1 and view["sell_value"] == item["value_net"]


def test_weekday_pattern_finds_the_cheap_day():
    import time as _t
    base = NOW - 28 * DAY
    series = {}
    for item in range(3):
        pts = []
        for h in range(0, 28 * 24, 3):
            ts = base + h * 3600
            pts.append((ts, 90.0 if _t.localtime(ts).tm_wday == 2 else 100.0, 1))   # Wednesdays 10 % cheaper
        series[str(item)] = pts
    summary = dashboard.pattern_summary(dashboard.weekday_pattern(series, NOW))
    assert summary["cheapest"] == "Çarşamba" and 9 < summary["spread"] < 12


def test_policies_set_the_market_fee():
    from aion2market.http1 import HttpMessage
    from aion2market.market import handle_exchange, sell_fee_pct
    s = Store(":memory:")
    assert sell_fee_pct(s) == 12.0
    req = HttpMessage("GET /trade/v1.0/policies?game_server_id=12306 HTTP/1.1", {}, b"")
    resp = HttpMessage("HTTP/1.1 200 OK", {}, json.dumps(
        {"fee": [{"fee_type": "1", "fee_rate": "10"}, {"fee_type": "3", "fee_rate": "5"}]}).encode())
    assert handle_exchange(s, req, resp) == ["Market kesintisi güncellendi: %15"]
    assert sell_fee_pct(s) == 15.0 and handle_exchange(s, req, resp) == []


def _sale(key, qty, unit, sale_id="S"):
    return {"sale_id": sale_id, "game_server_id": "12306", "game_item_key": key, "game_item_quantity": str(qty),
            "unit_price": f"{unit}.0000", "sale_price": str(unit * qty), "sale_status": "1",
            "effective_to": "2026-11-07T15:29:29.281+09:00"}


def _delivery(did, key, qty, price, earnings, registered="2026-11-04T10:00:00.000+09:00"):
    return {"delivery_id": did, "game_server_id": "12306", "game_item_key": key, "game_item_quantity": str(qty),
            "sale_price": str(price), "earnings": f"{earnings}.0000", "registered": registered}


def _my_store():
    import time as _t
    now = _t.time()
    s = Store(":memory:")
    s.set_name("1", "Pure Odyle")
    s.add_snapshots(now - 60, 12306, [("1", 60.0, 8), ("2", 100.0, 3)])
    s.add_response(now - 30, dashboard.MY_SALES, "", 200, json.dumps({"sales": [
        _sale("1", 2, 70, "A"),          # over the 60 lowest: undercut
        _sale("2", 1, 100, "B"),         # at the lowest
        _sale("9", 1, 5, "C"),           # no market price
        {"sale_id": "D", "game_item_key": "1"},                      # malformed: skipped
        _sale("1", 1, 80, "E")], "total_estimated_earnings": "300"}))
    s.add_response(now - 20, dashboard.MY_SETTLED, "", 200, json.dumps({"deliveries": [
        _delivery("X", "1", 2, 100, 88, "2026-11-03T10:00:00.000+09:00"),
        _delivery("Y", "2", 1, 80, 70),
        {"delivery_id": "Z", "earnings": "oops"}]}))
    s.add_response(now - 10, dashboard.MY_PENDING, "", 200, json.dumps({"deliveries": [_delivery("Y", "2", 1, 80, 70)]}))
    return s


def test_my_sales_set_listings_against_the_lowest_price():
    view = dashboard.my_sales_view(_my_store(), 12306)
    by_id = {x["sale_id"]: x for x in view["listings"]}
    assert [x["sale_id"] for x in view["listings"]] == ["E", "A", "B", "C"]
    a, b, c = by_id["A"], by_id["B"], by_id["C"]
    assert a["status"] == "undercut" and a["gap_pct"] == 16.7 and a["suggest_price"] == 59
    assert a["name"] == "Pure Odyle" and a["quantity"] == 2 and a["sale_price"] == 140 and a["expires"]
    assert b["status"] == "lowest" and b["gap_pct"] == 0 and b["suggest_price"] is None
    assert c["status"] == "unknown" and c["lowest"] is None and c["market_count"] == 0
    assert view["listings_total"] == 140 + 100 + 5 + 80 and view["listings_net"] == 300


def test_my_sales_settled_marks_pending_and_compares_with_market():
    view = dashboard.my_sales_view(_my_store(), 12306)
    assert [x["delivery_id"] for x in view["settled"]] == ["Y", "X"]      # newest first, malformed skipped
    y, x = view["settled"]
    assert y["pending"] and not x["pending"]
    assert x["unit_price"] == 50 and x["diff_pct"] == 20.0 and y["diff_pct"] == 25.0
    assert view["settled_total"] == 158 and view["pending_total"] == 70


def test_my_sales_without_responses_or_with_bad_bodies():
    s = Store(":memory:")
    view = dashboard.my_sales_view(s)
    assert view["listings"] == [] and view["settled"] == [] and view["listings_ts"] is None
    assert view["listings_total"] == view["listings_net"] == view["settled_total"] == view["pending_total"] == 0
    s.add_response(1.0, dashboard.MY_SALES, "", 200, "not json")
    s.add_response(1.0, dashboard.MY_SETTLED, "", 200, json.dumps({"deliveries": "nope"}))
    s.add_response(2.0, dashboard.MY_PENDING, "", 500, "{}")
    s.add_response(3.0, dashboard.MY_SALES, "", 401, json.dumps({"sales": [_sale("1", 1, 5)]}))  # errors ignored
    view = dashboard.my_sales_view(s)
    assert view["listings"] == [] and view["settled"] == [] and view["listings_ts"] == 1.0


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setattr(updates, "status", lambda: {"available": False})   # no GitHub call from tests
    path = tmp_path / "m.db"
    monkeypatch.setenv("AION2_DB", str(path))
    _store_file = Store(path)
    _store_file.add_snapshots(NOW, 12306, [("1", 60.0, 8)])
    _store_file.close()
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), dashboard.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield httpd.server_address[1], path
    httpd.shutdown()


def _req(port, method, path, body=None, headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers or {})
    r = c.getresponse()
    return r.status, r.read()


def test_http_api(server):
    port, path = server
    status, html = _req(port, "GET", "/")
    assert status == 200 and b"Fiyat de" in html
    status, body = _req(port, "GET", "/api/items")
    assert status == 200 and json.loads(body)["items"][0]["item_key"] == "1"
    status, _ = _req(port, "POST", "/api/name", {"item_key": "1", "name": "Pure Odyle"},
                     {"Content-Type": "application/json"})
    assert status == 200
    status, _ = _req(port, "POST", "/api/watch", {"item_key": "1", "target": "55000"},
                     {"Content-Type": "application/json"})
    detail = json.loads(_req(port, "GET", "/api/item/1")[1])
    assert detail["name"] == "Pure Odyle" and detail["watch"] == {"target": 55000}
    status, body = _req(port, "GET", "/api/my-sales?server=12306&lang=en")
    assert status == 200 and json.loads(body)["listings"] == []


def test_tooltip_endpoint(server, monkeypatch):
    port, path = server
    sword = {"id": 110230019, "name": "Star Dragon Lord Longsword", "gradeName": "Unique", "categoryName": "Longsword",
             "type": "Equip", "icon": "sword.png", "level": 70, "equipLevel": 45, "raceName": "Asmodians",
             "classNames": ["Templar"], "tradable": True, "magicStoneSlotCount": 4,
             "mainStats": [{"id": "WeaponAccuracy", "name": "Accuracy", "value": "150"}], "sources": ["Crafting"]}
    asked = []

    def fake_fetch(key, lang="en", timeout=15):
        asked.append((key, timeout))
        if key == "1":
            raise OSError("no network")
        return sword

    iteminfo._tooltip_failed.clear()
    monkeypatch.setattr(iteminfo, "fetch", fake_fetch)
    status, body = _req(port, "GET", "/api/tooltip/110230019?lang=en")
    t = json.loads(body)
    assert status == 200 and t["detail"] is True and t["name"] == "Star Dragon Lord Longsword"
    assert (t["item_level"], t["equip_level"], t["race"], t["manastone_slots"], t["godstone_slots"]) == \
        (70, 45, "Asmodians", 4, None)
    assert t["main_stats"] == [{"name": "Accuracy", "value": "150", "min": None}]
    assert json.loads(_req(port, "GET", "/api/tooltip/110230019")[1]) == t           # now from the database
    _req(port, "POST", "/api/name", {"item_key": "1", "name": "Benim"}, {"Content-Type": "application/json"})
    status, body = _req(port, "GET", "/api/tooltip/1")
    miss = json.loads(body)
    assert status == 200 and miss["detail"] is False and miss["name"] == "Benim" and miss["official_name"] is None
    assert set(miss) == set(t) and miss["sub_stats"] == [] and miss["tradable"] is None
    _req(port, "GET", "/api/tooltip/1")                                              # not asked again so soon
    assert asked == [("110230019", iteminfo.TOOLTIP_TIMEOUT), ("1", iteminfo.TOOLTIP_TIMEOUT)]
    assert _req(port, "GET", "/api/tooltip/abc")[0] == 404
    iteminfo._tooltip_failed.clear()


def test_recipe_endpoint(server):
    port, path = server
    from aion2market import recipes
    ingot = next(r for r in recipes.SINGLES if r["key"] == "610710001" and r["qty"] == 1)
    ore = ingot["materials"][0][0]
    guard = next(c for c in recipes.CHAINS if c["slot"] == "Guard" and c["race"] == "Asmodians")
    s = Store(path)
    s.add_snapshots(NOW, 12306, [(ore, 100.0, 9), ("610710001", 500.0, 9), (guard["steps"][0]["output"][0], 7.0, 1)])
    s.set_item_info(ore, {"name": "Ore", "gradeName": "Rare", "icon": "ore.png"}, NOW)
    s.close()
    status, body = _req(port, "GET", "/api/recipe/610710001?server=12306&lang=en")
    data = json.loads(body)
    r = next(r for r in data["recipes"] if r["qty"] == 1)
    assert status == 200 and data["item_key"] == "610710001"
    assert set(r) == {"profession", "category", "mastery", "race", "qty", "combo", "tries", "materials", "cost",
                      "unit_cost", "market_price", "npc"}
    assert (r["cost"], r["unit_cost"], r["market_price"], r["npc"], r["combo"], r["tries"]) == \
        (200, 200, 500.0, True, False, None)
    assert r["materials"][0] == {"item_key": ore, "name": ingot["materials"][0][1], "qty": ingot["materials"][0][2],
                                 "price": 100.0, "via": "market", "icon": "ore.png", "grade_name": "Rare",
                                 "has_recipe": False, "owned": None}
    # a chain tier: the tier before it (bought here) leads the materials
    step2 = json.loads(_req(port, "GET", f"/api/recipe/{guard['steps'][1]['output'][0]}")[1])["recipes"]
    assert len(step2) == 1 and step2[0]["combo"] and step2[0]["race"] == "Asmodians"
    assert (step2[0]["materials"][0]["item_key"], step2[0]["materials"][0]["price"], step2[0]["materials"][0]["via"]) \
        == (guard["steps"][0]["output"][0], 7.0, "market")
    assert json.loads(_req(port, "GET", "/api/recipe/1")[1]) == \
        {"item_key": "1", "recipes": [], "inventory_ts": None}
    assert _req(port, "GET", "/api/recipe/x1")[0] == 404


def test_static_assets_are_served_from_an_allowlist(server):
    port, _ = server
    _, html = _req(port, "GET", "/")
    assets = {"app.css": "text/css", "i18n.js": "text/javascript", "core.js": "text/javascript",
              "pages.js": "text/javascript", "views.js": "text/javascript", "detail.js": "text/javascript",
              "tooltip.js": "text/javascript", "main.js": "text/javascript"}
    for name, ctype in assets.items():
        assert f'"{name}?v={dashboard.__version__}"'.encode() in html
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        c.request("GET", f"/{name}?v=1")
        r = c.getresponse()
        assert r.status == 200 and r.getheader("Content-Type") == ctype + "; charset=utf-8"
        assert r.getheader("Cache-Control") == "no-store" and r.read()
    for bad in ("/../store.py", "/%2e%2e/store.py", "/..%2fstore.py", "/web/app.css", "/icon.ico", "/x.js"):
        assert _req(port, "GET", bad)[0] in (403, 404)
    assert _req(port, "GET", "/app.css", headers={"Host": "evil.example:8765"})[0] == 403


def test_hide_settings_are_validated_and_persisted(server):
    port, path = server
    j = {"Content-Type": "application/json"}
    assert json.loads(_req(port, "GET", "/api/settings")[1])["exclude"] == {"rules": [], "items": [], "show_hidden": False}
    sent = {"exclude": {"rules": [{"grades": ["Rare"], "categories": ["Top", "Legs"]},
                                  {"grades": [], "categories": []},              # matches everything: dropped
                                  "junk"],
                        "items": ["610610015", "<script>"], "show_hidden": 1}}
    status, body = _req(port, "POST", "/api/settings", sent, j)
    expected = {"rules": [{"grades": ["Rare"], "categories": ["Top", "Legs"]}], "items": ["610610015"],
                "show_hidden": True}
    assert status == 200 and json.loads(body)["exclude"] == expected
    # stored in the database, so a new server (or another browser) gets the same settings
    assert dashboard.get_exclude(Store(path)) == expected


def test_cross_site_and_foreign_host_requests_are_refused(server):
    port, _ = server
    # form posts (no JSON content type) and DNS-rebinding hosts are rejected
    assert _req(port, "POST", "/api/name", {"item_key": "1", "name": "x"}, {"Content-Type": "text/plain"})[0] == 403
    assert _req(port, "GET", "/api/items", headers={"Host": "evil.example:8765"})[0] == 403


def _refused_head(headers, length):
    return f"POST /api/name HTTP/1.1\r\n{headers}\r\nContent-Length: {length}\r\n\r\n".encode()


@pytest.mark.parametrize("headers", ["Host: 127.0.0.1\r\nContent-Type: text/plain",
                                     "Host: evil.example:8765\r\nContent-Type: application/json"])
def test_refused_post_gets_its_answer_when_the_body_arrives_late(server, headers):
    # http.client sends the body after the headers. If the server has closed by then, Windows aborts the
    # connection (WinError 10053) and the 403 is lost.
    port, path = server
    body = b'{"item_key": "1", "name": "x"}'
    with socket.create_connection(("127.0.0.1", port), timeout=5) as c:
        c.sendall(_refused_head(headers, len(body)))
        time.sleep(0.2)
        c.sendall(body)
        time.sleep(0.2)
        answer = b""
        while chunk := c.recv(4096):
            answer += chunk
    assert answer.startswith(b"HTTP/1.0 403") and answer.endswith(b"forbidden")
    store = Store(path)
    assert store.name("1") is None
    store.close()


@pytest.mark.parametrize("max_bytes, max_seconds", [(1000, 60.0), (10**9, 0.2)])
def test_refused_post_is_only_read_up_to_a_limit(server, monkeypatch, max_bytes, max_seconds):
    monkeypatch.setattr(dashboard, "REFUSED_MAX_BYTES", max_bytes)
    monkeypatch.setattr(dashboard, "REFUSED_MAX_SECONDS", max_seconds)
    port, _ = server
    with socket.create_connection(("127.0.0.1", port), timeout=5) as c:
        c.sendall(_refused_head("Host: 127.0.0.1\r\nContent-Type: text/plain", 10**9))
        with pytest.raises(ConnectionError):        # the server hangs up instead of reading on
            for _ in range(500):
                c.sendall(b"x" * 100)
                time.sleep(0.01)


@pytest.mark.parametrize("installed", [True, False])
def test_npcap_status(monkeypatch, installed):
    from aion2market import app
    monkeypatch.setattr(app, "npcap_installed", lambda: installed)
    assert dashboard.npcap_status() == {"installed": installed, "url": app.NPCAP_URL}


def test_sync_switch_endpoint(server):
    port, path = server
    h = {"Content-Type": "application/json"}
    status, body = _req(port, "POST", "/api/sync", {"enabled": False}, h)
    assert status == 200 and json.loads(body)["enabled"] is False
    assert _req(port, "POST", "/api/sync", {"enabled": "yes"}, h)[0] == 400
    s = Store(path)
    assert s.get_meta("sync.enabled") == "0"
    s.close()


def test_says_where_the_newest_price_came_from():
    s = Store(":memory:")
    s.add_snapshots(NOW - 3600, 12306, [("1", 10.0, 3), ("2", 20.0, 1)])                    # the game
    s.add_snapshots(NOW - 60, 12306, [("1", 9.0, 4)], origin="exchange")                       # aion2.exchange
    s.add_snapshots(NOW - 30, 99, [("3", 5.0, 2)], origin="shared")              # another server: not counted
    out = dashboard.item_rows(s, NOW, server_id=12306)
    assert out["latest_origin"] == "exchange" and out["latest"] == NOW - 60
    s.add_snapshots(NOW - 10, 12306, [("2", 19.0, 1)])
    assert dashboard.item_rows(s, NOW, server_id=12306)["latest_origin"] == "local"
    assert dashboard.item_rows(Store(":memory:"), NOW)["latest_origin"] is None


def test_inventory_page_counts_the_warehouse_by_default():
    core = (Path(dashboard.__file__).parent / "web" / "core.js").read_text(encoding="utf-8")
    assert 'INV_PLACES.includes(state.invPlace) ? state.invPlace : "all"' in core


def _web(name: str) -> str:
    return resources.files("aion2market").joinpath("web", name).read_text(encoding="utf-8")


def test_scripts_only_look_up_elements_that_exist():
    scripts = "".join(_web(n) for n in ("core.js", "pages.js", "views.js", "detail.js", "tooltip.js", "main.js"))
    known = set(re.findall(r'\bid="([\w-]+)"', _web("index.html") + scripts))
    known |= set(re.findall(r'\.id = "([\w-]+)"', scripts))
    used = set(re.findall(r'getElementById\("([\w-]+)"\)', scripts))
    assert used - known == set()


def test_page_texts_have_an_english_translation():
    texts: set[str] = set()

    class Texts(HTMLParser):
        def handle_starttag(self, tag, attrs):
            texts.update(v for k, v in attrs if k in ("title", "placeholder", "aria-label") and v)

        def handle_data(self, data):
            texts.add(data.strip())

    Texts().feed(_web("index.html"))
    same = {"Aion 2 Market", "Aion", "Market", "TR", "EN", "Türkçe", "English", "Enter", "Esc", "__VERSION__"}
    words = {x for x in texts - same if re.search(r"[^\W\d_]{2}", x)}
    i18n = _web("i18n.js")
    assert {x for x in words if f'"{x}":' not in i18n} == set()
