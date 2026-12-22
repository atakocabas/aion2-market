import json

import pytest

from aion2market import crafting, dashboard, pricing
from aion2market.http1 import HttpMessage
from aion2market.market import handle_exchange
from aion2market.store import Store

DAY = 86400.0
NOW = 1_800_000_000.0


def _hourly(price, days, until=NOW):
    return [(until - h * 3600, price, 9) for h in range(int(days * 24), 0, -1)]


def test_a_price_counts_for_the_time_it_held_not_for_how_often_it_was_seen():
    # a day at 100 seen once, then an hour at 10 seen sixty times
    points = [(NOW - DAY - 3600, 100.0, 1)] + [(NOW - 3600 + i * 60, 10.0, 1) for i in range(60)]
    weights = pricing.time_weights(points, NOW, 7)
    assert pricing.share_at_or_above(weights, 100.0) == pytest.approx(24 / 25, abs=0.01)
    assert pricing.quantile(weights, 0.5) == 100.0
    # a gap in the data is not five days of the same price
    assert sum(w for _, w in pricing.time_weights([(NOW - 5 * DAY, 100.0, 1)], NOW, 7)) == DAY


def test_plan_weighs_the_chance_of_selling_against_the_fee():
    points = _hourly(100.0, 8)
    plan = pricing.sell_plan(points, 50.0, NOW, 12.0)
    assert plan["sell_at"] == 100.0 and plan["chance"] == 0.45          # it was at 100 all the time
    assert plan["profit"] == 38                                          # 100 * 0.88 - 50
    assert plan["expected"] == round(0.45 * 88 + 0.55 * 50 * 0.86 - 50) == 13
    assert plan["expected_pct"] == 26.5
    # 10 % under a steady price doesn't pay the 12 % fee, though someone who owns it gains by waiting a little
    small = pricing.sell_plan(points, 90.0, NOW, 12.0)
    assert small["expected"] < 0 < small["wait_gain_pct"]
    assert pricing.sell_plan(points, 100.0, NOW, 12.0) is None           # nothing above the current price
    assert pricing.sell_plan([], 100.0, NOW, 12.0) is None


def test_plan_prefers_the_likely_price_over_a_short_spike():
    points = _hourly(100.0, 8, NOW - 6 * 3600) + _hourly(130.0, 0.25)    # six hours at 130 in eight days
    assert pricing.sell_plan(points, 60.0, NOW, 12.0)["sell_at"] == 100.0


def _row(key, price, count, typical=None, suspect=None, **extra):
    return {"item_key": key, "name": key, "official_name": key, "icon": None, "grade_name": None, "category": None,
            "watched": False, "price": price, "count": count, "typical": typical, "suspect": suspect, "ts": NOW, **extra}


def test_sell_price_never_counts_on_a_lone_high_listing():
    assert dashboard.sell_price(_row("1", 150.0, 1, typical=100.0)) == 100.0
    assert dashboard.sell_price(_row("1", 80.0, 4, typical=100.0)) == 80.0
    assert dashboard.sell_price(_row("1", 80.0, 4)) == 80.0
    assert dashboard.sell_price(_row("1", 80.0, 0, typical=100.0)) is None


def test_cross_market_drops_fantasy_and_stale_prices_and_ranks_by_kinah():
    rows = [_row("fantasy", 20_000_000.0, 1, world=_row("fantasy", 1000.0, 18)),       # one silly listing here
            _row("stale", 1000.0, 9, world={**_row("stale", 100.0, 9), "ts": NOW - 3 * DAY}),
            _row("small", 100.0, 9, world=_row("small", 10.0, 9)),
            _row("big", 100_000.0, 9, world=_row("big", 50_000.0, 9)),
            _row("thin", 110_000.0, 2, world=_row("thin", 50_000.0, 9)),
            _row("spike", 100_000.0, 9, typical=50_000.0, world=_row("spike", 48_000.0, 9))]
    found = dashboard.cross_market(rows, 12.0, 22.0, now=NOW)
    assert [c["item_key"] for c in found] == ["big", "thin", "small"]
    assert found[0]["profit"] == 38_000 and found[0]["sell_at"] == 100_000 and found[0]["direction"] == "to_server"


def test_crafting_profit_uses_what_the_result_really_sells_for():
    recipe = next(r for r in crafting.SINGLES if r["key"] == "610710001" and r["qty"] == 1)
    prices = {recipe["materials"][0][0]: {"price": 100.0, "count": 9, "sell": 100.0},
              "610710001": {"price": 900.0, "count": 1, "sell": 500.0}}
    row = next(r for r in crafting.singles(prices, 10.0) if r["item_key"] == "610710001" and r["qty"] == 1)
    assert row["market_price"] == 900.0 and row["sell_price"] == 500.0 and row["profit"] == round(500 * 0.9 - 200)


def test_crafted_items_with_a_lone_listing_rank_after_the_rest():
    sales = [{"n": "lone", "sell_profit": 56e6, "listings": 1}, {"n": "few", "sell_profit": 10e6, "listings": 3},
             {"n": "solid", "sell_profit": 8e6, "listings": 5}]
    assert [s["n"] for s in sorted(sales, key=dashboard.craft_rank)] == ["solid", "few", "lone"]


def test_inventory_never_undercuts_a_mistyped_listing_and_says_when_to_ask_for_more():
    s = Store(":memory:")
    for key, now_price in (("1", 10.0), ("2", 80.0), ("3", 99.0)):
        for ts, price, count in _hourly(100.0, 8, NOW - 60):
            s.db.execute("INSERT INTO price_snapshots VALUES (?, 12306, ?, ?, ?, 'local')", (ts, key, price, count))
        s.add_snapshots(NOW - 30, 12306, [(key, now_price, 9)])
    s.set_inventory(NOW, {"1": 2, "2": 2, "3": 2})
    items = {i["item_key"]: i for i in dashboard.inventory_view(s, now=NOW)["items"]}
    assert items["1"]["suspect"] == "low" and items["1"]["suggest_price"] == 100      # not 9
    assert items["2"]["signal"] == "hold" and items["2"]["suggest_price"] == 100
    assert "100 fiyatından listele" in items["2"]["why"]
    assert items["3"]["signal"] == "normal" and items["3"]["suggest_price"] == 98


def _prices_response(s, **over):
    body = {"average_unit_price": "300.0000", "min_unit_price": "100.0000", "max_unit_price": "900.0000",
            "game_item_quantity": "2800", "total_from": "2026-11-23T00:00:00+09:00",
            "total_to": "2026-12-20T23:59:59.999+09:00", "list": [], **over}
    handle_exchange(s, HttpMessage("POST /trade/v1.0/prices/7 HTTP/1.1", {}, b'{"game_server_id":12306}'),
                    HttpMessage("HTTP/1.1 200 OK", {}, json.dumps(body).encode()), now=NOW)


def test_sold_stats_come_from_the_games_own_price_window():
    s = Store(":memory:")
    s.add_snapshots(NOW, 12306, [("7", 300.0, 5)])
    assert dashboard.sold_stats(s, "7", 12306) is None
    _prices_response(s)
    sold = dashboard.item_detail(s, "7")["sold"]
    assert (sold["avg"], sold["low"], sold["high"], sold["per_day"], sold["days"]) == (300.0, 100.0, 900.0, 100.0, 28)
    assert dashboard.sold_stats(s, "7", 12315) is None                   # another server's page
    s2 = Store(":memory:")
    s2.add_snapshots(NOW, 12306, [("7", 300.0, 5)])
    _prices_response(s2, game_item_quantity="0")                         # never sold
    assert dashboard.sold_stats(s2, "7", 12306) is None
