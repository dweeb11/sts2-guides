"""Parse STS2.fun server-rendered HTML tables and relic rows."""

from __future__ import annotations

import html as htmllib
import json
import re
from html.parser import HTMLParser
from typing import Any

# Labels from sts2.fun inline JS. Source uses en dashes; we store spaced hyphens.
ASC_BUCKET_LABELS = ("A0 to A4", "A5 to A7", "A8 to A9", "A10+")


class _AttrCollector(HTMLParser):
    def __init__(self, predicate):
        super().__init__()
        self.predicate = predicate
        self.rows: list[dict[str, str]] = []
        self._open_tr: dict[str, str] | None = None

    def handle_starttag(self, tag: str, attrs):
        data = dict(attrs)
        if tag == "tr" and "data-wr" in data:
            self._open_tr = dict(data)
            self.rows.append(self._open_tr)
            return
        if self._open_tr is not None and "data-relic-id" in data:
            self._open_tr["data-relic-id"] = data["data-relic-id"]
            return
        if self.predicate(tag, data):
            self.rows.append(data)


def _plain(value: str | None) -> str:
    text = value or ""
    return (
        text.replace("\u2014", " - ")
        .replace("\u2013", " - ")
        .replace("&mdash;", " - ")
        .replace("&ndash;", " - ")
    )


def _f(value: str | None) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _i(value: str | None) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(float(value))
    except ValueError:
        return None


def _json_attr(value: str | None):
    if not value:
        return None
    try:
        return json.loads(htmllib.unescape(value))
    except json.JSONDecodeError:
        return None


def parse_cards_html(html: str, character: str) -> list[dict[str, Any]]:
    parser = _AttrCollector(lambda tag, data: tag == "tr" and "data-card" in data)
    parser.feed(html)
    out = []
    for row in parser.rows:
        if (row.get("data-upgraded") or "0") != "0":
            continue
        card_id = (row.get("data-card") or "").upper()
        if not card_id:
            continue
        cls = (row.get("data-cardclass") or "").strip()
        if cls and cls.lower() != character.lower() and character.lower() != "all":
            # Character pages already filter, but keep a guard.
            if cls.lower() not in {character.lower(), character.title()}:
                continue
        asc_raw = _json_attr(row.get("data-asc-data")) or []
        asc_series = []
        for idx, bucket in enumerate(asc_raw):
            label = ASC_BUCKET_LABELS[idx] if idx < len(ASC_BUCKET_LABELS) else f"bucket_{idx}"
            pick = bucket.get("pick_rate")
            asc_series.append(
                {
                    "label": label,
                    "offered": bucket.get("offered"),
                    "picked": bucket.get("picked"),
                    "pick_rate": (pick * 100.0) if isinstance(pick, (int, float)) else None,
                }
            )
        out.append(
            {
                "id": card_id,
                "name": _plain(row.get("data-displayname") or card_id),
                "character": cls,
                "rarity": row.get("data-rarity"),
                "type": row.get("data-type"),
                "win_rate": _f(row.get("data-winrate")),
                "skipped_win_rate": _f(row.get("data-skipped-winrate")),
                "pick_rate": _f(row.get("data-pickrate")),
                "causal": _f(row.get("data-causal")),
                "causal_se": _f(row.get("data-causal-se")),
                "offered": _i(row.get("data-offered")),
                "picked": _i(row.get("data-picked")),
                "act_pick_rates": [
                    (item.get("pick_rate") * 100.0) if isinstance(item.get("pick_rate"), (int, float)) else None
                    for item in (_json_attr(row.get("data-act-data")) or [])
                ],
                "asc_pick_rates": asc_series,
                "source": "sts2.fun",
            }
        )
    return out


def parse_relics_html(html: str) -> list[dict[str, Any]]:
    parser = _AttrCollector(lambda tag, data: "data-relic" in data and "data-displayname" in data)
    parser.feed(html)
    out = []
    for row in parser.rows:
        relic_id = (row.get("data-relic") or "").upper()
        if not relic_id:
            continue
        causal_raw = _json_attr(row.get("data-causal"))
        causal = None
        if isinstance(causal_raw, dict):
            # Prefer ALL estimate when present.
            all_block = causal_raw.get("ALL") or {}
            causal = all_block.get("est")
            if causal is None:
                # fall back to first est
                for block in causal_raw.values():
                    if isinstance(block, dict) and "est" in block:
                        causal = block.get("est")
                        break
        elif isinstance(causal_raw, (int, float)):
            causal = float(causal_raw)
        else:
            causal = _f(row.get("data-causal"))

        charwr = _json_attr(row.get("data-charwr")) or {}
        out.append(
            {
                "id": relic_id,
                "name": _plain(row.get("data-displayname") or relic_id),
                "character": row.get("data-character"),
                "rarity": row.get("data-rarity"),
                "description": _plain(row.get("data-desc") or ""),
                "win_rate": _f(row.get("data-winrate")),
                "pick_rate": _f(row.get("data-pickrate")),
                "causal": float(causal) if isinstance(causal, (int, float)) else None,
                "offered": _i(row.get("data-offered")),
                "picked": _i(row.get("data-picked")),
                "char_win_rates": charwr,
                "source": "sts2.fun",
            }
        )
    return out


def parse_ancients_html(html: str) -> list[dict[str, Any]]:
    parser = _AttrCollector(lambda tag, data: False)
    parser.feed(html)
    out = []
    for row in parser.rows:
        relic_id = (row.get("data-relic-id") or "").upper()
        if not relic_id:
            continue
        out.append(
            {
                "id": relic_id,
                "pick_rate": _f(row.get("data-pick")),
                "win_rate": _f(row.get("data-wr")),
                "alt_win_rate": _f(row.get("data-altwr")),
                "delta": _f(row.get("data-delta")),
                "slot": row.get("data-slot"),
                "causal": _f(row.get("data-causal")),
                "source": "sts2.fun",
            }
        )
    return out
