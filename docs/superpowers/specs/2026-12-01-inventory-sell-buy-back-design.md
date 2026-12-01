# Inventory: sell now, buy back later, or keep for crafting

Date: 2026-12-01 · Size: small change · Status: awaiting approval

## Why

In Aion 2 the best gear is crafted, and crafting materials are hard to get. The Odyle and materials the
user holds are crafting stock, not things to cash out. Crafting doesn't have to happen right away, so
when a held material is selling unusually high, the user can sell it, buy it back later when it's
cheaper, craft then, and keep the difference. The app should make that call for each material.

## Goals

- On **My inventory**, every Odyle and crafting material the user holds (the families in
  `conversions.py`) gets one of two signals:
  - **Keep for crafting**: selling now and buying back later wouldn't cover the market tax.
  - **Sell now → buy back**: it sells clearly above what it costs to get back, even after the tax.
- The buy-back route can be a conversion: getting the item back from a higher grade or from Odyle,
  divided by the yield, when that's cheaper than buying the item itself.
- The app decides on its own; the user gives no time window (they can wait).

## Non-goals

- Knowing which gear the user is crafting (option B), and desktop alerts (option C). Both can be added
  on top later.
- Changing the signals of items that aren't crafting materials.
- Suggesting purchases (that's the deals page).

## Anti-goals

- Telling the user to sell into a price that's a new normal rather than a spike: they'd buy back
  higher and lose crafting stock.
- Profits on paper for whole stacks the market can't absorb, with no warning.

## Approaches

- **A. Per-material signal on My inventory (picked).** No setup, uses only data the app already
  has, and B and C can be added on top later.
- B. Tied to the target gear on the Crafting page: more useful when crafting a single chain, but much
  more work, and it needs the user to set and maintain a target.
- C. A plus a desktop alert: a later add-on.

## Design

- **Sell price S:** what the inventory page already uses (the cheapest listing; never a bogus
  far-above-normal listing, so `check` items never get this signal).
- **Buy-back cost B per unit:** the lowest of the item's own 7-day average and, for each conversion
  source, the source's 7-day average ÷ its yield (`conversions.sources`). Normal prices, not today's
  listings, because the buy-back happens later.
- **Sell now → buy back** when both hold:
  - the profit per unit `S × (1 − fee) − B` is at least a small margin of B (`REBUY_MIN_GAIN`,
    proposed 5 %);
  - S is above the item's 30-day median, so it's a spike and not a new normal.
  
  Otherwise the item is **Keep for crafting**. Without a 7-day average there's no buy-back estimate;
  the item keeps the page's existing sell / wait / normal signal.
- **Spike (added in review):** "a spike" means the cheapest listing is at least 10 % over the item's
  own 7-day average (`REBUY_SPIKE`) as well as above its 30-day median, so a structurally cheaper
  conversion route alone never triggers "sell" at a normal price.
- **Selling price in the profit:** one under the cheapest listing, the price the page tells you to list at.
- **Row text:** sell at S → buy back around B (via the item itself, or e.g. "Radiant Odyle ÷9"),
  the cheapest weekday to buy (the market-wide weekday pattern the page already has), and the total
  profit for the units held.
- **Thin market warning:** when the units held are more than the item's current listing count, the
  row warns that selling them all may push the price down.
- These two signals replace sell / wait / normal for crafting materials only; other items are
  unchanged. The signal filter on the page gets the two new options.
- Texts in Turkish and English, like the rest of the page.

## Left to the builder

- Exact names and keys of the new signals and filter buttons.
- Whether the summary cards at the top count "Sell now → buy back" value.
- Test layout (`tests/test_dashboard.py`, like the existing inventory tests).
