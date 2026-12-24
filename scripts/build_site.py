#!/usr/bin/env python3
"""Generate the static STS2 guide site under docs/ from cached Spire Codex JSON."""

from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs" / "data"
DOCS = ROOT / "docs"

MAIN_CHARACTERS = ("ironclad", "silent", "regent", "necrobinder", "defect")
FORBIDDEN = re.compile(
    r"(?:\u2014)|(?:\u2013)|(?:&#8212;)|(?:&mdash;)|(?:&#x2014;)",
    re.I,
)

# Page Ascension filter. Mid tiers reuse Spire Codex All Ascensions metrics and
# only change the STS2.fun pick-rate caption. A10+ switches Codex to standard:a10.
ASCENSION_FILTERS = (
    {
        "id": "all_asc",
        "label": "All Ascensions",
        "codex_view": "all_asc",
        "pick_key": "all",
        "pick_label": "All Ascensions",
    },
    {
        "id": "a0_a4",
        "label": "A0 to A4",
        "codex_view": "all_asc",
        "pick_key": "a0_a4",
        "pick_label": "A0 to A4",
        "sts2fun_label": "A0 to A4",
    },
    {
        "id": "a5_a7",
        "label": "A5 to A7",
        "codex_view": "all_asc",
        "pick_key": "a5_a7",
        "pick_label": "A5 to A7",
        "sts2fun_label": "A5 to A7",
    },
    {
        "id": "a8_a9",
        "label": "A8 to A9",
        "codex_view": "all_asc",
        "pick_key": "a8_a9",
        "pick_label": "A8 to A9",
        "sts2fun_label": "A8 to A9",
    },
    {
        "id": "a10",
        "label": "A10+",
        "codex_view": "a10",
        "pick_key": "a10",
        "pick_label": "A10+",
        "sts2fun_label": "A10+",
    },
)
DEFAULT_FILTER_ID = "all_asc"
STS2FUN_LABEL_TO_KEY = {
    "A0 to A4": "a0_a4",
    "A5 to A7": "a5_a7",
    "A8 to A9": "a8_a9",
    "A10+": "a10",
}


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def esc(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def pct(value, digits: int = 1) -> str:
    if value is None:
        return "n/a"
    return f"{float(value):.{digits}f}%"


def assert_no_em_dash(text: str, where: str) -> None:
    if FORBIDDEN.search(text):
        raise SystemExit(f"Em dash found while building {where}")


def nav_html(active: str, depth: int) -> str:
    prefix = "../" * depth
    items = [("overview", "Overview", f"{prefix}index.html")]
    for slug in MAIN_CHARACTERS:
        items.append((slug, slug.title(), f"{prefix}{slug}/index.html"))
    links = []
    for key, label, href in items:
        cls = ' class="active"' if key == active else ""
        links.append(f'<a href="{esc(href)}"{cls}>{esc(label)}</a>')
    return f'<nav aria-label="Site">{"".join(links)}</nav>'


def theme_controls() -> str:
    return (
        '<div class="theme-controls">'
        '<button type="button" id="theme-dark" data-theme-set="dark" aria-pressed="true">Dark</button>'
        '<button type="button" id="theme-light" data-theme-set="light" aria-pressed="false">Light</button>'
        "</div>"
    )


def footer_html(meta: dict, depth: int) -> str:
    prefix = "../" * depth
    generated = str(meta.get("generated_at") or "")[:10]
    return f"""
<footer class="foot">
  <p class="hand-tag">AI-assisted, not AI-certified</p>
  <p>Unofficial fan strategy guide for Slay the Spire 2. Not affiliated with Mega Crit.</p>
  <p>Card, relic, character, and run stats from <a href="https://spire-codex.com/" rel="noopener" target="_blank">Spire Codex</a>. Patch {esc(meta.get("patch"))}. Data stamp {esc(generated)}.</p>
  <p>Images via Spire Codex CDN. <a href="{esc(prefix)}index.html">Overview</a>.</p>
  <p class="agentic">Agentic built guides</p>
</footer>
"""


def card_tile(card: dict, caption: str | None = None) -> str:
    name = card.get("name") or card.get("id")
    src = card.get("image_url_card") or card.get("image_url") or ""
    href = card.get("codex_url") or "#"
    desc = card.get("description") or ""
    stats = caption
    if stats is None:
        bits = []
        if card.get("elo") is not None and card.get("lift") is None:
            bits.append(f"Smith Elo {card['elo']:.0f}")
        if card.get("lift") is not None:
            bits.append(f"Lift {card['lift']:+.1f}")
        if card.get("win_rate") is not None:
            bits.append(f"Win {pct(card['win_rate'])}")
        if card.get("pick_rate") is not None:
            bits.append(f"Pick {pct(card['pick_rate'])}")
        stats = " · ".join(bits)
    return f"""
<a class="card-tilt" href="{esc(href)}" target="_blank" rel="noopener"
   data-cname="{esc(name)}" data-normal="{esc(src)}" data-desc="{esc(desc)}"
   data-stats="{esc(stats)}">
  <span class="foil"><img src="{esc(src)}" alt="{esc(name)}" loading="lazy" decoding="async" width="244" height="340"/></span>
  <span class="cap">{esc(name)}</span>
  <span class="sub">{esc(stats)}</span>
</a>
"""


def relic_row(relic: dict) -> str:
    name = relic.get("name") or relic.get("id")
    src = relic.get("image_url") or ""
    href = relic.get("codex_url") or "#"
    bits = []
    if relic.get("lift") is not None:
        bits.append(f"Lift {relic['lift']:+.1f}")
    if relic.get("win_rate") is not None:
        bits.append(f"Win {pct(relic['win_rate'])}")
    stats = " · ".join(bits) if bits else (relic.get("rarity") or "")
    return f"""
<article class="relic-row">
  <a class="relic-art" href="{esc(href)}" target="_blank" rel="noopener" data-cname="{esc(name)}" data-normal="{esc(src)}" data-desc="{esc(relic.get('description') or '')}">
    <img src="{esc(src)}" alt="{esc(name)}" loading="lazy" decoding="async" width="64" height="64"/>
  </a>
  <div>
    <h3><a href="{esc(href)}" target="_blank" rel="noopener">{esc(name)}</a></h3>
    <p class="line">{esc(relic.get("description") or "")}</p>
    <p class="sub">{esc(stats)}</p>
  </div>
</article>
"""


def list_cards(items: list, empty: str) -> str:
    if not items:
        return f'<p class="line">{esc(empty)}</p>'
    tiles = "".join(f'<div class="tile">{card_tile(c)}</div>' for c in items)
    return f'<div class="face-row tilt-scene">{tiles}</div>'


def fmt_pp(value: float) -> str:
    return f"{float(value):+.1f} pp"


def mean_impact(values: list[float]) -> float | None:
    nums = [float(v) for v in values if v is not None]
    if not nums:
        return None
    return sum(nums) / len(nums)


def impact_tooltip(parts: list[tuple[str, float]]) -> str:
    return ", ".join(f"{label} {fmt_pp(value)}" for label, value in parts)


def view_metric_index(view: dict, *, relics: bool = False) -> dict[str, dict]:
    """Map entity id -> {lift, pick_rate} from Spire Codex view lists."""
    out: dict[str, dict] = {}

    def eat(rows):
        for row in rows or []:
            rid = row.get("id")
            if not rid:
                continue
            slot = out.setdefault(rid, {})
            if row.get("lift") is not None:
                slot["lift"] = row.get("lift")
            if row.get("pick_rate") is not None:
                slot["pick_rate"] = row.get("pick_rate")

    if relics:
        eat(view.get("key_relics"))
        eat(view.get("boss_relics"))
    else:
        eat(view.get("top_cards_by_lift"))
        eat(view.get("top_cards_by_win_rate"))
        eat(view.get("trap_cards"))
        for act_rows in (view.get("act_priorities") or {}).values():
            eat(act_rows)
    return out


def consensus_impact_fields(
    item: dict,
    *,
    lift_a10: float | None = None,
    pick_a10: float | None = None,
) -> dict:
    sources = item.get("sources") or {}
    codex = sources.get("spire_codex") or {}
    fun = sources.get("sts2fun") or {}
    unt = sources.get("untapped") or {}

    lift_all = codex.get("value")
    if lift_all is None:
        lift_all = item.get("lift")
    if lift_a10 is None:
        lift_a10 = codex.get("value_a10")
    causal = fun.get("value")
    run_impact = unt.get("value")

    pick_all = codex.get("pick_rate")
    if pick_all is None:
        pick_all = item.get("pick_rate")
    if pick_all is None:
        pick_all = fun.get("pick_rate")
    if pick_a10 is None:
        pick_a10 = codex.get("pick_rate_a10")

    tier_picks: dict[str, float] = {}
    for bucket in item.get("sts2fun_asc_pick_rates") or fun.get("asc_pick_rates") or []:
        key = STS2FUN_LABEL_TO_KEY.get(bucket.get("label") or "")
        if key and bucket.get("pick_rate") is not None:
            tier_picks[key] = float(bucket["pick_rate"])

    avg_all = mean_impact([lift_all, causal, run_impact])
    avg_a10 = mean_impact([lift_a10 if lift_a10 is not None else None, causal, run_impact])
    # If A10 Lift is missing, average the non-Codex sources only when A10+ is selected.
    if avg_a10 is None:
        avg_a10 = mean_impact([causal, run_impact])

    tip_all_parts = []
    tip_a10_parts = []
    if lift_all is not None:
        tip_all_parts.append(("Spire Codex Lift", float(lift_all)))
    if lift_a10 is not None:
        tip_a10_parts.append(("Spire Codex Lift", float(lift_a10)))
    if causal is not None:
        tip_all_parts.append(("STS2.fun Causal", float(causal)))
        tip_a10_parts.append(("STS2.fun Causal", float(causal)))
    if run_impact is not None:
        tip_all_parts.append(("Untapped.gg Run Impact", float(run_impact)))
        tip_a10_parts.append(("Untapped.gg Run Impact", float(run_impact)))

    return {
        "lift_all": lift_all,
        "lift_a10": lift_a10,
        "causal": causal,
        "run_impact": run_impact,
        "pick_all": pick_all,
        "pick_a10_codex": pick_a10,
        "tier_picks": tier_picks,
        "avg_all": avg_all,
        "avg_a10": avg_a10 if tip_a10_parts else avg_all,
        "tip_all": impact_tooltip(tip_all_parts),
        "tip_a10": impact_tooltip(tip_a10_parts) if tip_a10_parts else impact_tooltip(tip_all_parts),
    }


def attr_num(value) -> str:
    if value is None:
        return ""
    return f"{float(value):.6g}"


def consensus_card_tile(
    card: dict,
    *,
    trap: bool = False,
    lift_a10: float | None = None,
    pick_a10: float | None = None,
) -> str:
    _ = trap
    fields = consensus_impact_fields(card, lift_a10=lift_a10, pick_a10=pick_a10)
    name = card.get("name") or card.get("id")
    src = card.get("image_url_card") or card.get("image_url") or ""
    href = card.get("codex_url") or "#"
    desc = card.get("description") or ""
    avg_text = (
        f"Avg impact {fmt_pp(fields['avg_all'])}"
        if fields["avg_all"] is not None
        else "Avg impact n/a"
    )
    pick_text = ""
    if fields["pick_all"] is not None:
        pick_text = f"{pct(fields['pick_all'])} pick (All Ascensions)"

    data_attrs = [
        f'data-lift-all="{esc(attr_num(fields["lift_all"]))}"',
        f'data-lift-a10="{esc(attr_num(fields["lift_a10"]))}"',
        f'data-causal="{esc(attr_num(fields["causal"]))}"',
        f'data-run-impact="{esc(attr_num(fields["run_impact"]))}"',
        f'data-pick-all="{esc(attr_num(fields["pick_all"]))}"',
        f'data-tip-all="{esc(fields["tip_all"])}"',
        f'data-tip-a10="{esc(fields["tip_a10"])}"',
    ]
    for key, rate in fields["tier_picks"].items():
        data_attrs.append(f'data-pick-{key.replace("_", "-")}="{esc(attr_num(rate))}"')

    pick_html = (
        f'<p class="tier-pick" data-tier-pick>{esc(pick_text)}</p>'
        if pick_text
        else '<p class="tier-pick" data-tier-pick hidden></p>'
    )
    return f"""
<div class="consensus-tile" data-consensus-item {" ".join(data_attrs)}>
  <a class="card-tilt" href="{esc(href)}" target="_blank" rel="noopener"
     data-cname="{esc(name)}" data-normal="{esc(src)}" data-desc="{esc(desc)}"
     data-stats="{esc(avg_text)}">
    <span class="foil"><img src="{esc(src)}" alt="{esc(name)}" loading="lazy" decoding="async" width="244" height="340"/></span>
    <span class="cap">{esc(name)}</span>
  </a>
  <p class="avg-impact" data-avg-impact title="{esc(fields['tip_all'])}">{esc(avg_text)}</p>
  {pick_html}
</div>
"""


def consensus_card_list(
    items: list,
    empty: str,
    *,
    trap: bool = False,
    a10_index: dict | None = None,
) -> str:
    if not items:
        return f'<p class="line">{esc(empty)}</p>'
    a10_index = a10_index or {}
    tiles = []
    for card in items:
        meta = a10_index.get(card.get("id") or "") or {}
        tiles.append(
            consensus_card_tile(
                card,
                trap=trap,
                lift_a10=meta.get("lift"),
                pick_a10=meta.get("pick_rate"),
            )
        )
    return f'<div class="face-row consensus-row tilt-scene">{"".join(tiles)}</div>'


def consensus_relic_list(items: list, empty: str, *, a10_index: dict | None = None) -> str:
    if not items:
        return f'<p class="line">{esc(empty)}</p>'
    a10_index = a10_index or {}
    blocks = []
    for relic in items:
        meta = a10_index.get(relic.get("id") or "") or {}
        fields = consensus_impact_fields(
            relic,
            lift_a10=meta.get("lift"),
            pick_a10=meta.get("pick_rate"),
        )
        name = relic.get("name") or relic.get("id")
        src = relic.get("image_url") or ""
        href = relic.get("codex_url") or "#"
        avg_text = (
            f"Avg impact {fmt_pp(fields['avg_all'])}"
            if fields["avg_all"] is not None
            else "Avg impact n/a"
        )
        data_attrs = [
            f'data-lift-all="{esc(attr_num(fields["lift_all"]))}"',
            f'data-lift-a10="{esc(attr_num(fields["lift_a10"]))}"',
            f'data-causal="{esc(attr_num(fields["causal"]))}"',
            f'data-run-impact="{esc(attr_num(fields["run_impact"]))}"',
            f'data-pick-all="{esc(attr_num(fields["pick_all"]))}"',
            f'data-tip-all="{esc(fields["tip_all"])}"',
            f'data-tip-a10="{esc(fields["tip_a10"])}"',
        ]
        for key, rate in fields["tier_picks"].items():
            data_attrs.append(f'data-pick-{key.replace("_", "-")}="{esc(attr_num(rate))}"')
        pick_html = '<p class="tier-pick" data-tier-pick hidden></p>'
        if fields["pick_all"] is not None and float(fields["pick_all"]) > 0:
            pick_html = (
                f'<p class="tier-pick" data-tier-pick>'
                f'{esc(pct(fields["pick_all"]))} pick (All Ascensions)</p>'
            )
        blocks.append(
            f"""
<article class="consensus-relic" data-consensus-item {" ".join(data_attrs)}>
  <a class="relic-art" href="{esc(href)}" target="_blank" rel="noopener"
     data-cname="{esc(name)}" data-normal="{esc(src)}"
     data-desc="{esc(relic.get('description') or '')}" data-stats="{esc(avg_text)}">
    <img src="{esc(src)}" alt="{esc(name)}" loading="lazy" decoding="async" width="64" height="64"/>
  </a>
  <div>
    <h3><a href="{esc(href)}" target="_blank" rel="noopener">{esc(name)}</a></h3>
    <p class="line">{esc(relic.get("description") or "")}</p>
    <p class="avg-impact" data-avg-impact title="{esc(fields['tip_all'])}">{esc(avg_text)}</p>
    {pick_html}
  </div>
</article>
"""
        )
    return f'<div class="relic-list">{"".join(blocks)}</div>'


def ascension_filter_controls(default_id: str = DEFAULT_FILTER_ID) -> str:
    buttons = []
    for filt in ASCENSION_FILTERS:
        selected = filt["id"] == default_id
        buttons.append(
            f'<button type="button" role="tab" id="tab-{esc(filt["id"])}" '
            f'data-ascension-view="{esc(filt["id"])}" '
            f'data-codex-view="{esc(filt["codex_view"])}" '
            f'aria-controls="panel-{esc(filt["codex_view"])}" '
            f'aria-selected="{"true" if selected else "false"}">'
            f'{esc(filt["label"])}</button>'
        )
    return (
        '<div class="ascension-controls reveal" role="tablist" '
        'aria-label="Ascension filter">'
        f'{"".join(buttons)}</div>'
    )


def act_block(title: str, items: list) -> str:
    if not items:
        return f'<div class="hit"><h3>{esc(title)}</h3><p>No sampled priorities for this act.</p></div>'
    idx = {"Act 1": 0, "Act 2": 1, "Act 3+": 2}[title]
    lis = []
    for c in items:
        acts = c.get("pick_rate_by_act") or []
        act_pick = acts[idx] if idx < len(acts) else None
        lis.append(
            f"<li><strong>{esc(c.get('name'))}</strong> "
            f"(Lift {c.get('lift'):+.1f}, Act pick {pct(act_pick)})</li>"
        )
    return f'<div class="hit"><h3>{esc(title)}</h3><ul>{"".join(lis)}</ul></div>'


def page_shell(
    *,
    title: str,
    description: str,
    active: str,
    depth: int,
    body: str,
    meta: dict,
    extra_head: str = "",
) -> str:
    prefix = "../" * depth
    doc = f"""<!DOCTYPE html>
<html lang="en" data-theme="dark" data-storage-key="sts2-guides">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}"/>
<link rel="preconnect" href="https://fonts.googleapis.com"/>
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin/>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Caveat:wght@600&amp;family=Kreon:wght@600;700&amp;family=Plus+Jakarta+Sans:wght@400;500;600;700&amp;display=swap"/>
<link rel="stylesheet" href="{esc(prefix)}assets/style.css"/>
<link rel="stylesheet" href="{esc(prefix)}assets/fx.css"/>
{extra_head}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="cine-nav">
  <a class="brand" href="{esc(prefix)}index.html">STS2 <span>Guides</span></a>
  {nav_html(active, depth)}
  {theme_controls()}
</header>
{body}
{footer_html(meta, depth)}
<div id="prev" hidden><img alt=""/><span class="pl"></span><span class="pd"></span></div>
<script src="{esc(prefix)}assets/site.js" defer></script>
<script src="{esc(prefix)}assets/fx.js" defer></script>
</body>
</html>
"""
    assert_no_em_dash(doc, title)
    return doc


def ascension_table_rows(rows: list[dict]) -> str:
    cells = []
    for row in rows:
        cells.append(
            "<tr>"
            f"<th scope=\"row\">A{esc(row.get('ascension'))}</th>"
            f"<td>{esc(pct(row.get('win_rate')))}</td>"
            f"<td>{esc(row.get('runs') or 0)}</td>"
            "</tr>"
        )
    return "".join(cells)


def climbing_breakdown_html(ascensions: dict, *, section_id: str = "climbing") -> str:
    climbing = ascensions.get("climbing") or []
    if not climbing:
        return ""
    scope = ascensions.get("scope_note") or (
        "Modifier names and descriptions from Spire Codex /api/ascensions. "
        "Card and relic Lift / Win% / Pick% tables stay on the All Ascensions and Ascension 10 brackets only."
    )
    cards = []
    for row in climbing:
        wr_bits = []
        if row.get("community_win_rate") is not None:
            wr_bits.append(f"Community win rate {pct(row.get('community_win_rate'))}")
        if row.get("community_runs") is not None:
            wr_bits.append(f"{row.get('community_runs')} runs")
        wr_line = f'<p class="climb-meta">{esc(" · ".join(wr_bits))}</p>' if wr_bits else ""
        note = row.get("climbing_note") or ""
        cards.append(
            f"""
<article class="climb-card reveal">
  <p class="climb-level">A{esc(row.get('level'))}</p>
  <h3>{esc(row.get('name'))}</h3>
  <p class="climb-mod">{esc(row.get('description'))}</p>
  {wr_line}
  <p class="climb-note">{esc(note)}</p>
</article>
"""
        )
    return f"""
  <section class="beat" id="{esc(section_id)}">
    <h2 class="reveal">Climbing A1 through A10</h2>
    <p class="line reveal">{esc(scope)}</p>
    <div class="climb-grid">
      {''.join(cards)}
    </div>
  </section>
"""


def build_overview(meta: dict, characters: list, community: dict, chart: dict, ascensions: dict) -> str:
    cards = []
    for char in characters:
        slug = char["slug"]
        wr = next((c for c in community.get("by_character") or [] if c.get("id") == slug), {})
        cards.append(
            f"""
<a class="char-card" href="{esc(slug)}/index.html">
  <img src="{esc(char.get('combat_image_url'))}" alt="" aria-hidden="true"/>
  <div class="shade" aria-hidden="true"></div>
  <div class="inner">
    <h2>{esc(char['name'])}</h2>
    <p>{esc(char['overview'] if 'overview' in char else char['description'])}</p>
    <p class="wr">{esc(pct(wr.get('win_rate')))} community win rate · {esc((wr.get('runs') or 0))} runs</p>
  </div>
</a>
"""
        )

    chart_json = json.dumps(chart)
    assert_no_em_dash(chart_json, "chart json")

    views = meta.get("ascension_views") or []
    by_codex = {v.get("id"): v for v in views}
    all_view = by_codex.get("all_asc") or {}
    a10_view = by_codex.get("a10") or {}
    view_lis = [
        (
            "<li><strong>All Ascensions</strong>, <strong>A0 to A4</strong>, "
            "<strong>A5 to A7</strong>, and <strong>A8 to A9</strong>: Spire Codex cards and relics on "
            f"<code>{esc(all_view.get('card_bracket') or 'standard:v0.111.1')}</code>; upgrades on "
            f"<code>{esc(all_view.get('upgrade_bracket') or 'standard')}</code>. "
            "Pick rates under consensus tiles use the selected STS2.fun Ascension tier "
            "(or overall pick rate for All Ascensions).</li>"
        ),
        (
            "<li><strong>A10+</strong>: Spire Codex cards, relics, and upgrades on "
            f"<code>{esc(a10_view.get('card_bracket') or 'standard:a10')}</code>. "
            "Consensus pick rates use the STS2.fun A10+ bucket. "
            f"{esc(a10_view.get('scope_summary') or '')}</li>"
        ),
    ]

    by_asc = community.get("by_ascension") or []
    asc_scope = community.get("by_ascension_scope") or (
        "Spire Codex community-stats by_ascension across all builds and modes."
    )

    body = f"""
<section class="cine-hero" id="top">
  <img class="bleed" src="{esc(characters[0].get('combat_image_url'))}" alt="" width="1600" height="900"/>
  <div class="veil" aria-hidden="true"></div>
  <div class="copy">
    <p class="badge">Patch {esc(meta.get('patch'))} · main branch</p>
    <h1>Slay the Spire 2<br/>Guides</h1>
    <p class="stand">Main-branch character strategy pages with Spire Codex community card, relic, and win-rate stats for {esc(meta.get('patch'))}.</p>
  </div>
</section>
<div class="reel" id="main">
  <section class="beat" id="chart">
    <h2 class="reveal">Character win rates by Ascension</h2>
    <p class="line reveal">{esc(chart.get('scope') or f"Win rate (%) for each main-branch character across Ascensions A0 to A10 on patch {meta.get('patch')}.")}</p>
    <div id="ascension-chart" class="reveal" data-chart='{esc(chart_json)}'></div>
  </section>

  <section class="beat" id="ascension-framing">
    <h2 class="reveal">Ascension filter on character pages</h2>
    <p class="line reveal">Each character page has one Ascension filter: All Ascensions, A0 to A4, A5 to A7, A8 to A9, and A10+. Spire Codex only publishes All Ascensions and Ascension 10 (<code>a10</code>) card or relic brackets. Mid-tier filters keep Spire Codex on All Ascensions and change the STS2.fun pick-rate line under consensus tiles.</p>
    <ul class="plain-list reveal">
      {''.join(view_lis) or '<li>No Ascension views configured in meta.json.</li>'}
    </ul>
  </section>

  {climbing_breakdown_html(ascensions, section_id="climbing")}

  <section class="beat" id="community-ascension">
    <h2 class="reveal">Community win rate by Ascension</h2>
    <p class="line reveal">{esc(asc_scope)}</p>
    <div class="table-wrap reveal">
      <table class="stat-table">
        <caption>Overall community win rate by Ascension (all characters in this sample)</caption>
        <thead>
          <tr><th scope="col">Ascension</th><th scope="col">Win rate</th><th scope="col">Runs</th></tr>
        </thead>
        <tbody>
          {ascension_table_rows(by_asc)}
        </tbody>
      </table>
    </div>
  </section>

  <section class="beat" id="characters">
    <h2 class="reveal">Characters</h2>
    <p class="line reveal">Five main-branch characters. Beta-only characters and modes are excluded.</p>
    <div class="char-grid reveal">{''.join(cards)}</div>
  </section>
  <section class="beat sources" id="sources">
    <h2>Sources and agreement method</h2>
    <p class="line">Character pages rank highest-agreement cards and relics across Spire Codex, STS2.fun, and Untapped.gg. Missing sources are skipped. No values are invented.</p>
    <p class="line">Avg impact is the simple mean of the available win-rate impact scores in percentage points from Spire Codex Lift, STS2.fun Causal, and Untapped.gg Run Impact. Those three metrics use slightly different baselines and samples. Hover the Avg impact line to see each source value. When A10+ is selected, Spire Codex Lift inside that mean uses the <code>standard:a10</code> bracket when available.</p>
    <ul>
      <li><a href="https://spire-codex.com/" target="_blank" rel="noopener">Spire Codex</a>: Lift / Win% / Pick% on <code>standard:v0.111.1</code> (All Ascensions) and <code>standard:a10</code> (A10+).</li>
      <li><a href="https://sts2.fun/cards" target="_blank" rel="noopener">STS2.fun</a>: Causal / Win% / Pick% from server-rendered HTML, plus card pick-rate buckets A0 to A4, A5 to A7, A8 to A9, and A10+.</li>
      <li><a href="https://sts2.untapped.gg/en/cards" target="_blank" rel="noopener">Untapped.gg</a>: Pick% and Run Impact from hydrated pages, scoped to Ascension 7 to 10.</li>
      <li>OpenAPI: <a href="https://spire-codex.com/openapi.json" target="_blank" rel="noopener">spire-codex.com/openapi.json</a>.</li>
    </ul>
  </section>
</div>
"""
    return page_shell(
        title="Slay the Spire 2 Guides",
        description="Main-branch STS2 character strategy guides with Spire Codex stats.",
        active="overview",
        depth=0,
        body=body,
        meta=meta,
    )


def view_strategy_blocks(char: dict, view: dict) -> str:
    m = view.get("metrics_meta") or {}
    name = char["name"]
    card_bracket = m.get("card_bracket") or "n/a"
    upgrade_bracket = m.get("upgrade_bracket") or "n/a"
    return f"""
  <section class="beat" id="drafting-{esc(view['id'])}">
    <h3 class="reveal section-sub">Card drafting priorities</h3>
    <p class="line reveal">Positive-Lift cards for {esc(name)} with the highest pick rate in each act. Bracket <code>{esc(card_bracket)}</code>.</p>
    <div class="cheat-punch reveal">
      {act_block('Act 1', view.get('act_priorities', {}).get('act1') or [])}
      {act_block('Act 2', view.get('act_priorities', {}).get('act2') or [])}
      {act_block('Act 3+', view.get('act_priorities', {}).get('act3') or [])}
    </div>
  </section>

  <section class="beat" id="top-lift-{esc(view['id'])}">
    <h3 class="reveal section-sub">Top cards by Lift</h3>
    <p class="line reveal">Character-color cards with the highest Lift in bracket <code>{esc(card_bracket)}</code>. Tap or click a card for details.</p>
    <div class="reveal">{list_cards(view.get('top_cards_by_lift') or [], 'No Lift sample for this Ascension view.')}</div>
  </section>

  <section class="beat" id="top-wr-{esc(view['id'])}">
    <h3 class="reveal section-sub">Top cards by Win%</h3>
    <p class="line reveal">Character-color cards with the highest win rate in the same sample.</p>
    <div class="reveal">{list_cards(view.get('top_cards_by_win_rate') or [], 'No win-rate sample for this Ascension view.')}</div>
  </section>

  <section class="beat" id="traps-{esc(view['id'])}">
    <h3 class="reveal section-sub">Trap cards to skip</h3>
    <p class="line reveal">Often picked character cards with low or negative Lift in this sample.</p>
    <div class="reveal">{list_cards(view.get('trap_cards') or [], 'No trap sample for this Ascension view.')}</div>
  </section>

  <section class="beat" id="relics-{esc(view['id'])}">
    <h3 class="reveal section-sub">Key relics</h3>
    <p class="line reveal">High-Lift relics in {esc(name)} runs. Bracket <code>{esc(m.get('relic_bracket') or card_bracket)}</code>.</p>
    <div class="relic-list reveal">{''.join(relic_row(r) for r in (view.get('key_relics') or [])[:8]) or '<p class="line">No relic sample.</p>'}</div>
  </section>

  <section class="beat" id="boss-relics-{esc(view['id'])}">
    <h3 class="reveal section-sub">Boss relic picks</h3>
    <p class="line reveal">Ancient relics with the highest Lift for this character in this Ascension view.</p>
    <div class="relic-list reveal">{''.join(relic_row(r) for r in (view.get('boss_relics') or [])) or '<p class="line">No Ancient relic sample.</p>'}</div>
  </section>

  <section class="beat" id="upgrades-{esc(view['id'])}">
    <h3 class="reveal section-sub">Upgrade priorities</h3>
    <p class="line reveal">Character-color cards with the highest smith Elo. Upgrade bracket <code>{esc(upgrade_bracket)}</code> (version parts unsupported by Spire Codex).</p>
    <div class="reveal">{list_cards(view.get('upgrade_priorities') or [], 'No upgrade sample.')}</div>
  </section>
"""


def build_character_page(meta: dict, bundle: dict, ascensions: dict) -> str:
    char = bundle["character"]
    slug = char["slug"]
    breakdown = bundle.get("ascension_breakdown") or {}
    views = breakdown.get("views") or []
    default_id = DEFAULT_FILTER_ID
    default_view = next((v for v in views if v["id"] == "all_asc"), views[0] if views else {})
    m = default_view.get("metrics_meta") or bundle.get("metrics_meta") or {}
    strategy_intro = (
        "One Ascension filter controls consensus pick rates and Spire Codex strategy tables. "
        "All Ascensions, A0 to A4, A5 to A7, and A8 to A9 keep Spire Codex on "
        f"<code>{esc(m.get('card_bracket') or 'standard:v0.111.1')}</code>. "
        "A10+ switches Spire Codex to <code>standard:a10</code>."
    )

    arch_html = []
    for arch in bundle.get("archetypes") or []:
        defs = ", ".join(esc(c.get("name")) for c in (arch.get("defining_cards") or [])[:3])
        wr = f"{pct(arch['win_rate'])} win rate · " if arch.get("win_rate") is not None else ""
        arch_html.append(
            f"""
<article class="arch-panel reveal">
  <div class="inner single">
    <div>
      <h3>{esc(arch.get('name'))}</h3>
      <p class="wr">{esc(wr)}{esc(arch.get('share'))}% share</p>
      <p class="plan">Core cards: {defs or 'see Spire Codex archetypes'}.</p>
    </div>
  </div>
</article>
"""
        )

    asc_series = (bundle.get("ascension_win_rates") or {}).get("series") or []
    asc_scope = (bundle.get("ascension_win_rates") or {}).get("scope") or ""

    views_by_id = {v["id"]: v for v in views}
    a10_cards = view_metric_index(views_by_id.get("a10") or {})
    a10_relics = view_metric_index(views_by_id.get("a10") or {}, relics=True)

    panels = []
    for view in views:
        selected = view["id"] == "all_asc"
        vm = view.get("metrics_meta") or {}
        label = "A10+" if view["id"] == "a10" else (view.get("label") or view["id"])
        panels.append(
            f"""
<div class="ascension-panel" role="tabpanel" id="panel-{esc(view['id'])}"
     aria-labelledby="tab-{esc(view['id'] if view['id'] != 'all_asc' else 'all_asc')}"
     data-ascension-panel="{esc(view['id'])}"
     {"hidden" if not selected else ""}>
  <h3 class="section-sub">{esc(label)} Spire Codex tables</h3>
  <p class="scope-note">{esc(view.get("scope_summary"))}</p>
  <p class="scope-meta">Sample: {esc(vm.get("character_runs") or 0)} {esc(char.get("name"))} seats · card bracket <code>{esc(vm.get("card_bracket"))}</code> · baseline win rate {esc(pct(vm.get("baseline_win_rate")))}</p>
  {view_strategy_blocks(char, view)}
</div>
"""
        )

    consensus = bundle.get("consensus") or {}
    filter_bar = f"""
  <section class="beat" id="ascension-filter">
    <h2 class="reveal">Ascension filter</h2>
    <p class="line reveal">{strategy_intro}</p>
    {ascension_filter_controls(default_id)}
  </section>
"""

    body = f"""
<section class="cine-hero short" id="top">
  <img class="bleed" src="{esc(char.get('combat_image_url'))}" alt="" width="1600" height="900"/>
  <div class="veil" aria-hidden="true"></div>
  <div class="copy">
    <p class="badge">Patch {esc(meta.get('patch'))} · main branch</p>
    <h1>{esc(char['name'])}</h1>
    <p class="stand">{esc(char.get('overview'))}</p>
    <p class="credit">{esc(pct(char.get('community_win_rate')))} community win rate · {esc(char.get('community_runs') or 0)} runs · default metrics on {esc(m.get('character_runs') or 0)} {esc(char.get('name'))} seats in <code>{esc(m.get('card_bracket'))}</code></p>
  </div>
</section>
<div class="reel" id="main">
  <section class="beat" id="overview">
    <h2 class="reveal">Overview</h2>
    <p class="line reveal">{esc(char.get('overview'))}</p>
  </section>

  <section class="beat" id="char-ascension-wr">
    <h2 class="reveal">Win rate by Ascension</h2>
    <p class="line reveal">{esc(asc_scope)}</p>
    <div class="table-wrap reveal">
      <table class="stat-table">
        <caption>{esc(char.get('name'))} community win rate by Ascension</caption>
        <thead>
          <tr><th scope="col">Ascension</th><th scope="col">Win rate</th><th scope="col">Runs</th></tr>
        </thead>
        <tbody>
          {ascension_table_rows(asc_series)}
        </tbody>
      </table>
    </div>
  </section>

  {climbing_breakdown_html(ascensions, section_id="climbing")}

  <section class="beat" id="archetypes">
    <h2 class="reveal">Core archetypes</h2>
    <p class="line reveal">{esc(bundle.get('archetypes_note') or 'Community archetypes from Spire Codex for this character. Win conditions follow the defining cards.')}</p>
    <div class="arch-stack">{''.join(arch_html) or '<p class="line">No archetype clusters available for this patch sample.</p>'}</div>
  </section>

  {filter_bar}

  <section class="beat" id="consensus">
    <h2 class="reveal">Highest-agreement picks</h2>
    <p class="line reveal">Top cards, traps, and relics ranked by agreement across Spire Codex, STS2.fun, and Untapped.gg. Each tile shows Avg impact and the pick rate for the Ascension filter above.</p>
    <h3 class="section-sub reveal">Consensus top cards</h3>
    <div class="reveal">{consensus_card_list((consensus.get('cards') or {}).get('top_cards') or [], 'No multi-source card agreement sample.', a10_index=a10_cards)}</div>
    <h3 class="section-sub reveal">Consensus trap cards</h3>
    <div class="reveal">{consensus_card_list((consensus.get('cards') or {}).get('trap_cards') or [], 'No multi-source trap agreement sample.', trap=True, a10_index=a10_cards)}</div>
    <h3 class="section-sub reveal">Consensus key relics</h3>
    <div class="reveal">{consensus_relic_list((consensus.get('relics') or {}).get('top_relics') or [], 'No multi-source relic agreement sample.', a10_index=a10_relics)}</div>
  </section>

  <section class="beat" id="ascension-strategy">
    <h2 class="reveal">Strategy by Ascension bracket</h2>
    <p class="line reveal">Spire Codex drafting tables follow the Ascension filter above.</p>
    {''.join(panels)}
  </section>

  <section class="beat sources" id="sources">
    <h2>Sources</h2>
    <ul>
      <li><a href="{esc(char.get('codex_url'))}" target="_blank" rel="noopener">Spire Codex character page</a></li>
      <li>Default card bracket <code>{esc(m.get('card_bracket'))}</code>; default upgrade bracket <code>{esc(m.get('upgrade_bracket'))}</code>; data through {esc(m.get('data_through'))}.</li>
      <li>Avg impact is the simple mean of available Spire Codex Lift, STS2.fun Causal, and Untapped.gg Run Impact scores in percentage points. Hover Avg impact for each source.</li>
    </ul>
  </section>
</div>
"""
    return page_shell(
        title=f"{char['name']} · STS2 Guides",
        description=char.get("overview") or f"{char['name']} strategy guide",
        active=slug,
        depth=1,
        body=body,
        meta=meta,
    )


def main() -> int:
    meta = load(DATA / "meta.json")
    characters = load(DATA / "characters.json")
    for char in characters:
        bundle = load(DATA / "characters" / f"{char['slug']}.json")
        char["overview"] = bundle["character"].get("overview") or char.get("description")

    community = load(DATA / "community_stats.json")
    chart = load(DATA / "winrate_by_ascension.json")
    ascensions = load(DATA / "ascensions.json")

    overview = build_overview(meta, characters, community, chart, ascensions)
    (DOCS / "index.html").write_text(overview, encoding="utf-8")

    for slug in MAIN_CHARACTERS:
        bundle = load(DATA / "characters" / f"{slug}.json")
        page = build_character_page(meta, bundle, ascensions)
        out = DOCS / slug / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page, encoding="utf-8")
        print(f"wrote {out.relative_to(ROOT)}")

    print(f"wrote {(DOCS / 'index.html').relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
