#!/usr/bin/env python3
"""Fetch Spire Codex public API data and cache JSON under docs/data/.

Main branch only (PATCH_VERSION). Excludes beta-only content (Fool, Blitz, Dread).
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "docs" / "data"
CHAR_DIR = DATA_DIR / "characters"

API = "https://spire-codex.com"
CDN = "https://cdn.spire-codex.com"
UA = "sts2-guides/1.0 (+https://github.com/dweeb11/sts2-guides; data refresh)"

PATCH_VERSION = "v0.111.1"
MAIN_CHARACTERS = ("ironclad", "silent", "regent", "necrobinder", "defect")
BETA_CHARACTERS = frozenset({"fool"})
BETA_MODES = frozenset({"blitz", "dread"})

MIN_LIFT_N = 80
MIN_RELIC_N = 40
TOP_N = 12
TRAP_N = 8
ARCH_N = 4
UPGRADE_N = 10
ANCIENT_N = 8
ACT_N = 8


def abs_url(path: str | None) -> str | None:
    if not path:
        return None
    if path.startswith("http://") or path.startswith("https://"):
        return path
    if path.startswith("/"):
        return API + path
    return f"{API}/{path}"


def get_json(path: str, params: dict | None = None, retries: int = 4):
    query = urllib.parse.urlencode({k: v for k, v in (params or {}).items() if v is not None})
    url = f"{API}{path}"
    if query:
        url = f"{url}?{query}"
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=90) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as err:
            last_err = err
            if err.code in {429, 500, 502, 503, 504} and attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue
            body = err.read().decode("utf-8", "replace")[:400]
            raise RuntimeError(f"HTTP {err.code} for {url}: {body}") from err
        except Exception as err:  # noqa: BLE001 - network retry boundary
            last_err = err
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue
            raise
    raise RuntimeError(f"Failed {url}: {last_err}")


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def slim_card(card: dict) -> dict:
    return {
        "id": card["id"],
        "name": card["name"],
        "description": card.get("description") or "",
        "cost": card.get("cost"),
        "type": card.get("type"),
        "rarity": card.get("rarity"),
        "rarity_key": card.get("rarity_key"),
        "color": card.get("color"),
        "upgrade_description": card.get("upgrade_description"),
        "image_url": abs_url(card.get("image_url")),
        "image_url_card": card.get("image_url_card")
        or (f"{CDN}/cards-full/stable/{card['id'].lower()}.webp"),
        "image_url_card_upg": card.get("image_url_card_upg"),
        "codex_url": f"{API}/cards/{card['id'].lower().replace('_', '-')}",
    }


def slim_relic(relic: dict) -> dict:
    return {
        "id": relic["id"],
        "name": relic["name"],
        "description": relic.get("description") or "",
        "rarity": relic.get("rarity"),
        "rarity_key": relic.get("rarity_key"),
        "pool": relic.get("pool"),
        "image_url": abs_url(relic.get("image_url")),
        "codex_url": f"{API}/relics/{relic['id'].lower().replace('_', '-')}",
    }


def slim_character(char: dict) -> dict:
    slug = char["id"].lower()
    starter = (char.get("starting_relics") or [None])[0]
    return {
        "id": char["id"],
        "slug": slug,
        "name": char["name"],
        "description": (char.get("description") or "").replace("\n", " ").strip(),
        "starting_hp": char.get("starting_hp"),
        "starting_gold": char.get("starting_gold"),
        "max_energy": char.get("max_energy"),
        "starting_deck": char.get("starting_deck") or [],
        "starting_relics": char.get("starting_relics") or [],
        "starting_relic": starter,
        "color": char.get("color"),
        "image_url": abs_url(char.get("image_url")),
        "combat_image_url": f"{CDN}/characters/combat_{slug}.webp",
        "icon_url": f"{CDN}/characters/character_icon_{slug}.webp",
        "codex_url": f"{API}/characters/{slug}",
    }


def merge_metric(row: dict, entity: dict) -> dict:
    out = dict(entity)
    out.update(
        {
            "lift": row.get("lift"),
            "lift_n": row.get("lift_n"),
            "win_rate": row.get("win_rate"),
            "pick_rate": row.get("pick_rate"),
            "hold_rate": row.get("hold_rate"),
            "score": row.get("score"),
            "tier": row.get("tier"),
            "elo": row.get("elo"),
            "picks": row.get("picks"),
            "wins": row.get("wins"),
            "pick_rate_by_act": row.get("pick_rate_by_act"),
        }
    )
    return out


def filter_rows(rows: list, allowed_ids: set[str], min_n: int) -> list[dict]:
    out = []
    for row in rows:
        if row.get("id") not in allowed_ids:
            continue
        if row.get("lift") is None:
            continue
        if (row.get("lift_n") or 0) < min_n:
            continue
        out.append(row)
    return out


def act_priorities(rows: list[dict], cards_by_id: dict, act_index: int, limit: int) -> list[dict]:
    scored = []
    for row in rows:
        acts = row.get("pick_rate_by_act") or []
        if act_index >= len(acts) or acts[act_index] is None:
            continue
        if (row.get("lift") or 0) <= 0:
            continue
        card = cards_by_id.get(row["id"])
        if not card:
            continue
        scored.append((acts[act_index], merge_metric(row, card)))
    scored.sort(key=lambda item: (-item[0], -(item[1].get("lift") or 0)))
    return [item[1] for item in scored[:limit]]


def archetype_slice(raw_list: list, version: str, limit: int) -> list[dict]:
    items = []
    for arch in raw_list:
        hist = next((h for h in (arch.get("history") or []) if h.get("version") == version), None)
        share = (hist or {}).get("share", arch.get("share"))
        win_rate = (hist or {}).get("win_rate", arch.get("win_rate"))
        # Spire Codex sometimes returns near-zero WR for some clusters; keep share either way.
        show_wr = win_rate if isinstance(win_rate, (int, float)) and win_rate >= 1.0 else None
        items.append(
            {
                "name": arch.get("name"),
                "share": share,
                "win_rate": show_wr,
                "size": arch.get("size"),
                "defining_cards": arch.get("defining_cards") or [],
                "defining_relics": arch.get("defining_relics") or [],
                "cards": (arch.get("cards") or [])[:6],
            }
        )
    items.sort(key=lambda a: (-(a.get("share") or 0), a.get("name") or ""))
    return items[:limit]


def playstyle_sentence(char: dict, starter_name: str | None) -> str:
    name = char["name"]
    hp = char["starting_hp"]
    relic = starter_name or (char.get("starting_relic") or "its starting relic")
    desc = char["description"]
    # Keep one short literal sentence grounded in API fields.
    first = desc.split(".")[0].strip()
    if first and len(first) < 120:
        return f"{first}. Starts at {hp} HP with {relic}."
    return f"{name} starts at {hp} HP with {relic}."


def build_character_bundle(
    char: dict,
    cards: list[dict],
    relics: list[dict],
    card_metrics: dict,
    relic_metrics: dict,
    upgrades: dict,
    archetypes_raw: dict,
    community_by_char: dict,
) -> dict:
    slug = char["slug"]
    color = slug
    color_card_ids = {c["id"] for c in cards if c.get("color") == color}
    cards_by_id = {c["id"]: slim_card(c) for c in cards}
    relics_by_id = {r["id"]: slim_relic(r) for r in relics}

    c_rows = filter_rows(card_metrics.get("rows") or [], color_card_ids, MIN_LIFT_N)
    top_lift = [
        merge_metric(r, cards_by_id[r["id"]])
        for r in sorted(c_rows, key=lambda r: (-(r.get("lift") or 0), -(r.get("win_rate") or 0)))[:TOP_N]
    ]
    top_wr = [
        merge_metric(r, cards_by_id[r["id"]])
        for r in sorted(c_rows, key=lambda r: (-(r.get("win_rate") or 0), -(r.get("lift") or 0)))[:TOP_N]
    ]
    traps = [
        merge_metric(r, cards_by_id[r["id"]])
        for r in sorted(
            [r for r in c_rows if (r.get("pick_rate") or 0) >= 15],
            key=lambda r: ((r.get("lift") or 0), -(r.get("pick_rate") or 0)),
        )[:TRAP_N]
    ]

    r_rows = filter_rows(relic_metrics.get("rows") or [], set(relics_by_id), MIN_RELIC_N)
    key_relics = [
        merge_metric(r, relics_by_id[r["id"]])
        for r in sorted(r_rows, key=lambda r: (-(r.get("lift") or 0), -(r.get("win_rate") or 0)))[:TOP_N]
        if relics_by_id[r["id"]].get("rarity_key") not in {"Starter"}
    ]
    ancient_ids = {r["id"] for r in relics if r.get("rarity_key") == "Ancient"}
    boss_relics = [
        merge_metric(r, relics_by_id[r["id"]])
        for r in sorted(
            [row for row in r_rows if row["id"] in ancient_ids],
            key=lambda r: (-(r.get("lift") or 0), -(r.get("win_rate") or 0)),
        )[:ANCIENT_N]
    ]

    upgrade_rows = upgrades.get("rows") or []
    upgrade_priorities = []
    for row in sorted(upgrade_rows, key=lambda r: (-(r.get("elo") or 0), -(r.get("win_rate") or 0))):
        if row.get("id") not in color_card_ids:
            continue
        item = dict(cards_by_id[row["id"]])
        item.update(
            {
                "elo": row.get("elo"),
                "win_rate": row.get("win_rate"),
                "picks": row.get("picks"),
                "wins": row.get("wins"),
            }
        )
        upgrade_priorities.append(item)
        if len(upgrade_priorities) >= UPGRADE_N:
            break

    arch_key = char["id"].upper()
    arches = archetype_slice(archetypes_raw.get("characters", {}).get(arch_key) or [], PATCH_VERSION, ARCH_N)

    starter_id = None
    for raw in char.get("starting_relics") or []:
        # API starting_relics are CamelCase names; match relic ids.
        guess = "".join(ch if ch.isalnum() else "_" for ch in raw).upper()
        if guess in relics_by_id:
            starter_id = guess
            break
        # Common pattern: BurningBlood -> BURNING_BLOOD
        spaced = []
        for i, ch in enumerate(raw):
            if ch.isupper() and i and raw[i - 1].islower():
                spaced.append("_")
            spaced.append(ch.upper())
        guess2 = "".join(spaced)
        if guess2 in relics_by_id:
            starter_id = guess2
            break
    starter_name = relics_by_id[starter_id]["name"] if starter_id in relics_by_id else (char.get("starting_relics") or [None])[0]

    community = community_by_char.get(slug) or {}

    return {
        "character": {
            **char,
            "starting_relic_id": starter_id,
            "starting_relic_name": starter_name,
            "overview": playstyle_sentence(char, starter_name),
            "community_win_rate": community.get("win_rate"),
            "community_runs": community.get("runs"),
            "community_share": community.get("share"),
        },
        "metrics_meta": {
            "bracket": card_metrics.get("bracket"),
            "baseline_win_rate": card_metrics.get("baseline_win_rate"),
            "character_runs": card_metrics.get("character_runs"),
            "character_wins": card_metrics.get("character_wins"),
            "data_through": card_metrics.get("data_through"),
            "total_runs": card_metrics.get("total_runs"),
        },
        "archetypes": arches,
        "top_cards_by_lift": top_lift,
        "top_cards_by_win_rate": top_wr,
        "trap_cards": traps,
        "act_priorities": {
            "act1": act_priorities(c_rows, cards_by_id, 0, ACT_N),
            "act2": act_priorities(c_rows, cards_by_id, 1, ACT_N),
            "act3": act_priorities(c_rows, cards_by_id, 2, ACT_N),
        },
        "key_relics": key_relics,
        "boss_relics": boss_relics,
        "upgrade_priorities": upgrade_priorities,
    }


def main() -> int:
    print(f"Refreshing Spire Codex data for {PATCH_VERSION} (main branch characters only)")
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CHAR_DIR.mkdir(parents=True, exist_ok=True)

    characters_raw = get_json("/api/characters")
    cards_raw = get_json("/api/cards")
    relics_raw = get_json("/api/relics")
    community = get_json("/api/runs/community-stats")
    chart = get_json(
        "/api/charts/winrate-by-ascension",
        {"split": "character", "build_id": PATCH_VERSION},
    )
    archetypes = get_json("/api/runs/archetypes")
    beta = get_json("/api/beta/version")
    versions = get_json("/api/runs/versions")

    characters = []
    for raw in characters_raw:
        slug = raw["id"].lower()
        if slug in BETA_CHARACTERS:
            continue
        if slug not in MAIN_CHARACTERS:
            continue
        characters.append(slim_character(raw))
    characters.sort(key=lambda c: MAIN_CHARACTERS.index(c["slug"]))

    # Drop Fool / beta color cards if they ever appear in the main cards feed.
    cards = [
        c
        for c in cards_raw
        if (c.get("color") or "").lower() not in BETA_CHARACTERS
        and "fool" not in (c.get("id") or "").lower()
    ]
    relics = relics_raw

    community_chars = [
        row
        for row in (community.get("by_character") or [])
        if (row.get("id") or "").lower() in MAIN_CHARACTERS
    ]
    community_by_char = {row["id"].lower(): row for row in community_chars}

    # Keep chart series for main characters + ALL only.
    series = [
        s
        for s in (chart.get("series") or [])
        if (s.get("id") or "").lower() in {"all", *MAIN_CHARACTERS}
    ]

    write_json(
        DATA_DIR / "meta.json",
        {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "patch": PATCH_VERSION,
            "patch_label": f"{PATCH_VERSION} main branch (Major Update #3)",
            "source": API,
            "openapi": f"{API}/openapi.json",
            "endpoints": [
                "/api/characters",
                "/api/cards",
                "/api/relics",
                "/api/runs/community-stats",
                "/api/runs/metrics/cards",
                "/api/runs/metrics/relics",
                "/api/runs/metrics/upgrades",
                "/api/runs/archetypes",
                "/api/charts/winrate-by-ascension",
                "/api/beta/version",
                "/api/runs/versions",
            ],
            "excluded": {
                "characters": sorted(BETA_CHARACTERS),
                "modes": sorted(BETA_MODES),
                "note": "Beta-only until they reach the main branch.",
            },
            "beta_version": beta.get("beta_version"),
            "stat_versions": versions.get("stat_versions"),
            "main_characters": list(MAIN_CHARACTERS),
        },
    )
    write_json(DATA_DIR / "characters.json", characters)
    write_json(DATA_DIR / "cards.json", [slim_card(c) for c in cards])
    write_json(DATA_DIR / "relics.json", [slim_relic(r) for r in relics])
    write_json(
        DATA_DIR / "community_stats.json",
        {
            "total_runs": community.get("total_runs"),
            "total_wins": community.get("total_wins"),
            "win_rate": community.get("win_rate"),
            "by_ascension": community.get("by_ascension"),
            "by_character": community_chars,
        },
    )
    write_json(
        DATA_DIR / "winrate_by_ascension.json",
        {
            "chart": chart.get("chart"),
            "label": chart.get("label"),
            "axis": chart.get("axis"),
            "desc": chart.get("desc"),
            "params": chart.get("params"),
            "total_runs": chart.get("total_runs"),
            "series": series,
        },
    )

    cardmap = {}
    for c in cards:
        slim = slim_card(c)
        cardmap[slim["name"]] = {
            "id": slim["id"],
            "uri": slim["codex_url"],
            "normal": slim["image_url_card"],
            "thumb": slim["image_url"],
            "color": slim["color"],
        }
    write_json(DATA_DIR / "cardmap.json", cardmap)

    for char in characters:
        slug = char["slug"]
        print(f"  metrics for {slug}...")
        card_metrics = get_json(
            "/api/runs/metrics/cards",
            {"character": slug, "bracket": PATCH_VERSION},
        )
        relic_metrics = get_json(
            "/api/runs/metrics/relics",
            {"character": slug, "bracket": PATCH_VERSION},
        )
        # Upgrade metrics reject version brackets; use A10 community smiths.
        upgrades = get_json(
            "/api/runs/metrics/upgrades",
            {"character": slug, "bracket": "a10"},
        )
        bundle = build_character_bundle(
            char,
            cards,
            relics,
            card_metrics,
            relic_metrics,
            upgrades,
            archetypes,
            community_by_char,
        )
        write_json(CHAR_DIR / f"{slug}.json", bundle)
        time.sleep(0.15)

    print(f"Wrote data under {DATA_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
