"""Fill in item names, grades, categories and icons from NCSOFT's public item data.

Plain GET requests to NC's public website API, one item at a time, slowly. It never
touches the game or the game account.

NC's API only serves the Taiwan version of the game, whose item levels and stats differ
from Global (Star Dragon Lord Ring: 70 there, 62 on Global). A tooltip therefore takes
those from aion2.app, which publishes the Global values, or leaves them out.

    python -m aion2market.iteminfo           # look up every item seen so far
"""
from __future__ import annotations

import argparse
import html
import http.client
import json
import re
import time
import urllib.parse
import urllib.request

from .store import Store, item_detail

API = "https://tw.ncsoft.com/aion2/api/gameconst/item"
GLOBAL_PAGE = "https://aion2.app/db/items/{key}"
DELAY = 0.5                      # seconds between requests
RETRY_UNKNOWN_AFTER = 6 * 3600   # look again at keys the API didn't know (added later, or a bad answer)
TOOLTIP_TIMEOUT = 5.0            # a tooltip waits for this lookup, so it gives up sooner than the background one
TOOLTIP_RETRY_AFTER = 600.0      # a key whose tooltip lookup failed isn't asked again on every hover
_tooltip_failed: dict[str, float] = {}       # item_key -> when its on-demand lookup failed or found nothing
_global_failed: dict[str, float] = {}        # the same for the lookup of the Global values
# What differs between the Taiwan and Global versions; never shown from NC's (Taiwan) data.
GLOBAL_FIELDS = ("item_level", "equip_level", "max_enchant", "max_exceed", "manastone_slots", "godstone_slots",
                 "main_stats", "sub_stats", "sub_stat_count")


