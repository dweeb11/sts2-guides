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
FORBIDDEN = re.compile(r"(?:—)|(?:–)|(?:&#8212;)|(?:&mdash;)|(?:&#x2014;)", re.I)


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


def source_metric_bits(sources: dict) -> str:
    bits = []
    for key in ("spire_codex", "sts2fun", "untapped"):
        src = (sources or {}).get(key)
        if not src:
            continue
        label = src.get("label") or key
        metric = src.get("metric") or ""
        value = src.get("value")
        if value is None:
            bits.append(f"{label}: n/a")
            continue
        if metric.lower() == "lift" or metric.lower() == "causal" or metric.lower() == "run impact":
            bits.append(f"{label} {metric} {float(value):+.1f}")
        else:
            bits.append(f"{label} {metric} {value}")
    return " · ".join(bits)


def consensus_card_tile(card: dict, *, trap: bool = False) -> str:
    agreement = card.get("agreement") or {}
    badge = agreement.get("trap_badge" if trap else "badge") or ""
    present = agreement.get("present") or 0
    metrics = source_metric_bits(card.get("sources") or {})
    asc = card.get("sts2fun_asc_pick_rates") or []
    asc_line = ""
    if asc:
        parts = []
        for bucket in asc:
            rate = bucket.get("pick_rate")
            if rate is None:
                continue
            parts.append(f"{bucket.get('label')}: {pct(rate)}")
        if parts:
            asc_line = f'<span class="asc-mini">STS2.fun pick rates: {esc(" · ".join(parts))}</span>'
    base = card_tile(card, caption=metrics or None)
    return f"""
<div class="consensus-tile">
  <p class="agree-badge" data-present="{esc(present)}">{esc(badge)}</p>
  {base}
  {asc_line}
</div>
"""


def consensus_card_list(items: list, empty: str, *, trap: bool = False) -> str:
    if not items:
        return f'<p class="line">{esc(empty)}</p>'
    tiles = "".join(consensus_card_tile(c, trap=trap) for c in items)
    return f'<div class="face-row consensus-row tilt-scene">{tiles}</div>'


def consensus_relic_list(items: list, empty: str) -> str:
    if not items:
        return f'<p class="line">{esc(empty)}</p>'
    blocks = []
    for relic in items:
        agreement = relic.get("agreement") or {}
        badge = agreement.get("badge") or ""
        metrics = source_metric_bits(relic.get("sources") or {})
        blocks.append(
            f"""
<div class="consensus-relic">
  <p class="agree-badge">{esc(badge)}</p>
  {relic_row(relic)}
  <p class="sub source-metrics">{esc(metrics)}</p>
</div>
"""
        )
    return f'<div class="relic-list">{"".join(blocks)}</div>'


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
    view_lis = []
    for view in views:
        view_lis.append(
            f"<li><strong>{esc(view.get('label'))}</strong>: cards and relics on "
            f"<code>{esc(view.get('card_bracket'))}</code>; upgrades on "
            f"<code>{esc(view.get('upgrade_bracket'))}</code>. {esc(view.get('scope_summary'))}</li>"
        )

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
    <h2 class="reveal">Ascension brackets used on character pages</h2>
    <p class="line reveal">Spire Codex card and relic metrics support All Ascensions (A0 to A10) and Ascension 10 (<code>a10</code>). There are no A0 through A9 card or relic brackets. Each character page switches card priorities, trap cards, relics, and upgrades between those two scopes.</p>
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
    <p class="line">Character pages rank highest-agreement cards and relics across independent sources. Missing sources are omitted from the badge denominator. No values are invented.</p>
    <ul>
      <li><a href="https://spire-codex.com/" target="_blank" rel="noopener">Spire Codex</a>: Lift / Win% / Pick% on <code>standard:v0.111.1</code> (All Ascensions) and <code>standard:a10</code> (Ascension 10).</li>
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
    default_id = breakdown.get("default_view") or (views[0]["id"] if views else "all_asc")
    default_view = next((v for v in views if v["id"] == default_id), views[0] if views else {})
    m = default_view.get("metrics_meta") or bundle.get("metrics_meta") or {}
    strategy_intro = breakdown.get("note") or (
        "Switch between All Ascensions (A0 to A10) and Ascension 10 below. "
        "Spire Codex does not publish separate A0 through A9 card or relic brackets."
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

    tab_buttons = []
    panels = []
    for view in views:
        selected = view["id"] == default_id
        vm = view.get("metrics_meta") or {}
        tab_buttons.append(
            f'<button type="button" role="tab" id="tab-{esc(view["id"])}" '
            f'data-ascension-view="{esc(view["id"])}" '
            f'aria-controls="panel-{esc(view["id"])}" '
            f'aria-selected="{"true" if selected else "false"}">'
            f'{esc(view.get("button_label") or view.get("label"))}</button>'
        )
        panels.append(
            f"""
<div class="ascension-panel" role="tabpanel" id="panel-{esc(view['id'])}"
     aria-labelledby="tab-{esc(view['id'])}"
     data-ascension-panel="{esc(view['id'])}"
     {"hidden" if not selected else ""}>
  <p class="scope-note">{esc(view.get("scope_summary"))}</p>
  <p class="scope-meta">Sample: {esc(vm.get("character_runs") or 0)} {esc(char.get("name"))} seats · card bracket <code>{esc(vm.get("card_bracket"))}</code> · baseline win rate {esc(pct(vm.get("baseline_win_rate")))}</p>
  {view_strategy_blocks(char, view)}
</div>
"""
        )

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

  <section class="beat" id="consensus">
    <h2 class="reveal">Highest-agreement picks</h2>
    <p class="line reveal">{esc((bundle.get('consensus') or {}).get('sources_note') or 'Cross-source agreement across Spire Codex, STS2.fun, and Untapped.gg.')}</p>
    <p class="line reveal">{esc(((bundle.get('consensus') or {}).get('cards') or {}).get('methodology') or '')}</p>
    <h3 class="section-sub reveal">Consensus top cards</h3>
    <div class="reveal">{consensus_card_list(((bundle.get('consensus') or {}).get('cards') or {}).get('top_cards') or [], 'No multi-source card agreement sample.')}</div>
    <h3 class="section-sub reveal">Consensus trap cards</h3>
    <div class="reveal">{consensus_card_list(((bundle.get('consensus') or {}).get('cards') or {}).get('trap_cards') or [], 'No multi-source trap agreement sample.', trap=True)}</div>
    <h3 class="section-sub reveal">Consensus key relics</h3>
    <div class="reveal">{consensus_relic_list(((bundle.get('consensus') or {}).get('relics') or {}).get('top_relics') or [], 'No multi-source relic agreement sample.')}</div>
  </section>

  <section class="beat" id="ascension-strategy">
    <h2 class="reveal">Strategy by Ascension bracket</h2>
    <p class="line reveal">{esc(strategy_intro)}</p>
    <div class="ascension-controls reveal" role="tablist" aria-label="Ascension view">
      {''.join(tab_buttons)}
    </div>
    {''.join(panels)}
  </section>

  <section class="beat sources" id="sources">
    <h2>Sources</h2>
    <ul>
      <li><a href="{esc(char.get('codex_url'))}" target="_blank" rel="noopener">Spire Codex character page</a></li>
      <li>Default card bracket <code>{esc(m.get('card_bracket'))}</code>; default upgrade bracket <code>{esc(m.get('upgrade_bracket'))}</code>; data through {esc(m.get('data_through'))}.</li>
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
