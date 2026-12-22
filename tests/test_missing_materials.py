"""Owned / needed materials in the recipe, and the bound twins the market never lists."""
import struct

import pytest
from test_dashboard import NOW

from aion2market import bound, dashboard, recipes
from aion2market import inventory as inv
from aion2market.store import Store

EBONY = "110230103"                                        # Ebony Dragon Lord Longsword, checked below
EGO, EGO_BOUND = "610511015", "630511015"


def _login(*stacks: tuple[str, int, int]) -> bytes:
    out = bytes(10)
    for n, (key, count, container) in enumerate(stacks):
        out += struct.pack("<II", 0x0D5000 + n, 0x4A00) + struct.pack("<IQBH", int(key), count, container, 7) + bytes(14)
    return out


def _owned(view: dict) -> dict[str, int | None]:
    return {m["item_key"]: m["owned"] for m in view["recipes"][0]["materials"]}


def test_bound_keys_pair_with_recipe_materials():
    materials = {m[0]: m[1] for r in recipes.RECIPES + recipes.UPGRADES for m in r["materials"]}
    assert set(bound.TRADABLE.values()) <= set(materials)
    assert not set(bound.TRADABLE) & set(bound.TRADABLE.values())
    # not a fixed offset: 630530005 is Raw Leather, not Expert's Refining Stone (610530005)
    assert materials[bound.TRADABLE["630530005"]] == "Raw Leather"
    assert "630543008" in bound.UNTRADABLE                                            # Professional Ink, NPC only
    assert bound.merge({EGO: 2, EGO_BOUND: 20, "630610004": 1, "630610006": 4}) == {EGO: 22, "610610016": 5}


def test_login_keeps_bound_and_npc_materials():
    s = Store(":memory:")
    s.add_snapshots(NOW, 12306, [(EGO, 5.0, 1)])
    game, conn = inv.GameTracker(s), inv.GameConnection()
    game.on_frame(conn, inv.INVENTORY_OPCODE, _login((EGO_BOUND, 20, 1), ("630543008", 9, 1), (EGO, 2, 15)), NOW)
    assert s.latest_inventory()[1] == {EGO_BOUND: 20, "630543008": 9}
    assert s.latest_warehouse()[1] == {EGO: 2}


def test_recipe_counts_bag_warehouse_and_bound():
    s = Store(":memory:")
    s.add_snapshots(NOW, 12306, [(EGO, 5.0, 9)])
    before = dashboard.recipe_view(s, EBONY, 12306)
    assert before["inventory_ts"] is None and set(_owned(before).values()) == {None}    # unknown, not zero
    s.set_inventory(NOW, {EGO_BOUND: 18, "610620016": 1})
    s.set_warehouse(NOW + 5, {EGO: 2, "610620016": 2})
    view = dashboard.recipe_view(s, EBONY, 12306)
    owned = _owned(view)
    assert view["inventory_ts"] == NOW + 5
    assert (owned[EGO], owned["610620016"], owned["610511013"]) == (20, 3, 0)


def test_recipe_matches_the_games_crafting_page():
    view = dashboard.recipe_view(Store(":memory:"), EBONY, 12306)
    assert sorted(m["qty"] for m in view["recipes"][0]["materials"]) == [1, 1, 3, 3, 6, 9, 15, 20, 41]


@pytest.mark.parametrize("place", ["bag", "all"])
def test_untradable_materials_stay_off_the_inventory_page(place):
    s = Store(":memory:")
    s.add_snapshots(NOW, 12306, [("1", 5.0, 1)])
    s.set_inventory(NOW, {EGO_BOUND: 20, "630543008": 9, "gone": 1})
    v = dashboard.inventory_view(s, 12306, place=place)
    assert v["items"] == [] and [u["item_key"] for u in v["unpriced"]] == ["gone"]
