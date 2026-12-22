"""Buy-or-craft and craft-and-sell at current market prices, for every recipe in recipes.py.

Chains (equipment): for every tier, best = min(buy it on the market, expected attempts x (best previous tier +
this step's materials) - what the normal items left by the attempts without a combo sell for). Single recipes (potions, food, scrolls, materials): the cost of one craft
against what its output sells for after the market fee.

A material costs the cheapest of: buying it, converting something bought (Odyle of its grade 1:1, or itself /
Odyle of a higher grade broken down 1:3 per grade, see conversions), or crafting it
from its own recipe. Bound shop materials come from an NPC; their price isn't known, so they count as
0 and the result is marked.

Transfer crafting (succession) can't fail, but binds the item to the character: it can be the cheapest way to get
a piece to wear, never one to sell, so sell_profit rests on the combo route and the upgrade tiers have none.
"""
from __future__ import annotations

from . import conversions
from .recipes import CHAINS, SINGLES, is_npc_item, recipes_for

LEFTOVER_MIN_LISTINGS = 5     # a normal item listed less than this has no price worth counting on
MAX_DEPTH = 3                 # material -> its recipe -> its materials ...


def material_cost(key: str, prices: dict[str, dict], name: str = "", _seen: frozenset = frozenset()) -> dict | None:
    """Cheapest way to get one unit: {'price', 'via': 'market'|'world'|'odyle'|'convert'|'craft'|'npc', 'via_key'},
    or None. 'odyle' is converting an Odyle, 'convert' breaking down a higher grade of the same material.

    'world' is buying it on the World Market, when its entry carries a ``world_price``."""
    options = []
    if key in prices:
        options.append((prices[key]["price"], "market", key))
        if prices[key].get("world_price") is not None:
            options.append((prices[key]["world_price"], "world", key))
    for src, y in conversions.sources(key):
        if src in prices:
            via = "odyle" if conversions.PLACE[src][0] == conversions.ODYLE else "convert"
            options.append((prices[src]["price"] / y, via, src))
    if len(_seen) < MAX_DEPTH and key not in _seen:
        for r in recipes_for(key):
            cost, _, npc = recipe_cost(r, prices, _seen | {key})
            if cost is not None:
                options.append((cost / r["qty"], "craft", key) if not npc else (cost / r["qty"], "craft_npc", key))
    if not options:
        return {"price": 0.0, "via": "npc", "via_key": key} if is_npc_item(name) else None
    price, via, via_key = min(options, key=lambda o: o[0])      # ties: the first (buying it) wins
    return {"price": price, "via": via, "via_key": via_key}


def recipe_cost(recipe: dict, prices: dict[str, dict], _seen: frozenset = frozenset()) -> tuple[float | None, list[dict], bool]:
    """(material cost of one craft, material lines, whether NPC materials were left out)."""
    lines: list[dict] = []
    total: float | None = 0.0
    npc = False
    for key, name, qty in recipe["materials"]:
        mc = material_cost(key, prices, name, _seen)
        lines.append({"item_key": key, "name": name, "qty": qty, **(mc or {"price": None, "via": None})})
        total = None if mc is None or total is None else total + mc["price"] * qty
        npc = npc or (mc is not None and mc["via"] in ("npc", "craft_npc"))
    return total, lines, npc


def _step_cost(step: dict, prices: dict[str, dict], known: dict[str, dict] | None = None,
               materials: list | None = None) -> tuple[float | None, list[dict], bool]:
    """Material cost of one attempt. ``known`` maps item keys of this chain's earlier tiers to their tier:
    an upgrade that eats e.g. the Artisan's Splendent piece pays that tier's own cheapest route."""
    mats = step["materials"] if materials is None else materials
    own = [m for m in mats if known and m[0] in known and known[m[0]]["exact_cost"] is not None]
    cost, lines, npc = recipe_cost({"materials": [m for m in mats if m not in own]}, prices)
    for key, name, qty in own:
        tier = known[key]  # type: ignore[index]
        lines.append({"item_key": key, "name": name, "qty": qty, "price": tier["exact_cost"],
                      "via": "market" if tier["best"] == "buy" else "craft"})
        cost = None if cost is None else cost + tier["exact_cost"] * qty
    return cost, lines, npc


