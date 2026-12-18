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


def build_overview(meta: dict, characters: list, community: dict, chart: dict) -> str:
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
    <p class="line reveal">Win rate (%) for each main-branch character across Ascensions A0 to A10 on patch {esc(meta.get('patch'))}.</p>
    <div id="ascension-chart" class="reveal" data-chart='{esc(chart_json)}'></div>
  </section>
  <section class="beat" id="characters">
    <h2 class="reveal">Characters</h2>
    <p class="line reveal">Five main-branch characters. Beta-only characters and modes are excluded.</p>
    <div class="char-grid reveal">{''.join(cards)}</div>
  </section>
  <section class="beat sources" id="sources">
    <h2>Sources</h2>
    <ul>
      <li><a href="https://spire-codex.com/" target="_blank" rel="noopener">Spire Codex</a> public API and community run stats.</li>
      <li>OpenAPI: <a href="https://spire-codex.com/openapi.json" target="_blank" rel="noopener">spire-codex.com/openapi.json</a>.</li>
    </ul>
  </section>
</div>
"""
    # overview field not on characters.json - load from character bundles
    return page_shell(
        title="Slay the Spire 2 Guides",
        description="Main-branch STS2 character strategy guides with Spire Codex stats.",
        active="overview",
        depth=0,
        body=body,
        meta=meta,
    )


def build_character_page(meta: dict, bundle: dict) -> str:
    char = bundle["character"]
    slug = char["slug"]
    m = bundle.get("metrics_meta") or {}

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

    body = f"""
<section class="cine-hero short" id="top">
  <img class="bleed" src="{esc(char.get('combat_image_url'))}" alt="" width="1600" height="900"/>
  <div class="veil" aria-hidden="true"></div>
  <div class="copy">
    <p class="badge">Patch {esc(meta.get('patch'))} · main branch</p>
    <h1>{esc(char['name'])}</h1>
    <p class="stand">{esc(char.get('overview'))}</p>
    <p class="credit">{esc(pct(char.get('community_win_rate')))} community win rate · {esc(char.get('community_runs') or 0)} runs · metrics on {esc(m.get('character_runs') or 0)} {esc(char.get('name'))} seats in {esc(m.get('bracket'))}</p>
  </div>
</section>
<div class="reel" id="main">
  <section class="beat" id="overview">
    <h2 class="reveal">Overview</h2>
    <p class="line reveal">{esc(char.get('overview'))}</p>
  </section>

  <section class="beat" id="archetypes">
    <h2 class="reveal">Core archetypes</h2>
    <p class="line reveal">Community archetypes from Spire Codex for this character. Win conditions follow the defining cards.</p>
    <div class="arch-stack">{''.join(arch_html) or '<p class="line">No archetype clusters available for this patch sample.</p>'}</div>
  </section>

  <section class="beat" id="drafting">
    <h2 class="reveal">Card drafting priorities</h2>
    <p class="line reveal">Positive-Lift {esc(char['name'])} cards with the highest pick rate in each act on patch {esc(meta.get('patch'))}.</p>
    <div class="cheat-punch reveal">
      {act_block('Act 1', bundle.get('act_priorities', {}).get('act1') or [])}
      {act_block('Act 2', bundle.get('act_priorities', {}).get('act2') or [])}
      {act_block('Act 3+', bundle.get('act_priorities', {}).get('act3') or [])}
    </div>
  </section>

  <section class="beat" id="top-lift">
    <h2 class="reveal">Top cards by Lift</h2>
    <p class="line reveal">Character-color cards with the highest Lift. Tap or click a card for details.</p>
    <div class="reveal">{list_cards(bundle.get('top_cards_by_lift') or [], 'No Lift sample for this character.')}</div>
  </section>

  <section class="beat" id="top-wr">
    <h2 class="reveal">Top cards by Win%</h2>
    <p class="line reveal">Character-color cards with the highest win rate in the same sample.</p>
    <div class="reveal">{list_cards(bundle.get('top_cards_by_win_rate') or [], 'No win-rate sample for this character.')}</div>
  </section>

  <section class="beat" id="traps">
    <h2 class="reveal">Trap cards to skip</h2>
    <p class="line reveal">Often picked character cards with low or negative Lift in this sample.</p>
    <div class="reveal">{list_cards(bundle.get('trap_cards') or [], 'No trap sample for this character.')}</div>
  </section>

  <section class="beat" id="relics">
    <h2 class="reveal">Key relics</h2>
    <p class="line reveal">High-Lift relics in {esc(char['name'])} runs on patch {esc(meta.get('patch'))}.</p>
    <div class="relic-list reveal">{''.join(relic_row(r) for r in (bundle.get('key_relics') or [])[:8]) or '<p class="line">No relic sample.</p>'}</div>
  </section>

  <section class="beat" id="boss-relics">
    <h2 class="reveal">Boss relic picks</h2>
    <p class="line reveal">Ancient relics with the highest Lift for this character. These are the main boss-relic style options.</p>
    <div class="relic-list reveal">{''.join(relic_row(r) for r in (bundle.get('boss_relics') or [])) or '<p class="line">No Ancient relic sample.</p>'}</div>
  </section>

  <section class="beat" id="upgrades">
    <h2 class="reveal">Upgrade priorities</h2>
    <p class="line reveal">Character-color cards with the highest smith Elo at Ascension 10.</p>
    <div class="reveal">{list_cards(bundle.get('upgrade_priorities') or [], 'No upgrade sample.')}</div>
  </section>

  <section class="beat sources" id="sources">
    <h2>Sources</h2>
    <ul>
      <li><a href="{esc(char.get('codex_url'))}" target="_blank" rel="noopener">Spire Codex character page</a></li>
      <li>Metrics bracket {esc(m.get('bracket'))}; upgrades bracket a10; data through {esc(m.get('data_through'))}.</li>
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
    # Attach overview from per-character bundles for overview cards.
    for char in characters:
        bundle = load(DATA / "characters" / f"{char['slug']}.json")
        char["overview"] = bundle["character"].get("overview") or char.get("description")

    community = load(DATA / "community_stats.json")
    chart = load(DATA / "winrate_by_ascension.json")

    overview = build_overview(meta, characters, community, chart)
    # Rebuild overview with attached overviews
    # Fix char cards to use overview - rebuild body section by regenerating
    overview = build_overview(meta, characters, community, chart)
    (DOCS / "index.html").write_text(overview, encoding="utf-8")

    for slug in MAIN_CHARACTERS:
        bundle = load(DATA / "characters" / f"{slug}.json")
        page = build_character_page(meta, bundle)
        out = DOCS / slug / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page, encoding="utf-8")
        print(f"wrote {out.relative_to(ROOT)}")

    print(f"wrote { (DOCS / 'index.html').relative_to(ROOT) }")
    return 0


if __name__ == "__main__":
    # Fix act_block - I left a buggy first version. Clean it before import-time issues.
    sys.exit(main())
