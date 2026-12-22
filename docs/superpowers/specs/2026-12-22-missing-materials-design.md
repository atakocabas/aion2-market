# Missing materials in the recipe (owned / needed): design

Approved in chat on 2026-12-22.

## Intent
When about to craft something, see what the game's crafting page shows: owned / needed per material and what is
missing, plus what completing it costs.

## Findings
- The untradable twin of a material has its own item key (`Wrathful Ego` 610511015, `(Bound)` 630511015). The
  tracker kept only keys known from the market, so bound materials and NPC ones (ink, solvent) were dropped.
- The twin's key does not follow from the tradable one (630530005 is Raw Leather, not Expert's Refining Stone), so
  the pairs are a table matched by name in NC's item data.

## Behaviour
- `/api/recipe/<key>`: every material has `owned` (bag + warehouse, bound twin included; null when no inventory was
  ever recorded); the response has `inventory_ts`.
- The recipe in the drawer shows `owned / needed` (red with the missing count), how many can be crafted, and the
  cost of what is missing. NPC and unpriced materials are left out of that cost and it says so.
- A stepper multiplies what is needed. It resets when another item is opened.
- Bound and NPC materials never appear on the inventory page: it is about selling.

## Approaches
1. **In the drawer's recipe** (picked): materials and prices are already there.
2. A separate page: duplicates the recipe list.

## Not included
Odyle conversions and crafting a missing material from its own materials don't count as owned.

## My calls
- Bound and tradable pieces are summed, on the understanding that a craft accepts either.
- `Balaur's Essence`, `Asvata Paper` and `Yggdrasil Paper` have no bound twin in the key ranges looked at.
