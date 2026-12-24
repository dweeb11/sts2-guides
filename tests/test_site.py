#!/usr/bin/env python3
"""Smoke tests for the STS2 guides static site."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
SKILL = ROOT / "skills" / "sts2-guide" / "SKILL.md"

MAIN = {"ironclad", "silent", "regent", "necrobinder", "defect"}
BETA = {"fool", "blitz", "dread"}
EM_DASH = re.compile(
    r"(?:\u2014)|(?:\u2013)|(?:&#8212;)|(?:&mdash;)|(?:&#x2014;)|(?<!\S)--(?!\S)"
)
HREF = re.compile(r'href="([^"]+)"')
SRC = re.compile(r'src="([^"]+)"')


class SiteTests(unittest.TestCase):
    def test_required_pages_exist(self):
        self.assertTrue((DOCS / "index.html").is_file())
        for slug in MAIN:
            self.assertTrue((DOCS / slug / "index.html").is_file(), slug)
        self.assertTrue((DOCS / "assets" / "style.css").is_file())
        self.assertTrue((DOCS / "assets" / "site.js").is_file())
        self.assertTrue(SKILL.is_file())

    def test_data_json_valid(self):
        meta = json.loads((DOCS / "data" / "meta.json").read_text(encoding="utf-8"))
        self.assertEqual(meta.get("patch"), "v0.111.1")
        views = meta.get("ascension_views") or []
        view_ids = {v.get("id") for v in views}
        self.assertEqual(view_ids, {"all_asc", "a10"})
        chars = json.loads((DOCS / "data" / "characters.json").read_text(encoding="utf-8"))
        slugs = {c["slug"] for c in chars}
        self.assertEqual(slugs, MAIN)
        for slug in MAIN:
            bundle = json.loads((DOCS / "data" / "characters" / f"{slug}.json").read_text(encoding="utf-8"))
            self.assertIn("top_cards_by_lift", bundle)
            self.assertTrue(bundle["top_cards_by_lift"], slug)
            breakdown = bundle.get("ascension_breakdown") or {}
            self.assertEqual(breakdown.get("default_view"), "all_asc")
            by_id = {v["id"]: v for v in breakdown.get("views") or []}
            self.assertEqual(set(by_id), {"all_asc", "a10"})
            for view_id, view in by_id.items():
                self.assertTrue(view.get("top_cards_by_lift"), f"{slug}/{view_id}")
                self.assertIn("card_bracket", view.get("metrics_meta") or {})
                self.assertIn("scope_summary", view)
            series = (bundle.get("ascension_win_rates") or {}).get("series") or []
            self.assertGreaterEqual(len(series), 11, slug)

    def test_zero_em_dashes(self):
        paths = (
            list(DOCS.rglob("*"))
            + list((ROOT / "scripts").rglob("*"))
            + list((ROOT / "tests").rglob("*"))
            + [SKILL, ROOT / "README.md"]
        )
        for path in paths:
            if not path.is_file():
                continue
            if path.suffix.lower() not in {
                ".html",
                ".md",
                ".css",
                ".js",
                ".json",
                ".txt",
                ".py",
            }:
                continue
            if "node_modules" in path.parts:
                continue
            text = path.read_text(encoding="utf-8")
            # Allow CSS/JS decrement operators. Python scrubbers may mention HTML
            # entity names when stripping them from upstream data.
            suffix = path.suffix.lower()
            if suffix in {".css", ".js"}:
                bad = re.search(r"[\u2014\u2013]", text)
            elif suffix == ".py":
                bad = re.search(r"[\u2014\u2013]|(?<!\S)--(?!\S)", text)
            else:
                bad = EM_DASH.search(text)
            self.assertIsNone(bad, f"em dash-like token in {path.relative_to(ROOT)}")

    def test_no_beta_character_leakage_in_pages(self):
        pages = [DOCS / "index.html"] + [DOCS / s / "index.html" for s in MAIN]
        for page in pages:
            text = page.read_text(encoding="utf-8").lower()
            self.assertNotIn("the fool", text)
            self.assertNotIn(">fool<", text)
            self.assertNotIn("/fool/", text)
            self.assertNotIn("blitz", text)
            self.assertNotIn("dread", text)

    def test_ascension_ui_present(self):
        overview = (DOCS / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="ascension-framing"', overview)
        self.assertIn("standard:v0.111.1", overview)
        self.assertIn("standard:a10", overview)
        self.assertIn('id="community-ascension"', overview)
        self.assertIn('id="ascension-chart"', overview)
        self.assertIn('id="climbing"', overview)
        self.assertIn("Climbing A1 through A10", overview)
        self.assertIn("Swarming Elites", overview)
        self.assertIn("Double Boss", overview)
        self.assertNotIn("(`a10`)", overview)
        self.assertIn("<code>a10</code>", overview)
        self.assertIn("Sources and agreement method", overview)
        self.assertIn("Avg impact", overview)
        self.assertIn("simple mean", overview)
        self.assertIn("STS2.fun", overview)
        self.assertIn("Untapped.gg", overview)
        self.assertIn("A0 to A4", overview)
        self.assertIn("A10+", overview)

        asc = json.loads((DOCS / "data" / "ascensions.json").read_text(encoding="utf-8"))
        climbing = asc.get("climbing") or []
        self.assertEqual(len(climbing), 10)
        self.assertEqual(climbing[0].get("level"), 1)
        self.assertEqual(climbing[-1].get("level"), 10)
        for row in climbing:
            self.assertTrue(row.get("name"))
            self.assertTrue(row.get("description"))
            self.assertTrue(row.get("climbing_note"))
            self.assertNotIn("[gold]", row.get("description") or "")

        self.assertTrue((DOCS / "data" / "sources" / "sts2fun.json").is_file())
        self.assertTrue((DOCS / "data" / "sources" / "untapped.json").is_file())

        for slug in MAIN:
            text = (DOCS / slug / "index.html").read_text(encoding="utf-8")
            bundle = json.loads((DOCS / "data" / "characters" / f"{slug}.json").read_text(encoding="utf-8"))
            self.assertIn("consensus", bundle)
            self.assertTrue(bundle["consensus"]["cards"]["top_cards"], slug)
            self.assertIn('id="consensus"', text)
            self.assertIn("Highest-agreement picks", text)
            self.assertIn("Avg impact", text)
            self.assertIn("data-avg-impact", text)
            self.assertIn("data-tier-pick", text)
            self.assertIn('id="ascension-filter"', text)
            self.assertIn('aria-label="Ascension filter"', text)
            self.assertIn('data-ascension-view="all_asc"', text)
            self.assertIn('data-ascension-view="a0_a4"', text)
            self.assertIn('data-ascension-view="a5_a7"', text)
            self.assertIn('data-ascension-view="a8_a9"', text)
            self.assertIn('data-ascension-view="a10"', text)
            self.assertIn(">All Ascensions<", text)
            self.assertIn(">A0 to A4<", text)
            self.assertIn(">A5 to A7<", text)
            self.assertIn(">A8 to A9<", text)
            self.assertIn(">A10+<", text)
            self.assertNotIn("agree-badge", text)
            self.assertNotIn("/3 sources", text)
            self.assertNotIn("/2 sources", text)
            self.assertNotIn("Badges show exact sources", text)
            self.assertNotIn("STS2.fun pick rates:", text)
            self.assertNotIn(" · STS2.fun Causal ", text)
            self.assertIn('id="ascension-strategy"', text)
            self.assertEqual(text.count('role="tablist"'), 1, slug)
            self.assertIn('id="climbing"', text)
            self.assertIn("Swarming Elites", text)
            self.assertNotIn("(`a10`)", text)
            self.assertNotIn("They are page filters, not site navigation.", text)
            self.assertNotIn("All Ascensions (A0 to A10)", text)
            self.assertNotIn(">Ascension 10<", text)
            # Ascension controls must not live inside the site destination nav.
            nav_chunk = text.split("<nav aria-label=\"Site\">", 1)[1].split("</nav>", 1)[0]
            self.assertNotIn("data-ascension-view", nav_chunk)
            self.assertIn('id="char-ascension-wr"', text)

    def test_sticky_header_is_opaque(self):
        css = (DOCS / "assets" / "style.css").read_text(encoding="utf-8")
        self.assertIn("background: var(--bg);", css)
        self.assertNotIn("background: var(--nav-fade);", css)

    def test_nav_and_local_asset_links(self):
        for page in [DOCS / "index.html"] + [DOCS / s / "index.html" for s in MAIN]:
            text = page.read_text(encoding="utf-8")
            for href in HREF.findall(text):
                if href.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                target = (page.parent / href).resolve()
                self.assertTrue(target.exists(), f"broken href {href} on {page}")
            for src in SRC.findall(text):
                if src.startswith(("http://", "https://", "data:")):
                    continue
                target = (page.parent / src).resolve()
                self.assertTrue(target.exists(), f"broken src {src} on {page}")
            self.assertIn('id="theme-dark"', text)
            self.assertIn('id="theme-light"', text)
            self.assertIn("Agentic built guides", text)
            self.assertIn("AI-assisted, not AI-certified", text)
            # Site nav destinations present and separate from filter controls.
            self.assertIn("Overview", text)
            for slug in MAIN:
                self.assertIn(slug.title(), text)


if __name__ == "__main__":
    unittest.main()
