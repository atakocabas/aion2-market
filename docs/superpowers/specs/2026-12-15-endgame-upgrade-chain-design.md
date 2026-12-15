# Endgame upgrade chain (item level 62 → 102): design

## Intent
The user wants to craft a Longsword up to item level 102 (Splendent Wise Dragon Lord) and know, tier by
tier, whether to craft it or buy it, with market fee and the Splendent proc included. Same for every
craftable endgame item. Today `crafting.py` stops at True/Star Dragon Lord (mastery 55, item level 62).

## Findings
- aion2.app's `section=succession` lists the tiers after 62. Each card is `output  Upgrades  base  Materials`.
- Two kinds of card, both **deterministic** (no proc):
  1. `Splendent X` upgrades `X` for materials only (a guaranteed way to the Splendent version).
  2. `Next tier` (White, Wise, ...) upgrades `Splendent previous` for materials, sometimes including one
     equipment item (e.g. `Artisan's Splendent Orichalcum Longsword`, the chain's own step-3 Splendent).
- Mastery stops at 100; "102" is item level. Craft fee is 0 Kinah, so costs are materials + market fee.
- Splendent proc is 25 % per step (steps 1-4), as `recipes.py` already assumes.
- Craft-per-attempt mastery points are not published anywhere found, so mastery leveling is out of scope.

## Goals
- Scrape succession cards into `recipe_data.py` (`UPGRADES`), same generated-file pattern as `RECIPES`.
- Extend each chain with the upgrade tiers (item level 78, 94, 102 and their Splendent versions), cost =
  min(buy on market / World Market, best previous tier + materials), exactly like steps 1-4.
- The step-4 Splendent gets a second route: normal item + succession materials, against the 25 % proc.
- Equipment materials inside an upgrade card cost the chain's own tier (buy or craft), not just a market price.
- `plan()` output and the dashboard show the new tiers with the existing route text.

## Non-goals
- Mastery 1→100 leveling plan (needs per-craft points; revisit if the data appears).
- Armor/accessory chains are covered only as far as the same card shape parses; Longsword is the tested case.

## Approaches
1. **Extend the chain model** (picked): add deterministic steps after step 4 and reuse `_tier`/`route`.
   Smallest change, dashboard keeps working.
2. Separate "upgrade planner" module: clean, but duplicates buy-or-craft logic and needs new UI.
3. Static table in the README: no live prices, defeats the app.

## My calls (not confirmed with the user)
- `Splendent True Dragon Lord` has two item keys (…017 from the combo roll, …096 from succession) with
  identical stats. I treat them as interchangeable inputs and price them as one tier.
- Upgrade steps have `tries = 1.0` and no mastery gate (the cards show none).
