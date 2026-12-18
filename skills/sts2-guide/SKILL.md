---
name: sts2-guide
description: Build and maintain the Slay the Spire 2 strategy guide site from Spire Codex public data. Main-branch characters only, Style D cinematic pages under docs/, GitHub Pages at /sts2-guides/.
version: 1.0.0
author: dweeb11
license: MIT
metadata:
  hermes:
    tags: [sts2, slay-the-spire, guides, spire-codex]
    related_skills: []
---

# STS2 Guide Builder

Public recipe for https://dweeb11.github.io/sts2-guides/. Scripts own the numbers. Agents own plain teaching copy and visual QA.

## Scope

- **Patch:** main branch only. Current guide patch is `v0.111.1` (Major Update #3).
- **Characters:** Ironclad, Silent, Regent, Necrobinder, Defect.
- **Excluded until main:** The Fool, Blitz, Dread, and any beta-only cards or modes.
- **Host:** GitHub Pages from `docs/` on `main`.

## Writing style (hard rules)

1. Short, plain, literal copy. Say what each page, section, and button actually is.
2. Never use em dashes anywhere in HTML, copy, headings, titles, README, or this skill (Unicode U+2014, U+2013, HTML mdash entities, or bare `--` used as a dash). Prefer periods, colons, commas, parentheses, or a spaced hyphen (` - `).
3. No marketing taglines, zingers, punchy slogans, filler imperatives, fake first-person player banter, or cryptic shorthand.
4. Keep all UI copy generic. Never personalize to an individual reader.
5. Never fabricate stats. Every Win%, Pick%, Lift, Ascension series, and act pick rate must come from Spire Codex JSON.

## Layout rules (hard rules)

1. Style D cinematic: dark charcoal/black default, Kreon display + Plus Jakarta Sans body type, phone-first.
2. Keep a small `Dark` / `Light` toggle in the header, separate from content controls.
3. Top site navigation is destinations only: Overview, Ironclad, Silent, Regent, Necrobinder, Defect. Never mix in-page filter buttons into that nav.
4. Card art tiles use clean rounded corners on a transparent frame. No black sleeve bleed and no boxed caption artifacts. Captions sit below the image.
5. Prefer SVG/Canvas charts over walls of tables for win-rate visuals.
6. Include the handwritten tag `AI-assisted, not AI-certified` and footer line `Agentic built guides`.

## Repo map

```
docs/index.html                 # Overview
docs/<character>/index.html     # One page per main-branch character
docs/assets/style.css           # Style D tokens + layout
docs/assets/fx.css / fx.js      # Reveal + card tilt
docs/assets/site.js             # Theme, previews, ascension chart
docs/data/                      # Cached Spire Codex JSON (committed)
scripts/refresh_data.py         # Fetch + cache
scripts/build_site.py           # Generate static HTML
skills/sts2-guide/SKILL.md      # This file
tests/test_site.py              # Smoke tests
```

## Data pipeline

```bash
python3 scripts/refresh_data.py
python3 scripts/build_site.py
python3 -m unittest tests.test_site -v
```

### Spire Codex endpoints used

| Endpoint | Use |
|---|---|
| `/api/characters` | HP, starting relic, descriptions, images |
| `/api/cards` | Card text, rarity, color, `image_url_card` CDN faces |
| `/api/relics` | Relic text, rarity, images |
| `/api/runs/community-stats` | Overall and per-character run counts / win rates |
| `/api/runs/metrics/cards?character=&bracket=v0.111.1` | Lift, Win%, Pick%, act pick rates |
| `/api/runs/metrics/relics?character=&bracket=v0.111.1` | Relic Lift / Win% |
| `/api/runs/metrics/upgrades?character=&bracket=a10` | Smith priorities (version brackets unsupported) |
| `/api/runs/archetypes` | Core archetypes and defining cards |
| `/api/charts/winrate-by-ascension?split=character&build_id=v0.111.1` | Overview chart |
| `/api/beta/version`, `/api/runs/versions` | Confirm beta vs main versions |
| `/openapi.json` | Schema discovery |

Card faces: prefer `image_url_card` from the API (`https://cdn.spire-codex.com/cards-full/stable/...`). Character combat art: `https://cdn.spire-codex.com/characters/combat_<slug>.webp`.

### Character page sections

1. One-sentence overview with starting HP and relic
2. Core archetypes and win conditions
3. Act 1 / Act 2 / Act 3+ drafting priorities
4. Top cards by Lift and by Win% (tap/click preview)
5. Trap cards to skip
6. Key relics and Ancient (boss-style) relic picks
7. Upgrade priorities

## Verification

- [ ] `refresh_data.py` and `build_site.py` run cleanly
- [ ] `tests/test_site.py` passes
- [ ] Zero em dashes across `docs/` and `SKILL.md`
- [ ] No Fool / Blitz / Dread leakage on pages
- [ ] Desktop + mobile screenshots of Overview and at least one character page
- [ ] Card tiles show real art without black bleed
- [ ] Site nav stays separate from any in-page controls
