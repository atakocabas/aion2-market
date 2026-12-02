# Inventory sell-now / buy-back Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** On My inventory, give every held Odyle / crafting material a "Keep for crafting" or "Sell now → buy back" signal.

**Architecture:** A pure function in `dashboard.py` judges one held material from item rows (sell price now vs. the
cheapest normal-price way back, including conversions from `conversions.sources`); `inventory_view` calls it for
crafting materials and leaves other items as they are. The page shows the two new signals with their own filter
buttons and badge styles.

**Tech Stack:** Python 3.12 (stdlib), pytest; plain JS/HTML/CSS dashboard in `src/aion2market/web/`.

**Spec:** `docs/superpowers/specs/2026-12-01-inventory-sell-buy-back-design.md`

## Global Constraints

- Only items with `conversions.is_material(key)` get the new signals; every other item keeps sell / hold / normal / check.
- `REBUY_MIN_GAIN = 0.05`: profit per unit `S × (1 − fee/100) − B` must be ≥ `0.05 × B`.
- And `S > median30` (a spike, not a new normal).
- B = min(item's own `typical`, for each `(src, y)` in `conversions.sources(key)`: `src typical / y`). Normal prices, never today's listing.
- S = the cheapest listing; items whose cheapest listing is bogus (`suspect == "high"`) stay `check`.
- No `typical` on the item → the old signal logic applies unchanged.
- User-facing text in Turkish (default) and English (`TEXTS` in `dashboard.py`, `EN` in `i18n.js`).
- `.venv\Scripts\python scripts\verify.py` must print `ALL PASSED`; dashboard checked in preview `dashboard`.

## Review Focus

1. Source with no `typical` (new or never-seen item): skipped as a route, never a `None` division. → test in Task 1.
2. Item listed but `median30` is `None` (under 5 prices in 30 days): can't tell spike from normal → `keep`. → test in Task 1.
3. Holding more units than current listings: `thin` warning set, signal unchanged. → test in Task 1.
4. Bogus far-above-normal cheapest listing on a material: stays `check`, never `rebuy`. → test in Task 1.
5. Bag/warehouse "all" view summing the same material: signal computed on the summed count (profit_total uses it). → covered by Task 1's integration test (owned count flows through).

---

### Task 1: Rebuy advice in the inventory API

**Files:**
- Modify: `src/aion2market/dashboard.py` (new constant + `TEXTS` entries near `SELL_PREMIUM`; new function before `inventory_view`; `inventory_view` loop and return dict)
- Test: `tests/test_dashboard.py`

**Interfaces:**
- Produces: `REBUY_MIN_GAIN = 0.05`
- Produces: `rebuy_advice(r: dict, by_key: dict[str, dict], fee_pct: float, owned: int, lang: str = "tr") -> dict | None`
  - `None` when `r` isn't a crafting material, has no `typical`, has no listing, or is `suspect == "high"`.
  - Otherwise `{"signal": "rebuy" | "keep", "why": str, "sell_price": float, "buy_back": float (1 decimal),
    "via_key": str, "via_name": str, "yield": int, "profit_unit": int, "profit_total": int, "thin": bool}`;
    `via_key == r["item_key"]` and `yield == 1` when buying the item itself is cheapest.
- Produces: `inventory_view(store, server_id=None, lang="tr", place="bag", now: float | None = None)`; items that got
  advice carry `signal`, `why` from it and `"rebuy": <advice dict>`; return dict gains `"rebuy_value": int`
  (sum of `profit_total` over `rebuy` items).
- Text keys (tr / en): `rebuy` = "{name} ile geri al: adet başı ~{b}; şimdi satıp geri alırsan vergi sonrası +{v} (toplam +{t})" /
  "buy back via {name} at ~{b} each; selling now and buying back nets +{v} each after tax (+{t} total)";
  `keep` = "Üretime sakla: şimdi satıp geri almak vergiyi karşılamıyor" / "Keep for crafting: selling now and buying back doesn't cover the tax";
  `thin` = "elindeki {n} adet, markette {c} ilan var; hepsini satmak fiyatı düşürebilir" / "you hold {n}, the market has {c} listings; selling all may push the price down".

- [ ] **Step 1: Write the failing tests** (use `_mat_rows` from this file and set `typical` / `median30` on rows)

```python
def test_rebuy_when_a_spike_covers_the_tax():
    rows = _mat_rows(("610660030", "Fine Ruby Gemstone", 1500.0, 8))
    rows[0].update(typical=1000.0, median30=1000.0)
    a = dashboard.rebuy_advice(rows[0], {r["item_key"]: r for r in rows}, 12, owned=10)
    assert a["signal"] == "rebuy" and a["buy_back"] == 1000 and a["via_key"] == "610660030" and a["yield"] == 1
    assert a["profit_unit"] == 320 and a["profit_total"] == 3200 and not a["thin"]   # 1500*0.88 - 1000


def test_rebuy_buys_back_through_the_cheapest_conversion():
    rows = _mat_rows(("610660030", "Fine Ruby Gemstone", 1500.0, 8), ("610610016", "Radiant Odyle", 9000.0, 3),
                     ("610610015", "Pure Odyle", 9000.0, 3))
    rows[0].update(typical=1000.0, median30=1000.0)
    rows[1].update(typical=4500.0)                # 4500 / 9 = 500 per Fine Ruby
    # rows[2] has no typical: never a route
    a = dashboard.rebuy_advice(rows[0], {r["item_key"]: r for r in rows}, 12, owned=10)
    assert (a["via_key"], a["yield"], a["buy_back"], a["profit_unit"]) == ("610610016", 9, 500, 820)


def test_keep_when_tax_eats_the_gain_or_the_price_is_the_new_normal():
    rows = _mat_rows(("610660030", "Fine Ruby Gemstone", 1150.0, 8))
    rows[0].update(typical=1000.0, median30=1000.0)        # 1012 - 1000 = 12 < 50
    by = {r["item_key"]: r for r in rows}
    assert dashboard.rebuy_advice(rows[0], by, 12, owned=5)["signal"] == "keep"
    rows[0].update(price=1500.0, median30=1600.0)            # not above the 30-day median
    assert dashboard.rebuy_advice(rows[0], by, 12, owned=5)["signal"] == "keep"
    rows[0].update(median30=None)                            # can't tell spike from normal
    assert dashboard.rebuy_advice(rows[0], by, 12, owned=5)["signal"] == "keep"


def test_rebuy_advice_skips_non_materials_bogus_listings_and_warns_on_thin_markets():
    rows = _mat_rows(("610660030", "Fine Ruby Gemstone", 1500.0, 8), ("999", "Sword", 10.0))
    rows[0].update(typical=1000.0, median30=1000.0)
    by = {r["item_key"]: r for r in rows}
    assert dashboard.rebuy_advice(rows[1], by, 12, owned=1) is None
    assert dashboard.rebuy_advice(rows[0], by, 12, owned=20)["thin"]          # 20 held > 8 listings
    rows[0]["suspect"] = "high"
    assert dashboard.rebuy_advice(rows[0], by, 12, owned=5) is None
```

Plus one integration test `test_inventory_view_gives_materials_the_rebuy_signal`: a `Store(":memory:")` with ~10 days of
Fine Ruby at 1000 then a latest listing at 1500 (via `_series`), `s.set_inventory(NOW - 30, {"610660030": 10})`, and
`dashboard.inventory_view(s, now=NOW)`; assert the item's `signal == "rebuy"`, `rebuy["profit_total"] > 0` and
`view["rebuy_value"] == rebuy["profit_total"]`.

- [ ] **Step 2: Run to verify they fail**

Run: `.venv\Scripts\python scripts\verify.py --fast -k rebuy`
Expected: FAIL (`rebuy_advice` not defined / `inventory_view` has no `now`)

- [ ] **Step 3: Implement** `REBUY_MIN_GAIN`, the `TEXTS` keys, `rebuy_advice`, and in `inventory_view`: the `now`
  parameter passed to `item_rows(..., now=now)` and `weekday_pattern(series, now or time.time())`; for each priced item
  call `rebuy_advice(r, rows, fee, count, lang)` and, when it returns a dict, use its `signal` / `why` (append the
  `thin` text with " · " when set) and attach it as `"rebuy"`; add `rebuy_value`. The existing World Market note
  still appends to `why`.

- [ ] **Step 4: Run to verify they pass**

Run: `.venv\Scripts\python scripts\verify.py --fast -k "rebuy or inventory"`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/aion2market/dashboard.py tests/test_dashboard.py
git commit -m "Envanterde malzemeler için şimdi sat, sonra geri al önerisi"
```

### Task 2: Show the new signals on My inventory

**Files:**
- Modify: `src/aion2market/web/pages.js` (`SIGNAL_LABEL`, the signal cell in `renderInventory`)
- Modify: `src/aion2market/web/index.html` (`#invSignal` buttons)
- Modify: `src/aion2market/web/app.css` (badge styles next to `.badge.sell`)
- Modify: `src/aion2market/web/i18n.js` (EN strings)

**Interfaces:**
- Consumes: item fields `signal` (`"rebuy" | "keep"` added), `rebuy` (Task 1 dict), view field `rebuy_value`.

- [ ] **Step 1: Labels and filter.** `SIGNAL_LABEL` gains `rebuy: "Sat, geri al"` and `keep: "Üretime sakla"`;
  `#invSignal` gains `<button data-g="rebuy">Sat, geri al</button><button data-g="keep">Üretime sakla</button>`.
- [ ] **Step 2: Signal cell.** For `rebuy` show `t("{0}'den listele", fmt(r.suggest_price))` like `sell`, and under
  the `why` line the cheapest buy-back day: `t("en ucuz gün: {0}", invData.weekdays.cheapest)` when `invData.weekdays`
  exists. Badge CSS: `.badge.rebuy` uses the `sell` colors with the `--world` accent border; `.badge.keep` uses the
  `normal` colors.
- [ ] **Step 3: EN strings** for "Sat, geri al", "Üretime sakla", "en ucuz gün: {0}".
- [ ] **Step 4: Verify.** `.venv\Scripts\python scripts\verify.py` → `ALL PASSED`. Then the `verify-change` dashboard
  check: seed a scratch copy of `data/market.db` (back up first, restore after) with a held Fine Ruby spike and a Pure
  Ore at normal price, open My inventory in preview `dashboard`, see one "Sat, geri al" and one "Üretime sakla" row,
  filter by each, TR and EN, no console errors, 375 px layout.
- [ ] **Step 5: Commit**

```bash
git add src/aion2market/web
git commit -m "Envanter sayfasında sat-geri al ve üretime sakla sinyalleri"
```
