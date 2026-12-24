#!/usr/bin/env python3
"""Fetch multi-source STS2 stats and cache JSON under docs/data/.

Sources:
  - Spire Codex public API (All Ascensions + Ascension 10 brackets)
  - STS2.fun server-rendered HTML (Causal / Win% / per-Ascension pick buckets)
  - Untapped.gg hydrated pages via Playwright (Ascension 7 to 10 Run Impact)

Main branch only (PATCH_VERSION). Excludes beta-only content (Fool, Blitz, Dread).
"""

from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

import consensus as consensus_lib  # noqa: E402
import sts2fun as sts2fun_lib  # noqa: E402

DATA_DIR = ROOT / "docs" / "data"
CHAR_DIR = DATA_DIR / "characters"
SOURCE_DIR = DATA_DIR / "sources"

API = "https://spire-codex.com"
CDN = "https://cdn.spire-codex.com"
STS2FUN = "https://sts2.fun"
UA = "sts2-guides/1.1 (+https://github.com/dweeb11/sts2-guides; data refresh)"

PATCH_VERSION = "v0.111.1"
MAIN_CHARACTERS = ("ironclad", "silent", "regent", "necrobinder", "defect")
BETA_CHARACTERS = frozenset({"fool"})
BETA_MODES = frozenset({"blitz", "dread"})

# Spire Codex metrics brackets used for Ascension breakdown.
# Cards/relics: version brackets work. Upgrades: version parts are a 400.
# Mode `standard` excludes Blitz and Dread. Ascension key `a10` is the only
# Ascension-specific metrics bracket (no A0-A9 card/relic keys).
ASCENSION_VIEWS = (
    {
        "id": "all_asc",
        "label": "All Ascensions",
        "short_label": "All Ascensions",
        "button_label": "All Ascensions (A0 to A10)",
        "card_bracket": f"standard:{PATCH_VERSION}",
        "relic_bracket": f"standard:{PATCH_VERSION}",
        "upgrade_bracket": "standard",
        "scope_summary": (
            f"Standard mode, Ascensions A0 to A10, patch {PATCH_VERSION}. "
            "Upgrade smith metrics use the same Ascension and mode scope across all builds "
            "(Spire Codex rejects version parts on upgrade brackets)."
        ),
    },
    {
        "id": "a10",
        "label": "Ascension 10",
        "short_label": "A10",
        "button_label": "Ascension 10",
        "card_bracket": "standard:a10",
        "relic_bracket": "standard:a10",
        "upgrade_bracket": "standard:a10",
        "scope_summary": (
            "Standard mode, Ascension 10 only, across all builds. "
            "Spire Codex exposes A10 as its only Ascension metrics key "
            "(no A0 through A9 card or relic brackets)."
        ),
    },
)
DEFAULT_VIEW_ID = "all_asc"

# Plain climbing notes grounded in each /api/ascensions modifier.
# These are pathing / economy / drafting adjustments only. No card or relic stats.
CLIMBING_NOTES = {
    1: (
        "Elites spawn more often. Path for fights you can win cleanly, keep early block and damage online, "
        "and leave HP for the denser Elite schedule."
    ),
    2: (
        "Ancients heal only 80% of missing HP. Treat boss and Ancient floors as smaller recoveries. "
        "Use rest sites and safer pathing when you are already low."
    ),
    3: (
        "Gold drops fall by 25%. Spend on deck fixes first. Do not plan around late shop spikes, "
        "and value gold relics and efficient removes more than luxury buys."
    ),
    4: (
        "You start with one fewer potion slot. Keep only potions that cover a real fight. "
        "Do not hold weak potions that block a better combat save."
    ),
    5: (
        "You start Cursed with Ascender's Bane. Draft early answers for the curse, "
        "or bank gold for a remove when the deck cannot absorb the dead draw."
    ),
    6: (
        "Merchant card removes cost more. Be stricter about what enters the deck. "
        "Prefer cards that stay useful later so you need fewer paid removes."
    ),
    7: (
        "Rare and upgraded cards appear less often. Lean on commons and uncommons that scale, "
        "and upgrade your own key cards at smiths instead of waiting for upgraded rewards."
    ),
    8: (
        "Enemies are harder to kill. Prefer efficient damage, focus fire, and plans that shorten fights "
        "before chip damage stacks up."
    ),
    9: (
        "Enemy attacks hit harder. Front-loaded block and HP buffers matter more than slow setups "
        "that need several turns to come online."
    ),
    10: (
        "Act 3 ends with two bosses. Build for a second hard fight: conserve potions through the first boss, "
        "and keep block, exhaust, and damage plans intact for the double finish."
    ),
}

