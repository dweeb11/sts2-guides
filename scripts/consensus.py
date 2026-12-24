"""Multi-source agreement helpers for STS2 guide stats."""

from __future__ import annotations

import re
from typing import Any


def norm_key(value: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", "", (value or "").lower())


def signal(value: float | None) -> str | None:
    if value is None:
        return None
    if value > 0:
        return "up"
    if value < 0:
        return "down"
    return "flat"


def build_card_consensus(
    *,
    color_card_ids: set[str],
    cards_by_id: dict[str, dict],
    codex_rows: list[dict],
    sts2fun_cards: list[dict],
    untapped_cards: list[dict],
    top_n: int = 12,
    trap_n: int = 8,
) -> dict[str, Any]:
    by_id: dict[str, dict[str, Any]] = {}

    def ensure(card_id: str) -> dict[str, Any]:
        if card_id not in by_id:
            base = dict(cards_by_id.get(card_id) or {"id": card_id, "name": card_id})
            by_id[card_id] = {
                **base,
                "sources": {},
                "signals": {},
            }
        return by_id[card_id]

    for row in codex_rows:
        cid = row.get("id")
        if cid not in color_card_ids:
            continue
        item = ensure(cid)
        item["sources"]["spire_codex"] = {
            "label": "Spire Codex",
            "metric": "Lift",
            "value": row.get("lift"),
            "win_rate": row.get("win_rate"),
            "pick_rate": row.get("pick_rate"),
            "bracket": row.get("_bracket"),
        }
        item["signals"]["spire_codex"] = signal(row.get("lift"))
        if row.get("lift") is not None:
            item["lift"] = row.get("lift")
            item["win_rate"] = row.get("win_rate")
            item["pick_rate"] = row.get("pick_rate")

    fun_by_key = {}
    for row in sts2fun_cards:
        cid = (row.get("id") or "").upper()
        if cid:
            fun_by_key[cid] = row
            fun_by_key[norm_key(row.get("name"))] = row
    for cid in list(color_card_ids):
        row = fun_by_key.get(cid) or fun_by_key.get(norm_key((cards_by_id.get(cid) or {}).get("name")))
        if not row:
            continue
        item = ensure(cid)
        item["sources"]["sts2fun"] = {
            "label": "STS2.fun",
            "metric": "Causal",
            "value": row.get("causal"),
            "win_rate": row.get("win_rate"),
            "pick_rate": row.get("pick_rate"),
            "asc_pick_rates": row.get("asc_pick_rates") or [],
            "scope": "STS2.fun card sample with A0 to A4 / A5 to A7 / A8 to A9 / A10+ pick-rate buckets",
        }
        item["signals"]["sts2fun"] = signal(row.get("causal"))
        item["sts2fun_asc_pick_rates"] = row.get("asc_pick_rates") or []

    unt_by_key = {}
    for row in untapped_cards:
        cid = (row.get("id") or "").upper()
        if cid:
            unt_by_key[cid] = row
            unt_by_key[norm_key(row.get("name"))] = row
            if row.get("slug"):
                unt_by_key[norm_key(row["slug"])] = row
    for cid in list(color_card_ids):
        name = (cards_by_id.get(cid) or {}).get("name")
        row = unt_by_key.get(cid) or unt_by_key.get(norm_key(name))
        if not row:
            continue
        item = ensure(cid)
        item["sources"]["untapped"] = {
            "label": "Untapped.gg",
            "metric": "Run Impact",
            "value": row.get("run_impact"),
            "pick_rate": row.get("pick_rate"),
            "scope": row.get("scope") or "Ascension 7 to 10",
        }
        item["signals"]["untapped"] = signal(
            float(row["run_impact"]) if row.get("run_impact") is not None else None
        )

    def finalize(item: dict) -> dict:
        signals = [s for s in item["signals"].values() if s is not None]
        up = sum(1 for s in signals if s == "up")
        down = sum(1 for s in signals if s == "down")
        present = len(item["sources"])
        item["agreement"] = {
            "present": present,
            "up": up,
            "down": down,
            "badge": f"{up}/{present} sources" if present else "0/0 sources",
            "trap_badge": f"{down}/{present} sources" if present else "0/0 sources",
        }
        return item

    items = [finalize(v) for v in by_id.values() if v.get("sources")]

    consensus_top = sorted(
        [i for i in items if i["agreement"]["present"] >= 2 and i["agreement"]["up"] >= 2],
        key=lambda i: (
            -i["agreement"]["up"],
            -i["agreement"]["present"],
            -(i.get("lift") or -999),
            i.get("name") or "",
        ),
    )[:top_n]

    # If too few multi-source agreements, fill with strongest Codex positives that have any second source.
    if len(consensus_top) < max(6, top_n // 2):
        extra = sorted(
            [
                i
                for i in items
                if i not in consensus_top
                and i["agreement"]["present"] >= 2
                and i["agreement"]["up"] >= 1
            ],
            key=lambda i: (-i["agreement"]["up"], -(i.get("lift") or -999)),
        )
        for item in extra:
            consensus_top.append(item)
            if len(consensus_top) >= top_n:
                break

    consensus_traps = sorted(
        [
            i
            for i in items
            if i["agreement"]["present"] >= 2
            and i["agreement"]["down"] >= 2
            and (i.get("pick_rate") or 0) >= 10
        ],
        key=lambda i: (
            -i["agreement"]["down"],
            i.get("lift") if i.get("lift") is not None else 999,
            -(i.get("pick_rate") or 0),
        ),
    )[:trap_n]

    return {
        "methodology": (
            "Agreement counts how many of Spire Codex (Lift), STS2.fun (Causal), and "
            "Untapped.gg (Run Impact, Ascension 7 to 10) point the same direction for a card. "
            "Missing sources are omitted from the denominator. No values are invented."
        ),
        "top_cards": consensus_top,
        "trap_cards": consensus_traps,
    }


def build_relic_consensus(
    *,
    relics_by_id: dict[str, dict],
    codex_rows: list[dict],
    sts2fun_relics: list[dict],
    untapped_relics: list[dict],
    top_n: int = 10,
) -> dict[str, Any]:
    by_id: dict[str, dict[str, Any]] = {}

    def ensure(relic_id: str, name: str | None = None) -> dict[str, Any]:
        if relic_id not in by_id:
            base = dict(relics_by_id.get(relic_id) or {"id": relic_id, "name": name or relic_id})
            if name and not base.get("name"):
                base["name"] = name
            by_id[relic_id] = {**base, "sources": {}, "signals": {}}
        return by_id[relic_id]

    for row in codex_rows:
        rid = row.get("id")
        if not rid or rid not in relics_by_id:
            continue
        if relics_by_id[rid].get("rarity_key") == "Starter":
            continue
        item = ensure(rid)
        item["sources"]["spire_codex"] = {
            "label": "Spire Codex",
            "metric": "Lift",
            "value": row.get("lift"),
            "win_rate": row.get("win_rate"),
        }
        item["signals"]["spire_codex"] = signal(row.get("lift"))
        item["lift"] = row.get("lift")
        item["win_rate"] = row.get("win_rate")

    fun_by_key = {}
    for row in sts2fun_relics:
        rid = (row.get("id") or "").upper()
        fun_by_key[rid] = row
        fun_by_key[norm_key(row.get("name"))] = row
    for rid, base in relics_by_id.items():
        row = fun_by_key.get(rid) or fun_by_key.get(norm_key(base.get("name")))
        if not row:
            continue
        item = ensure(rid, row.get("name"))
        # Prefer character-specific win rate when present.
        charwr = row.get("char_win_rates") or {}
        item["sources"]["sts2fun"] = {
            "label": "STS2.fun",
            "metric": "Causal",
            "value": row.get("causal"),
            "win_rate": row.get("win_rate"),
            "pick_rate": row.get("pick_rate"),
            "char_win_rates": charwr,
        }
        item["signals"]["sts2fun"] = signal(row.get("causal"))

    unt_by_key = {}
    for row in untapped_relics:
        unt_by_key[norm_key(row.get("name"))] = row
        unt_by_key[(row.get("id") or "").upper()] = row
    for rid, base in list(relics_by_id.items()) + [(None, {})]:
        if rid:
            row = unt_by_key.get(rid) or unt_by_key.get(norm_key(base.get("name")))
            if not row:
                continue
            item = ensure(rid, row.get("name"))
        else:
            continue
        item["sources"]["untapped"] = {
            "label": "Untapped.gg",
            "metric": "Run Impact",
            "value": row.get("run_impact"),
            "bought_pct": row.get("bought_pct"),
            "scope": row.get("scope") or "Ascension 7 to 10",
        }
        item["signals"]["untapped"] = signal(
            float(row["run_impact"]) if row.get("run_impact") is not None else None
        )

    # Also include Untapped-only relics matched by name into known relics.
    for row in untapped_relics:
        key = norm_key(row.get("name"))
        matched = None
        for rid, base in relics_by_id.items():
            if norm_key(base.get("name")) == key:
                matched = rid
                break
        if not matched:
            continue
        item = ensure(matched, row.get("name"))
        if "untapped" not in item["sources"]:
            item["sources"]["untapped"] = {
                "label": "Untapped.gg",
                "metric": "Run Impact",
                "value": row.get("run_impact"),
                "bought_pct": row.get("bought_pct"),
                "scope": row.get("scope") or "Ascension 7 to 10",
            }
            item["signals"]["untapped"] = signal(
                float(row["run_impact"]) if row.get("run_impact") is not None else None
            )

    items = []
    for item in by_id.values():
        if not item.get("sources"):
            continue
        signals = [s for s in item["signals"].values() if s is not None]
        up = sum(1 for s in signals if s == "up")
        present = len(item["sources"])
        item["agreement"] = {
            "present": present,
            "up": up,
            "down": sum(1 for s in signals if s == "down"),
            "badge": f"{up}/{present} sources" if present else "0/0 sources",
        }
        items.append(item)

    top = sorted(
        [i for i in items if i["agreement"]["present"] >= 2 and i["agreement"]["up"] >= 1],
        key=lambda i: (-i["agreement"]["up"], -i["agreement"]["present"], -(i.get("lift") or -999)),
    )[:top_n]

    return {
        "methodology": (
            "Relic agreement uses Spire Codex Lift, STS2.fun Causal, and Untapped.gg Run Impact "
            "where each source has the relic. Missing sources are omitted from the denominator."
        ),
        "top_relics": top,
    }
