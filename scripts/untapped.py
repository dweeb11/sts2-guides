"""Scrape Untapped.gg STS2 card and relic stats after client render.

Untapped serves card/relic impact numbers via client-side hydration. Plain HTTP
HTML does not include Pick% / Run Impact values. This module uses Playwright
Chromium when available. If Playwright is missing, callers should soft-fail.
"""

from __future__ import annotations

import re
from typing import Any

BASE = "https://sts2.untapped.gg"
SCOPE_LABEL = "Ascension 7 to 10 (Untapped.gg card rewards scope)"


def _slug_to_id(slug: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", slug.strip().lower()).strip("_").upper()


def scrape_character_cards(character: str, timeout_ms: int = 120000) -> dict[str, Any]:
    from playwright.sync_api import sync_playwright

    url = f"{BASE}/en/cards/{character}"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(url, wait_until="networkidle", timeout=timeout_ms)
        page.wait_for_timeout(1500)
        rows = page.evaluate(
            """(character) => {
              const out = [];
              const seen = new Set();
              const anchors = [...document.querySelectorAll('a[href*="/en/cards/' + character + '/"]')];
              for (const a of anchors) {
                const href = a.getAttribute('href') || '';
                const m = href.match(new RegExp('/en/cards/' + character + '/([^/?#]+)'));
                if (!m) continue;
                const slug = m[1];
                if (seen.has(slug)) continue;
                seen.add(slug);
                const text = (a.innerText || '').replace(/\\s+/g, ' ').trim();
                const pick = text.match(/Pick\\s*(\\d+)%/i);
                const run = text.match(/Run\\s*([+\\-]?\\d+)%/i);
                const nameEl = a.querySelector('[aria-label]');
                const name = nameEl ? nameEl.getAttribute('aria-label') : slug;
                out.push({
                  slug,
                  name,
                  pick_rate: pick ? Number(pick[1]) : null,
                  run_impact: run ? Number(run[1]) : null,
                });
              }
              return out;
            }""",
            character,
        )
        browser.close()

    cards = []
    for row in rows:
        cards.append(
            {
                "id": _slug_to_id(row["slug"]),
                "slug": row["slug"],
                "name": row.get("name") or row["slug"],
                "pick_rate": row.get("pick_rate"),
                "run_impact": row.get("run_impact"),
                "source": "untapped.gg",
                "scope": SCOPE_LABEL,
            }
        )
    return {
        "character": character,
        "url": url,
        "scope": SCOPE_LABEL,
        "cards": cards,
    }


def scrape_character_relics(character: str, timeout_ms: int = 120000) -> dict[str, Any]:
    from playwright.sync_api import sync_playwright

    url = f"{BASE}/en/relics/{character}"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(url, wait_until="networkidle", timeout=timeout_ms)
        for _ in range(8):
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            page.wait_for_timeout(250)
        rows = page.evaluate(
            """() => {
              const out = [];
              const seen = new Set();
              const nodes = [...document.querySelectorAll('div,li,article,a')];
              for (const el of nodes) {
                if (el.children.length > 14) continue;
                const t = (el.innerText || '').trim();
                if (!t || t.length > 360 || t.length < 20) continue;
                const m = t.match(/^([^\\n]+)\\n(?:·\\n)?([\\s\\S]*?)\\n([+\\-]\\d+%)\\n(\\d+%)\\n([\\d,]+)\\s*$/);
                if (!m) continue;
                const name = m[1].trim();
                if (seen.has(name)) continue;
                seen.add(name);
                out.push({
                  name,
                  run_impact: Number(m[3].replace('%','')),
                  bought_pct: Number(m[4].replace('%','')),
                  offered: Number(m[5].replace(/,/g,'')),
                });
              }
              return out;
            }"""
        )
        browser.close()

    relics = []
    for row in rows:
        name = row["name"]
        relics.append(
            {
                "id": _slug_to_id(name),
                "name": name,
                "run_impact": row.get("run_impact"),
                "bought_pct": row.get("bought_pct"),
                "offered": row.get("offered"),
                "source": "untapped.gg",
                "scope": SCOPE_LABEL,
            }
        )
    return {
        "character": character,
        "url": url,
        "scope": SCOPE_LABEL,
        "relics": relics,
    }