def _leftover(leftover: tuple[str, str, float], attempt: float | None, prices: dict[str, dict],
              fee_pct: float) -> dict:
    """The normal items left while waiting for one combo and what selling them brings in after the fee. One is
    never worth more than an attempt costs, or a wishful listing would make crafting look free."""
    key, name, qty = leftover
    p = prices.get(key, {})
    sell = p.get("sell", p.get("price")) if p.get("count", 0) >= LEFTOVER_MIN_LISTINGS else None
    each = 0.0 if sell is None or attempt is None else min(sell * (1 - fee_pct / 100), attempt)
    return {"item_key": key, "name": name, "qty": qty, "income": each * qty}


def _tier(output: tuple[str, str], tries: float, material_cost: float | None, prev_best: dict | None,
          prices: dict[str, dict], fee_pct: float, alt_craft: float | None = None,
          leftover: tuple[str, str, float] | None = None, bound: bool = False) -> dict:
    key, name = output
    market = prices.get(key, {}).get("price")
    sell = prices.get(key, {}).get("sell", market)          # what selling it can count on (dashboard.sell_price)
    world = prices.get(key, {}).get("world_price")
    buy = market if world is None or (market is not None and market <= world) else world
    prev_exact = prev_best["exact_cost"] if prev_best else 0        # unrounded, so errors don't pile up
    # every attempt uses up one of the previous tier too
    attempt_cost = None if material_cost is None or prev_exact is None else material_cost + prev_exact
    left = _leftover(leftover, attempt_cost, prices, fee_pct) if leftover else None
    craft = None if attempt_cost is None else attempt_cost * tries - (left["income"] if left else 0)
    proc_craft = craft                                  # waiting for the proc, or the plain recipe
    by_succession = alt_craft is not None and (craft is None or alt_craft < craft)
    if by_succession:
        craft = alt_craft
    options = [(c, how) for c, how in ((buy, "buy"), (craft, "craft")) if c is not None]
    cost, how = min(options) if options else (None, None)
    return {
        "world_price": world, "buy_world": how == "buy" and buy is not None and buy == world and buy != market,
        "item_key": key, "name": name, "tries": tries, "by_succession": by_succession,
        "proc_craft_cost": None if proc_craft is None else round(proc_craft),
        "attempt_cost": None if attempt_cost is None else round(attempt_cost),
        "leftover": left and {**left, "income": round(left["income"])},
        "market_price": market, "listings": prices.get(key, {}).get("count"),
        "craft_cost": None if craft is None else round(craft),          # from the best previous tier, on average
        "best": how, "cost": None if cost is None else round(cost), "exact_cost": cost,
        "bound": bound,                                     # every way to craft it binds it
        "sell_cost": None if proc_craft is None or bound else round(proc_craft),
        # crafting it (the way that leaves it tradable) and selling it, after the market fee
        "sell_price": sell,
        "sell_profit": None if proc_craft is None or sell is None or bound
        else round(sell * (1 - fee_pct / 100) - proc_craft),
    }


def detect_race(prices: dict[str, dict]) -> str | None:
    """Elyos and Asmodian equipment have different keys; the market shows one side's."""
    seen = {"Elyos": 0, "Asmodians": 0}
    for chain in CHAINS:
        for step in chain["steps"]:
            seen[chain["race"]] += step["output"][0] in prices
    return max(seen, key=seen.__getitem__) if any(seen.values()) else None


def plan(prices: dict[str, dict], fee_pct: float = 12.0, lang: str = "tr", race: str | None = None) -> list[dict]:
    """prices: item_key -> {'price', 'count'} for items listed right now. Chains of ``race`` (all if None)."""
    return [_plan_chain(chain, prices, fee_pct, lang) for chain in CHAINS if not race or chain["race"] == race]