BBCODE_RE = re.compile(r"\[/?[a-zA-Z]+\]")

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


def get_text(url: str, retries: int = 4) -> str:
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
            with urllib.request.urlopen(req, timeout=120) as resp:
                return resp.read().decode("utf-8", "replace")
        except Exception as err:  # noqa: BLE001
            last_err = err
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue
            raise
    raise RuntimeError(f"Failed {url}: {last_err}")


def scrub_dashes(value):
    """Replace em/en dashes in strings so docs/ stays dash-punctuation free."""
    if isinstance(value, str):
        return (
            value.replace("\u2014", " - ")
            .replace("\u2013", " - ")
            .replace("&mdash;", " - ")
            .replace("&ndash;", " - ")
        )
    if isinstance(value, list):
        return [scrub_dashes(v) for v in value]
    if isinstance(value, dict):
        return {k: scrub_dashes(v) for k, v in value.items()}
    return value


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(scrub_dashes(payload), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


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


def resolve_starter(char: dict, relics_by_id: dict) -> tuple[str | None, str | None]:
    starter_id = None
    for raw in char.get("starting_relics") or []:
        guess = "".join(ch if ch.isalnum() else "_" for ch in raw).upper()
        if guess in relics_by_id:
            starter_id = guess
            break
        spaced = []
        for i, ch in enumerate(raw):
            if ch.isupper() and i and raw[i - 1].islower():
                spaced.append("_")
            spaced.append(ch.upper())
        guess2 = "".join(spaced)
        if guess2 in relics_by_id:
            starter_id = guess2
            break
    starter_name = (
        relics_by_id[starter_id]["name"]
        if starter_id in relics_by_id
        else (char.get("starting_relics") or [None])[0]
    )
    return starter_id, starter_name


def build_view_slice(
    *,
    view: dict,
    color_card_ids: set[str],
    cards_by_id: dict,
    relics_by_id: dict,
    ancient_ids: set[str],
    card_metrics: dict,
    relic_metrics: dict,
    upgrades: dict,
) -> dict:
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

    return {
        "id": view["id"],
        "label": view["label"],
        "short_label": view["short_label"],
        "button_label": view["button_label"],
        "scope_summary": view["scope_summary"],
        "metrics_meta": {
            "card_bracket": card_metrics.get("bracket") or view["card_bracket"],
            "relic_bracket": relic_metrics.get("bracket") or view["relic_bracket"],
            "upgrade_bracket": upgrades.get("bracket") or view["upgrade_bracket"],
            "baseline_win_rate": card_metrics.get("baseline_win_rate"),
            "character_runs": card_metrics.get("character_runs"),
            "character_wins": card_metrics.get("character_wins"),
            "data_through": card_metrics.get("data_through"),
            "total_runs": card_metrics.get("total_runs"),
            "upgrade_total_smiths": upgrades.get("total_smiths"),
            "upgrade_data_through": upgrades.get("data_through"),
        },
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


def strip_bbcode(text: str | None) -> str:
    return BBCODE_RE.sub("", text or "").strip()


def build_ascensions_cache(raw_list: list, by_ascension: list | None) -> dict:
    wr_by_level = {
        int(row["ascension"]): row
        for row in (by_ascension or [])
        if row.get("ascension") is not None
    }
    levels = []
    for row in raw_list:
        level = int(row.get("level"))
        community = wr_by_level.get(level) or {}
        entry = {
            "id": row.get("id"),
            "level": level,
            "name": row.get("name") or f"Ascension {level}",
            "description": strip_bbcode(row.get("description")),
            "description_raw": row.get("description") or "",
            "climbing_note": CLIMBING_NOTES.get(level),
            "community_win_rate": community.get("win_rate"),
            "community_runs": community.get("runs"),
        }
        levels.append(entry)
    levels.sort(key=lambda item: item["level"])
    climbing = [item for item in levels if item["level"] >= 1]
    return {
        "source": f"{API}/api/ascensions",
        "scope_note": (
            "Modifier names and descriptions from Spire Codex /api/ascensions. "
            "Climbing notes are plain strategy adjustments for each modifier. "
            "Community win rates (when present) come from community-stats by_ascension "
            "across all builds and modes. Card and relic Lift / Win% / Pick% tables stay "
            "on the All Ascensions and Ascension 10 brackets only."
        ),
        "levels": levels,
        "climbing": climbing,
    }


def ascension_series_for_char(matrix: dict, slug: str) -> list[dict]:
    raw = matrix.get(slug) or {}
    out = []
    for level in range(11):
        cell = raw.get(str(level)) or raw.get(level) or {}
        if not cell:
            continue
        out.append(
            {
                "ascension": level,
                "runs": cell.get("runs"),
                "wins": cell.get("wins"),
                "win_rate": cell.get("win_rate"),
            }
        )
    return out


def build_character_bundle(
    char: dict,
    cards: list[dict],
    relics: list[dict],
    view_metrics: dict[str, dict],
    archetypes_raw: dict,
    community_by_char: dict,
    ascension_matrix: dict,
    sts2fun_cards: list[dict],
    sts2fun_relics: list[dict],
    untapped_cards: list[dict],
    untapped_relics: list[dict],
) -> dict:
    slug = char["slug"]
    color = slug
    color_card_ids = {c["id"] for c in cards if c.get("color") == color}
    cards_by_id = {c["id"]: slim_card(c) for c in cards}
    relics_by_id = {r["id"]: slim_relic(r) for r in relics}
    ancient_ids = {r["id"] for r in relics if r.get("rarity_key") == "Ancient"}

    starter_id, starter_name = resolve_starter(char, relics_by_id)
    community = community_by_char.get(slug) or {}

    views = []
    for view in ASCENSION_VIEWS:
        metrics = view_metrics[view["id"]]
        views.append(
            build_view_slice(
                view=view,
                color_card_ids=color_card_ids,
                cards_by_id=cards_by_id,
                relics_by_id=relics_by_id,
                ancient_ids=ancient_ids,
                card_metrics=metrics["cards"],
                relic_metrics=metrics["relics"],
                upgrades=metrics["upgrades"],
            )
        )

    default_view = next(v for v in views if v["id"] == DEFAULT_VIEW_ID)
    arch_key = char["id"].upper()
    arches = archetype_slice(archetypes_raw.get("characters", {}).get(arch_key) or [], PATCH_VERSION, ARCH_N)

    # Use full filtered metric rows from the default view metrics for broader matching.
    raw_default_cards = view_metrics[DEFAULT_VIEW_ID]["cards"].get("rows") or []
    codex_card_rows = []
    for row in raw_default_cards:
        if row.get("id") not in color_card_ids:
            continue
        if row.get("lift") is None:
            continue
        if (row.get("lift_n") or 0) < MIN_LIFT_N:
            continue
        item = dict(row)
        item["_bracket"] = default_view["metrics_meta"].get("card_bracket")
        codex_card_rows.append(item)

    raw_default_relics = view_metrics[DEFAULT_VIEW_ID]["relics"].get("rows") or []
    codex_relic_rows = []
    for row in raw_default_relics:
        if row.get("lift") is None:
            continue
        if (row.get("lift_n") or 0) < MIN_RELIC_N:
            continue
        codex_relic_rows.append(row)

    card_consensus = consensus_lib.build_card_consensus(
        color_card_ids=color_card_ids,
        cards_by_id=cards_by_id,
        codex_rows=codex_card_rows,
        sts2fun_cards=sts2fun_cards,
        untapped_cards=untapped_cards,
        top_n=TOP_N,
        trap_n=TRAP_N,
    )
    relic_consensus = consensus_lib.build_relic_consensus(
        relics_by_id=relics_by_id,
        codex_rows=codex_relic_rows,
        sts2fun_relics=sts2fun_relics,
        untapped_relics=untapped_relics,
        top_n=TOP_N,
    )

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
        "ascension_breakdown": {
            "default_view": DEFAULT_VIEW_ID,
            "note": (
                "Switch between All Ascensions (A0 to A10) and Ascension 10 below. "
                "Spire Codex does not publish separate A0 through A9 card or relic brackets."
            ),
            "views": views,
        },
        "consensus": {
            "cards": card_consensus,
            "relics": relic_consensus,
            "sources_note": (
                "Spire Codex brackets stay All Ascensions vs Ascension 10. "
                "STS2.fun adds Causal plus A0 to A4 / A5 to A7 / A8 to A9 / A10+ pick rates. "
                "Untapped.gg adds Ascension 7 to 10 Run Impact. "
                "Badges show exact sources present for each card or relic."
            ),
        },
        # Default view mirrored at top level for older readers and smoke tests.
        "metrics_meta": default_view["metrics_meta"],
        "archetypes": arches,
        "archetypes_note": (
            f"Archetypes are clustered across runs for patch {PATCH_VERSION} history "
            "and are not split by Ascension bracket."
        ),
        "top_cards_by_lift": default_view["top_cards_by_lift"],
        "top_cards_by_win_rate": default_view["top_cards_by_win_rate"],
        "trap_cards": default_view["trap_cards"],
        "act_priorities": default_view["act_priorities"],
        "key_relics": default_view["key_relics"],
        "boss_relics": default_view["boss_relics"],
        "upgrade_priorities": default_view["upgrade_priorities"],
        "ascension_win_rates": {
            "scope": "All builds and modes in Spire Codex community-stats ascension_matrix",
            "series": ascension_series_for_char(ascension_matrix, slug),
        },
    }


def fetch_sts2fun_bundle() -> dict:
    print("  STS2.fun cards / relics / ancients...")
    cards_by_char = {}
    for slug in MAIN_CHARACTERS:
        html = get_text(f"{STS2FUN}/cards?character={slug.upper()}")
        cards_by_char[slug] = sts2fun_lib.parse_cards_html(html, slug)
        time.sleep(0.1)
    relics_html = get_text(f"{STS2FUN}/relics")
    relics = [
        row
        for row in sts2fun_lib.parse_relics_html(relics_html)
        if (row.get("character") or "").lower() not in BETA_CHARACTERS
    ]
    ancients_html = get_text(f"{STS2FUN}/ancients")
    ancients = sts2fun_lib.parse_ancients_html(ancients_html)
    return {
        "source": STS2FUN,
        "asc_bucket_labels": list(sts2fun_lib.ASC_BUCKET_LABELS),
        "cards_by_character": cards_by_char,
        "relics": relics,
        "ancients": ancients,
    }


def fetch_untapped_bundle() -> dict:
    try:
        import untapped as untapped_lib
    except Exception as err:  # noqa: BLE001
        return {
            "source": "https://sts2.untapped.gg",
            "available": False,
            "error": f"untapped module import failed: {err}",
            "cards_by_character": {},
            "relics_by_character": {},
        }
    try:
        from playwright.sync_api import sync_playwright  # noqa: F401
    except Exception as err:  # noqa: BLE001
        return {
            "source": "https://sts2.untapped.gg",
            "available": False,
            "error": f"Playwright not available: {err}",
            "cards_by_character": {},
            "relics_by_character": {},
        }

    print("  Untapped.gg cards / relics (Playwright)...")
    cards_by_char = {}
    relics_by_char = {}
    for slug in MAIN_CHARACTERS:
        print(f"    untapped {slug}...")
        cards_by_char[slug] = untapped_lib.scrape_character_cards(slug)
        relics_by_char[slug] = untapped_lib.scrape_character_relics(slug)
    return {
        "source": "https://sts2.untapped.gg",
        "available": True,
        "scope": untapped_lib.SCOPE_LABEL,
        "cards_by_character": cards_by_char,
        "relics_by_character": relics_by_char,
    }


def main() -> int:
    print(f"Refreshing multi-source STS2 data for {PATCH_VERSION} (main branch characters only)")
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CHAR_DIR.mkdir(parents=True, exist_ok=True)
    SOURCE_DIR.mkdir(parents=True, exist_ok=True)

    characters_raw = get_json("/api/characters")
    cards_raw = get_json("/api/cards")
    relics_raw = get_json("/api/relics")
    community = get_json("/api/runs/community-stats")
    ascensions_raw = get_json("/api/ascensions")
    chart = get_json(
        "/api/charts/winrate-by-ascension",
        {"split": "character", "build_id": PATCH_VERSION, "game_mode": "standard"},
    )
    archetypes = get_json("/api/runs/archetypes")
    beta = get_json("/api/beta/version")
    versions = get_json("/api/runs/versions")

    ascensions = build_ascensions_cache(ascensions_raw, community.get("by_ascension"))
    sts2fun_bundle = fetch_sts2fun_bundle()
    untapped_bundle = fetch_untapped_bundle()
    write_json(SOURCE_DIR / "sts2fun.json", sts2fun_bundle)
    write_json(SOURCE_DIR / "untapped.json", untapped_bundle)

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

    raw_matrix = community.get("ascension_matrix") or {}
    ascension_matrix = {
        slug: raw_matrix[slug]
        for slug in MAIN_CHARACTERS
        if slug in raw_matrix
    }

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
            "ascension_views": [
                {
                    "id": v["id"],
                    "label": v["label"],
                    "card_bracket": v["card_bracket"],
                    "relic_bracket": v["relic_bracket"],
                    "upgrade_bracket": v["upgrade_bracket"],
                    "scope_summary": v["scope_summary"],
                }
                for v in ASCENSION_VIEWS
            ],
            "default_ascension_view": DEFAULT_VIEW_ID,
            "endpoints": [
                "/api/characters",
                "/api/cards",
                "/api/relics",
                "/api/ascensions",
                "/api/runs/community-stats",
                "/api/runs/metrics/cards",
                "/api/runs/metrics/relics",
                "/api/runs/metrics/upgrades",
                "/api/runs/archetypes",
                "/api/charts/winrate-by-ascension",
                "/api/beta/version",
                "/api/runs/versions",
            ],
            "external_sources": [
                {
                    "id": "spire_codex",
                    "label": "Spire Codex",
                    "url": API,
                    "notes": "All Ascensions (standard:v0.111.1) and Ascension 10 (standard:a10) card/relic metrics.",
                },
                {
                    "id": "sts2fun",
                    "label": "STS2.fun",
                    "url": STS2FUN,
                    "notes": (
                        "Causal / Win% / Pick% from server-rendered HTML. "
                        "Card asc buckets: A0 to A4, A5 to A7, A8 to A9, A10+."
                    ),
                },
                {
                    "id": "untapped",
                    "label": "Untapped.gg",
                    "url": "https://sts2.untapped.gg",
                    "notes": (
                        "Pick% and Run Impact from hydrated card/relic pages. "
                        "Scoped to Ascension 7 to 10. Requires Playwright during refresh."
                    ),
                    "available": bool(untapped_bundle.get("available")),
                    "error": untapped_bundle.get("error"),
                },
            ],
            "excluded": {
                "characters": sorted(BETA_CHARACTERS),
                "modes": sorted(BETA_MODES),
                "note": "Beta-only until they reach the main branch. Metrics use standard mode brackets.",
            },
            "beta_version": beta.get("beta_version"),
            "stat_versions": versions.get("stat_versions"),
            "main_characters": list(MAIN_CHARACTERS),
        },
    )
    write_json(DATA_DIR / "characters.json", characters)
    write_json(DATA_DIR / "cards.json", [slim_card(c) for c in cards])
    write_json(DATA_DIR / "relics.json", [slim_relic(r) for r in relics])
    write_json(DATA_DIR / "ascensions.json", ascensions)
    write_json(
        DATA_DIR / "community_stats.json",
        {
            "total_runs": community.get("total_runs"),
            "total_wins": community.get("total_wins"),
            "win_rate": community.get("win_rate"),
            "by_ascension": community.get("by_ascension"),
            "by_ascension_scope": (
                "Spire Codex community-stats by_ascension across all builds and modes "
                "(not limited to patch v0.111.1)."
            ),
            "by_character": community_chars,
            "ascension_matrix": ascension_matrix,
            "ascension_matrix_scope": (
                "Per-character Ascension A0 to A10 win rates from Spire Codex "
                "community-stats ascension_matrix across all builds and modes."
            ),
            "data_through": community.get("data_through"),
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
            "scope": (
                f"Standard mode, patch {PATCH_VERSION}, Ascensions A0 to A10 "
                "(Spire Codex chart winrate-by-ascension)."
            ),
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
        view_metrics: dict[str, dict] = {}
        for view in ASCENSION_VIEWS:
            print(f"    view {view['id']}: cards={view['card_bracket']} upgrades={view['upgrade_bracket']}")
            card_metrics = get_json(
                "/api/runs/metrics/cards",
                {"character": slug, "bracket": view["card_bracket"]},
            )
            time.sleep(0.12)
            relic_metrics = get_json(
                "/api/runs/metrics/relics",
                {"character": slug, "bracket": view["relic_bracket"]},
            )
            time.sleep(0.12)
            upgrades = get_json(
                "/api/runs/metrics/upgrades",
                {"character": slug, "bracket": view["upgrade_bracket"]},
            )
            time.sleep(0.12)
            view_metrics[view["id"]] = {
                "cards": card_metrics,
                "relics": relic_metrics,
                "upgrades": upgrades,
            }

        fun_cards = (sts2fun_bundle.get("cards_by_character") or {}).get(slug) or []
        fun_relics = sts2fun_bundle.get("relics") or []
        unt_cards = ((untapped_bundle.get("cards_by_character") or {}).get(slug) or {}).get("cards") or []
        unt_relics = ((untapped_bundle.get("relics_by_character") or {}).get(slug) or {}).get("relics") or []
        bundle = build_character_bundle(
            char,
            cards,
            relics,
            view_metrics,
            archetypes,
            community_by_char,
            ascension_matrix,
            fun_cards,
            fun_relics,
            unt_cards,
            unt_relics,
        )
        write_json(CHAR_DIR / f"{slug}.json", bundle)

    print(f"Wrote data under {DATA_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