def fetch(item_key: str, lang: str = "en", timeout: float = 15) -> dict | None:
    """Official data for one item, or None if the API doesn't know it (it answers with id 0)."""
    query = urllib.parse.urlencode({"id": item_key, "enchantLevel": 0, "lang": lang})
    req = urllib.request.Request(f"{API}?{query}", headers={"User-Agent": "aion2market (item names)",
                                                           "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if str(data.get("id")) != item_key or not data.get("name"):
        return None
    return data


def _page_stats(section: str) -> list[dict]:
    """The name/value rows of one section; a range ("5–13") becomes min and value."""
    out = []
    for name, value in re.findall(r'<div class="flex items-baseline justify-between[^"]*"><span[^>]*>([^<]+)</span>'
                                  r'<span[^>]*>([^<]+)</span></div>', section):
        low, dash, high = html.unescape(value).strip().partition("–")
        out.append({"name": html.unescape(name).strip(), "value": high if dash else low, "min": low if dash else None})
    return out


def parse_global(page: str) -> dict | None:
    """The GLOBAL_FIELDS of an aion2.app item page, or None if it shows no item level."""
    page = re.sub(r"<!--.*?-->", "", page, flags=re.S)
    sections = re.findall(r"<section.*?</section>", page, re.S)

    def section(title: str) -> str:
        return next((s for s in sections if re.search(rf"<h2[^>]*>{title}</h2>", s)), "")

    def number(pattern: str, text: str) -> int | None:
        m = re.search(pattern, text)
        return int(m.group(1)) or None if m else None

    details = {s["name"]: s["value"] for s in _page_stats(section("Details"))}
    if not details.get("Item Level", "").isdigit():
        return None
    required = details.get("Required Level", "")
    enchanting, random, sockets = section("Enchanting"), section("Random Effects"), section("Sockets")
    steps, exceed = number(r'<input[^>]* max="(\d+)"', enchanting), number(r"<span>Exceed (\d+)</span>", enchanting)
    return {
        "item_level": int(details["Item Level"]),
        "equip_level": int(required) if required.isdigit() and int(required) > 1 else None,
        "max_enchant": steps - (exceed or 0) if steps else None,          # the slider runs through the exceed steps
        "max_exceed": exceed,
        "manastone_slots": number(r"Manastone Slots: *<[^>]*>(\d+)<", sockets),
        "godstone_slots": number(r"Theostone Slot: *<[^>]*>(\d+)<", sockets),
        "main_stats": next((_page_stats(s) for s in sections if "<h2" not in s), []),
        "sub_stats": _page_stats(random),
        "sub_stat_count": number(r"Random stats on Soul Binding: <b[^>]*>up to (\d+)<", random),
    }


def fetch_global(item_key: str, timeout: float = 15) -> dict | None:
    """The Global version's values of one item, or None if aion2.app doesn't have them."""
    req = urllib.request.Request(GLOBAL_PAGE.format(key=item_key), headers={"User-Agent": "aion2market (item info)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return parse_global(resp.read().decode("utf-8"))


def _with_global_values(store: Store, item_key: str, detail: dict, fetcher, now: float) -> tuple[dict, bool]:
    """``detail`` with the Global version's values, looked up once and then stored. Until that works they
    are blank: a missing level is better than another version's. Also returns whether the detail is complete."""
    if detail.get("version") == "global" or not (detail["item_level"] or detail["main_stats"] or detail["sub_stats"]):
        return detail, True
    failed = _global_failed.get(item_key)
    if failed is None or now - failed >= TOOLTIP_RETRY_AFTER:
        try:
            values = fetcher(item_key) if fetcher else fetch_global(item_key, timeout=TOOLTIP_TIMEOUT)
        except (OSError, ValueError, http.client.HTTPException):
            values = None
        if values:
            _global_failed.pop(item_key, None)
            detail = {**detail, **values, "version": "global"}
            store.set_item_detail(item_key, detail)
            return detail, True
        _global_failed[item_key] = now
    blank = item_detail({})
    return {**detail, **{k: blank[k] for k in GLOBAL_FIELDS}}, False


def fill_missing(store: Store, delay: float = DELAY, limit: int | None = None, progress=None,
                 fetcher=fetch, stop=lambda: False) -> tuple[int, int, int]:
    """Look up items without official data. Returns (found, unknown, errors)."""
    keys = store.keys_missing_info(time.time() - RETRY_UNKNOWN_AFTER)[:limit]
    found = unknown = errors = 0
    last_error = None
    for i, key in enumerate(keys):
        if stop():
            break
        try:
            info = fetcher(key)
        except (OSError, ValueError, http.client.HTTPException) as e:
            errors += 1
            last_error = f"{type(e).__name__}: {e}"
            if progress:
                progress(i + 1, len(keys), key, f"hata: {e}")
            if errors >= 5 and found + unknown == 0:
                break                 # source unreachable; try again later
            continue
        finally:
            if i + 1 < len(keys):
                time.sleep(delay)
        store.set_item_info(key, info, time.time())
        if info:
            found += 1
        else:
            unknown += 1
        if progress:
            progress(i + 1, len(keys), key, info["name"] if info else "(resmi veride yok)")
    if found or unknown:          # the source answered: a few failed keys are not worth showing
        store.set_meta("iteminfo.last_ok", str(time.time()))
        store.db.execute("DELETE FROM meta WHERE key = 'iteminfo.last_error'")
        store.db.commit()
    elif last_error:
        store.set_meta("iteminfo.last_error", last_error[:200])
    return found, unknown, errors


def tooltip(store: Store, item_key: str, fetcher=None, now: float | None = None,
            global_fetcher=None) -> dict:
    """Everything known about one item, for its tooltip. Items stored before details were kept (or never
    looked up) are fetched once, with a short timeout; ``"detail": False`` means that didn't work (or
    not yet for the Global values) and only some fields are known. ``fetcher`` and ``global_fetcher``
    are ``fetch`` and ``fetch_global`` with the short timeout unless given."""
    now = time.time() if now is None else now
    info = store.item_info_for(item_key)
    failed = _tooltip_failed.get(item_key)
    if not (info and info["detail"]) and (failed is None or now - failed >= TOOLTIP_RETRY_AFTER):
        try:
            data = fetcher(item_key) if fetcher else fetch(item_key, timeout=TOOLTIP_TIMEOUT)
        except (OSError, ValueError, http.client.HTTPException):
            data = None
        if not data:
            # Nothing is written: a failed lookup must not turn a known item into an unknown one.
            _tooltip_failed[item_key] = now
        else:
            _tooltip_failed.pop(item_key, None)
            if info and info["source"] == "nc":
                store.set_item_detail(item_key, item_detail(data))
            else:
                store.set_item_info(item_key, data, now)
            info = store.item_info_for(item_key)
    info = info or {}
    detail = info.get("detail")
    complete = bool(detail)
    if detail:
        detail, complete = _with_global_values(store, item_key, detail, global_fetcher, now)
    shown = {k: v for k, v in (detail or item_detail({})).items() if k != "version"}
    return {"item_key": item_key, "name": store.name(item_key), "official_name": info.get("name"),
            "grade_name": info.get("grade_name"), "category": info.get("category"), "type": info.get("type"),
            "icon": info.get("icon"), "detail": complete, **shown}


def main(argv: list[str] | None = None) -> int:
    from .service import DEFAULT_DB

    ap = argparse.ArgumentParser(description="Item adlarını NCSOFT'un resmi item verisinden doldurur.")
    ap.add_argument("--db", default=str(DEFAULT_DB))
    ap.add_argument("--limit", type=int, help="en fazla bu kadar item sorgula")
    args = ap.parse_args(argv)
    store = Store(args.db)
    try:
        def show(i, n, key, what):
            print(f"[{i}/{n}] {key}  {what}", flush=True)
        found, unknown, errors = fill_missing(store, limit=args.limit, progress=show)
        print(f"Bitti: {found} ad bulundu, {unknown} item resmi veride yok, {errors} hata.")
    finally:
        store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