def _plan_chain(chain: dict, prices: dict[str, dict], fee_pct: float, lang: str) -> dict:
    steps, prev, npc = [], None, False
    known: dict[str, dict] = {}          # this chain's earlier tiers by item key
    for step in chain["steps"]:
        attempt, lines, step_npc = _step_cost(step, prices, known)
        npc = npc or step_npc
        entry = {"step": step["step"], "materials": lines, "npc": step_npc}
        alt = None
        if "normal_output" in step:
            entry["normal_result"] = _tier(step["normal_output"], step["normal_tries"], attempt, prev,
                                           prices, fee_pct)
            if "succession" in step:
                # the normal item plus the succession materials: no proc to wait for
                s_cost, _, s_npc = recipe_cost({"materials": step["succession"]["materials"]}, prices)
                normal_cost = entry["normal_result"]["exact_cost"]
                if s_cost is not None and normal_cost is not None:
                    alt = normal_cost + s_cost
                    npc = npc or s_npc
        tier = _tier(step["output"], step["tries"], attempt, prev, prices, fee_pct, alt, step.get("leftover"),
                     bool(step.get("upgrade")))
        entry["result"] = tier
        steps.append(entry)
        known[step["output"][0]] = tier
        if "succession" in step:
            known[step["succession"]["output"][0]] = tier
        if "normal_result" in entry:
            known[step["normal_output"][0]] = entry["normal_result"]
        prev = tier
    return {"slot": chain["slot"], "profession": chain["profession"], "race": chain["race"],
            "steps": steps, "route": route(steps, lang), "npc": npc}


# Chain results by item key: (chain, step index, whether it is the last step's normal result).
_CHAIN_RESULTS: dict[str, list[tuple[dict, int, bool]]] = {}
for _chain in CHAINS:
    for _i, _step in enumerate(_chain["steps"]):
        _CHAIN_RESULTS.setdefault(_step["output"][0], []).append((_chain, _i, False))
        if "normal_output" in _step:
            _CHAIN_RESULTS.setdefault(_step["normal_output"][0], []).append((_chain, _i, True))
        if "succession" in _step:
            _CHAIN_RESULTS.setdefault(_step["succession"]["output"][0], []).append((_chain, _i, False))


def has_recipe(key: str) -> bool:
    return key in _CHAIN_RESULTS or bool(recipes_for(key))


def _material_lines(lines: list[dict]) -> list[dict]:
    return [{"item_key": m["item_key"], "name": m["name"], "qty": m["qty"], "price": m["price"], "via": m["via"],
             "has_recipe": has_recipe(m["item_key"])} for m in lines]


def recipes_of(key: str, prices: dict[str, dict], fee_pct: float = 12.0, race: str | None = None) -> list[dict]:
    """Every way to craft ``key`` (a single recipe's output or any tier of an equipment chain), priced
    like plan() and singles(). With a ``race``, the other race's recipes are left out unless they are
    the only ones."""
    out = []
    for chain, i, normal in _CHAIN_RESULTS.get(key, []):
        steps = _plan_chain(chain, prices, fee_pct, "en")["steps"]
        tier = steps[i]["normal_result" if normal else "result"]
        npc_before = False            # NPC materials on the cheapest route to the previous tier
        for s in steps[:i]:
            npc_before = s["result"]["best"] == "craft" and (s["npc"] or npc_before)
        materials = _material_lines(steps[i]["materials"])
        if i:
            # Every attempt consumes the previous tier's result too, at whatever its own cheapest route costs.
            prev = steps[i - 1]["result"]
            via = {"buy": "world" if prev.get("buy_world") else "market",
                   "craft": "craft_npc" if npc_before else "craft"}.get(prev["best"])
            materials.insert(0, {"item_key": prev["item_key"], "name": prev["name"], "qty": 1,
                                 "price": prev["exact_cost"], "via": via, "has_recipe": True})
        out.append({"profession": chain["profession"], "category": chain["slot"],
                    "mastery": chain["steps"][i]["mastery"], "race": chain["race"], "qty": 1,
                    "combo": not normal and not chain["steps"][i].get("upgrade"), "tries": tier["tries"],
                    "leftover": tier["leftover"], "bound": tier["bound"], "materials": materials,
                    "cost": tier["attempt_cost"], "unit_cost": tier["proc_craft_cost"],
                    "market_price": tier["market_price"],
                    "npc": steps[i]["npc"] or npc_before})
        succ = chain["steps"][i].get("succession")
        if succ and not normal:
            # the guaranteed route to the Splendent item: the normal item, then the succession materials
            s_cost, s_lines, s_npc = recipe_cost({"materials": succ["materials"]}, prices)
            base = steps[i]["normal_result"]
            out.append({"profession": chain["profession"], "category": chain["slot"],
                        "mastery": chain["steps"][i]["mastery"], "race": chain["race"], "qty": 1,
                        "combo": False, "tries": 1.0, "succession": True, "bound": True,
                        "materials": [{"item_key": base["item_key"], "name": base["name"], "qty": 1,
                                       "price": base["exact_cost"], "via": "market" if base["best"] == "buy" else "craft",
                                       "has_recipe": True}] + _material_lines(s_lines),
                        "cost": None if s_cost is None else round(s_cost),
                        "unit_cost": None if s_cost is None or base["exact_cost"] is None
                        else round(s_cost + base["exact_cost"]),
                        "market_price": tier["market_price"], "npc": s_npc})
    for r in recipes_for(key):
        cost, lines, npc = recipe_cost(r, prices)
        out.append({"profession": r["profession"], "category": r["category"], "mastery": r["mastery"],
                    "race": r["race"], "qty": r["qty"], "combo": False, "tries": None,
                    "materials": _material_lines(lines),
                    "cost": None if cost is None else round(cost),
                    "unit_cost": None if cost is None else round(cost / r["qty"]),
                    "market_price": prices.get(key, {}).get("price"), "npc": npc})
    mine = [r for r in out if r["race"] in (race, None)] if race else out
    return mine or out


