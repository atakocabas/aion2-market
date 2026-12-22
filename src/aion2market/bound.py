"""Untradable crafting materials: the "(Bound)" twins of market items, and the ones only NPCs sell.

A bound material has its own item key and never shows up on the market, but a craft uses it like the tradable
one. The twin's key does not follow from the tradable key, so the pairs were matched by name in NC's item data.
"""
from __future__ import annotations

from .recipes import CHAINS, SINGLES, is_npc_item

# bound key -> tradable key
TRADABLE: dict[str, str] = {
    "530116005": "510116005",  # Wind Serum
    "530715007": "510715007",  # White Dragon's Chopped Steak
    "530715008": "510715008",  # White Dragon's Beef Wellington
    "530715011": "510715011",  # White Dragon's Seafood Pasta
    "530715025": "510715025",  # Dark Dragon's Chopped Steak
    "530715026": "510715026",  # Dark Dragon's Beef Wellington
    "530715029": "510715029",  # Dark Dragon's Seafood Pasta
    "531351001": "511351001",  # Lesser Abyssal Manastone
    "531360001": "511360001",  # Lesser Manastone
    "531360003": "511360003",  # Intermediate Manastone
    "533551001": "513551001",  # Lesser Abyssal Soulstone
    "533560001": "513560001",  # Lesser Soulstone
    "533560003": "513560003",  # Intermediate Soulstone
    "630511013": "610511013",  # Wrathful Mind
    "630511014": "610511014",  # Wrathful Will
    "630511015": "610511015",  # Wrathful Ego
    "630512002": "610512002",  # Soft Balaur Meat
    "630530001": "610530001",  # Refining Stone
    "630530002": "610530005",  # Expert's Refining Stone
    "630530003": "610530008",  # Artisan's Refining Stone
    "630530004": "610530010",  # Artisan's Ultimate Refining Stone
    "630530005": "610530011",  # Raw Leather
    "630530006": "610530014",  # Spiritstone
    "630531001": "610531001",  # Fresh Raw Meat
    "630531002": "610531002",  # Fresh Fruit
    "630610001": "610610013",  # Odyle
    "630610002": "610610014",  # Fine Odyle
    "630610003": "610610015",  # Pure Odyle
    "630610004": "610610016",  # Radiant Odyle
    "630610006": "610610016",  # Radiant Odyle
    "630620001": "610620013",  # Orichalcum Ore
    "630620002": "610620014",  # Fine Orichalcum Ore
    "630620003": "610620015",  # Pure Orichalcum Ore
    "630620004": "610620016",  # Radiant Orichalcum Ore
    "630650001": "610650011",  # Yggdrasil Log
    "630650002": "610650012",  # Asvata Log
    "630650003": "610650013",  # Fine Yggdrasil Log
    "630650004": "610650014",  # Fine Asvata Log
    "630650005": "610650015",  # Pure Yggdrasil Log
    "630650006": "610650016",  # Pure Asvata Log
    "630650007": "610650017",  # Radiant Yggdrasil Log
    "630650008": "610650018",  # Radiant Asvata Log
    "630660001": "610660025",  # Sapphire Gemstone
    "630660002": "610660026",  # Diamond Gemstone
    "630660003": "610660027",  # Ruby Gemstone
    "630660004": "610660028",  # Fine Sapphire Gemstone
    "630660005": "610660029",  # Fine Diamond Gemstone
    "630660006": "610660030",  # Fine Ruby Gemstone
    "630660007": "610660031",  # Pure Sapphire Gemstone
    "630660008": "610660032",  # Pure Diamond Gemstone
    "630660009": "610660033",  # Pure Ruby Gemstone
    "630660010": "610660034",  # Radiant Sapphire Gemstone
    "630660011": "610660035",  # Radiant Diamond Gemstone
    "630660012": "610660036",  # Radiant Ruby Gemstone
    "630670001": "610670041",  # Aria
    "630670002": "610670042",  # Targena
    "630670003": "610670043",  # Azpha
    "630670004": "610670044",  # Calendula
    "630670005": "610670045",  # Fresh Aria
    "630670006": "610670046",  # Fresh Targena
    "630670007": "610670047",  # Fresh Azpha
    "630670008": "610670048",  # Fresh Calendula
    "630680001": "610680043",  # Coriolus
    "630680002": "610680044",  # Kukuru
    "630680003": "610680045",  # Mela
    "630680004": "610680047",  # Inina
    "630680005": "610680048",  # Cypri
    "630680006": "610680049",  # Morfa
    "630680007": "610680050",  # Ohkra
    "630680008": "610680051",  # Raydam
    "630680009": "610680053",  # Conide
    "630680010": "610680054",  # Pujery
    "630710001": "610710001",  # Orichalcum Ingot
    "630710002": "610710006",  # Fine Thick Balaur Horn
    "630710003": "610710007",  # Fine Hard Balaur Horn
    "630710004": "610710008",  # Fine Durable Balaur Horn
    "630710005": "610710009",  # Tanned Thick Balaur Leather
    "630710006": "610710010",  # Tanned Hard Balaur Leather
    "630710007": "610710011",  # Tanned Durable Balaur Leather
    "630720001": "610720011",  # Strong Leather
    "630730001": "610730016",  # Sapphire Decoration
    "630730002": "610730020",  # Diamond Decoration
    "630730003": "610730021",  # Ruby Decoration
    "630730004": "610730006",  # Yggdrasil Wood
    "630730005": "610730011",  # Asvata Wood
    "630730006": "610730022",  # Enhanced Thick Balaur Scale
    "630730007": "610730023",  # Enhanced Hard Balaur Scale
    "630730008": "610730024",  # Enhanced Durable Balaur Scale
    "630740001": "610740001",  # Spiritstone Powder
    "630740006": "610740008",  # Sapphire Powder
    "630740007": "610740009",  # Diamond Powder
    "630740008": "610740010",  # Ruby Powder
    "630740013": "610740015",  # Magic Crystal
}


def _npc_keys() -> set[str]:
    steps = [s for c in CHAINS for s in c["steps"]]
    sources = SINGLES + steps + [s["succession"] for s in steps if "succession" in s]
    return {m[0] for s in sources for m in s["materials"] if is_npc_item(m[1])}


# Everything a craft can use that the market never lists.
UNTRADABLE: frozenset[str] = frozenset(TRADABLE) | _npc_keys()


def merge(owned: dict[str, int]) -> dict[str, int]:
    """Counts per material, each bound item added to its tradable twin."""
    out: dict[str, int] = {}
    for key, count in owned.items():
        key = TRADABLE.get(key, key)
        out[key] = out.get(key, 0) + count
    return out
