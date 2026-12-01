"""Crafting-material conversions.

Two rules (from the game):
- Odyle morphs 1:1 into any crafting material of the same grade (ore, log, gemstone).
- Every crafting material, Odyle included, breaks down into DOWNGRADE_YIELD of the same material one
  grade lower; repeated, one Radiant gives 3 Pure, 9 Fine or 27 base.

So the only way up is buying: a material can come from itself or anything at its grade or above that
reaches it, and the yield is DOWNGRADE_YIELD ** (grades stepped down).
"""
from __future__ import annotations

GRADES = ("", "Fine", "Pure", "Radiant")       # lowest first
DOWNGRADE_YIELD = 3
ODYLE = "odyle"

# One key per grade, lowest first.
FAMILIES: dict[str, tuple[str, str, str, str]] = {
    ODYLE: ("610610013", "610610014", "610610015", "610610016"),
    "ore": ("610620013", "610620014", "610620015", "610620016"),
    "yggdrasil": ("610650011", "610650013", "610650015", "610650017"),
    "asvata": ("610650012", "610650014", "610650016", "610650018"),
    "sapphire": ("610660025", "610660028", "610660031", "610660034"),
    "diamond": ("610660026", "610660029", "610660032", "610660035"),
    "ruby": ("610660027", "610660030", "610660033", "610660036"),
}
PLACE = {key: (family, grade) for family, keys in FAMILIES.items() for grade, key in enumerate(keys)}


def is_material(key: str) -> bool:
    return key in PLACE


def sources(key: str) -> list[tuple[str, int]]:
    """Everything that can be turned into ``key`` (itself left out), with units of ``key`` per source unit."""
    if key not in PLACE:
        return []
    family, grade = PLACE[key]
    out = []
    for g in range(grade, len(GRADES)):
        y = DOWNGRADE_YIELD ** (g - grade)
        if g > grade:
            out.append((FAMILIES[family][g], y))
        if family != ODYLE:
            out.append((FAMILIES[ODYLE][g], y))
    return out


def outputs(key: str) -> list[tuple[str, int]]:
    """Everything ``key`` can be turned into (itself left out), with units per ``key``."""
    if key not in PLACE:
        return []
    family, grade = PLACE[key]
    targets = FAMILIES if family == ODYLE else {family: FAMILIES[family]}
    return [(keys[g], DOWNGRADE_YIELD ** (grade - g))
            for g in range(grade, -1, -1) for keys in targets.values() if keys[g] != key]