def singles(prices: dict[str, dict], fee_pct: float = 12.0, race: str | None = None) -> list[dict]:
    """Craft-and-sell for every single recipe whose output can be sold, most profitable first."""
    out = []
    for r in SINGLES:
        if (race and r["race"] not in (race, None)) or is_npc_item(r["name"]):
            continue
        cost, lines, npc = recipe_cost(r, prices)
        market = prices.get(r["key"], {}).get("price")
        sell = prices.get(r["key"], {}).get("sell", market)
        revenue = None if sell is None else sell * r["qty"] * (1 - fee_pct / 100)
        profit = None if cost is None or revenue is None else revenue - cost
        out.append({
            "item_key": r["key"], "name": r["name"], "profession": r["profession"], "category": r["category"],
            "mastery": r["mastery"], "qty": r["qty"], "materials": lines, "npc": npc,
            "cost": None if cost is None else round(cost),
            "unit_cost": None if cost is None else round(cost / r["qty"]),
            "market_price": market, "sell_price": sell, "listings": prices.get(r["key"], {}).get("count"),
            "revenue": None if revenue is None else round(revenue),
            "profit": None if profit is None else round(profit),
            "profit_pct": None if profit is None or not cost else round(profit / cost * 100, 1),
        })
    out.sort(key=lambda x: (x["profit"] is None, -(x["profit"] or 0)))
    return out


def route(steps: list[dict], lang: str = "tr") -> str:
    """Plain-language cheapest way to the final (combo) item, e.g. 'Artisan's'ı al, 4. adımı üret'."""
    en = lang == "en"
    final = steps[-1]["result"]
    if final["cost"] is None:
        return "Prices missing" if en else "Fiyat eksik"
    if final["best"] == "buy":
        if final.get("buy_world"):
            return "Buy it ready-made on the World Market" if en else "Dünya marketinden hazır al"
        return "Buy it ready-made" if en else "Hazır al"
    first_crafted = len(steps)
    for i in range(len(steps) - 1, -1, -1):
        if steps[i]["result"]["best"] == "craft":
            first_crafted = i + 1
        else:
            break
    if first_crafted == 1:
        return f"Craft from scratch (steps 1-{len(steps)})" if en else f"Baştan üret (1-{len(steps)}. adımlar)"
    prev = steps[first_crafted - 2]["result"]
    bought = prev["name"] + ((" (World Market)" if en else " (dünya marketi)") if prev.get("buy_world") else "")
    if en:
        todo = f"step {first_crafted}" if first_crafted == len(steps) else f"steps {first_crafted}-{len(steps)}"
        return f"Buy {bought}, craft {todo}"
    todo = f"{first_crafted}. adımı" if first_crafted == len(steps) else f"{first_crafted}-{len(steps)}. adımları"
    return f"{bought} al, {todo} üret"
