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
EM_DASH = re.compile(r"(?:—)|(?:–)|(?:&#8212;)|(?:&mdash;)|(?:&#x2014;)|(?<!\S)--(?!\S)")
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
        chars = json.loads((DOCS / "data" / "characters.json").read_text(encoding="utf-8"))
        slugs = {c["slug"] for c in chars}
        self.assertEqual(slugs, MAIN)
        for slug in MAIN:
            bundle = json.loads((DOCS / "data" / "characters" / f"{slug}.json").read_text(encoding="utf-8"))
            self.assertIn("top_cards_by_lift", bundle)
            self.assertTrue(bundle["top_cards_by_lift"], slug)

    def test_zero_em_dashes(self):
        paths = list(DOCS.rglob("*")) + [SKILL, ROOT / "README.md"]
        for path in paths:
            if not path.is_file():
                continue
            if path.suffix.lower() not in {".html", ".md", ".css", ".js", ".json", ".txt"}:
                continue
            if "node_modules" in path.parts:
                continue
            text = path.read_text(encoding="utf-8")
            # Allow CSS/JS decrement operators and HTML comments elsewhere; ban dash punctuation.
            if path.suffix.lower() in {".css", ".js"}:
                bad = re.search(r"(?:—)|(?:–)|(?:&mdash;)|(?:&#8212;)|(?:&#x2014;)", text)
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

    def test_nav_and_local_asset_links(self):
        for page in [DOCS / "index.html"] + [DOCS / s / "index.html" for s in MAIN]:
            text = page.read_text(encoding="utf-8")
            depth = 0 if page.name == "index.html" and page.parent == DOCS else 1
            prefix = "../" * depth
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
