---
name: sts2-guide
description: Build and maintain the Slay the Spire 2 strategy guide site from Spire Codex public data. Main-branch characters only, Style D cinematic pages under docs/, GitHub Pages at /sts2-guides/.
version: 1.1.0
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
4. Ascension view controls live in the page body (tablist under Strategy by Ascension bracket). Keep them visually and structurally separate from the top destination nav.
5. Card art tiles use clean rounded corners on a transparent frame. No black sleeve bleed and no boxed caption artifacts. Captions sit below the image.
6. Prefer SVG/Canvas charts over walls of tables for win-rate visuals.
7. Include the handwritten tag `AI-assisted, not AI-certified` and footer line `Agentic built guides`.

## Repo map

```
docs/index.html                 # Overview
docs/<character>/index.html     # One page per main-branch character
docs/assets/style.css           # Style D tokens + layout
docs/assets/fx.css / fx.js      # Reveal + card tilt
docs/assets/site.js             # Theme, previews, Ascension tabs, chart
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

Refresh needs network access to Spire Codex and STS2.fun. Untapped.gg scrape needs Playwright Chromium (`pip install playwright && python3 -m playwright install chromium`). If Playwright is missing, refresh still completes with Spire Codex + STS2.fun and records the Untapped gap in `docs/data/sources/untapped.json`.

### Multi-source agreement

| Source | What we use | Scope label |
|---|---|---|
| Spire Codex | Lift, Win%, Pick%, act picks, upgrades, archetypes, A0 to A10 win charts | All Ascensions `standard:v0.111.1` and Ascension 10 `standard:a10` |
| STS2.fun | Causal, Win%, Pick%, `data-asc-data` buckets | Card buckets A0 to A4, A5 to A7, A8 to A9, A10+ from server HTML |
| Untapped.gg | Pick%, Run Impact (cards); Run Impact / Bought% / Offered (relics) | Ascension 7 to 10 hydrated pages |

Character pages rank cards and relics by cross-source agreement. Each consensus tile shows one `Avg impact` line (simple mean of available Spire Codex Lift, STS2.fun Causal, and Untapped.gg Run Impact scores in percentage points; hover for per-source values) plus the pick rate for the selected Ascension filter tier. Missing sources are skipped. Never invent a value for a missing source.

Cached raw extracts live under `docs/data/sources/` (`sts2fun.json`, `untapped.json`). Matching uses card/relic ids first, then normalized names.

### Spire Codex endpoints used

| Endpoint | Use |
|---|---|
| `/api/characters` | HP, starting relic, descriptions, images |
| `/api/cards` | Card text, rarity, color, `image_url_card` CDN faces |
| `/api/relics` | Relic text, rarity, images |
| `/api/ascensions` | A0 to A10 modifier names and descriptions for the climbing guide |
| `/api/runs/community-stats` | Overall and per-character run counts / win rates, `by_ascension`, `ascension_matrix` |
| `/api/runs/metrics/cards?character=&bracket=` | Lift, Win%, Pick%, act pick rates |
| `/api/runs/metrics/relics?character=&bracket=` | Relic Lift / Win% |
| `/api/runs/metrics/upgrades?character=&bracket=` | Smith priorities (version brackets unsupported) |
| `/api/runs/archetypes` | Core archetypes and defining cards (not Ascension-split) |
| `/api/charts/winrate-by-ascension?split=character&build_id=v0.111.1&game_mode=standard` | Overview chart |
| `/api/beta/version`, `/api/runs/versions` | Confirm beta vs main versions |
| `/openapi.json` | Schema discovery |

Card faces: prefer `image_url_card` from the API (`https://cdn.spire-codex.com/cards-full/stable/...`). Character combat art: `https://cdn.spire-codex.com/characters/combat_<slug>.webp`.

### Ascension brackets (honest scope)

Spire Codex entity metrics support:

- All Ascensions (A0 to A10) via a version or mode bracket without `a10`
- Ascension 10 via the `a10` key (composites like `standard:a10` work)
- No A0 through A9 card or relic metrics brackets

Guide views (standard mode excludes Blitz and Dread):

| View id | Cards / relics bracket | Upgrades bracket | Scope label |
|---|---|---|---|
| `all_asc` | `standard:v0.111.1` | `standard` | Standard mode, Ascensions A0 to A10, patch `v0.111.1`. Upgrades use the same Ascension and mode across all builds (version parts rejected). |
| `a10` | `standard:a10` | `standard:a10` | Standard mode, Ascension 10 only, across all builds. |

Always print the exact bracket string and sample size next to strategy sections. Do not invent mid-Ascension card tables.

Climbing A1 through A10 uses `/api/ascensions` names and descriptions plus plain strategy notes (pathing, economy, healing, elites, drafting). Attach community win rates from `by_ascension` when available. Never invent per-level card or relic Lift / Win% / Pick% numbers.

### Character page sections

1. One-sentence overview with starting HP and relic
2. Win rate by Ascension table from `ascension_matrix` (all builds, labeled)
3. Climbing A1 through A10 modifier and strategy breakdown from `/api/ascensions`
4. Core archetypes and win conditions (patch history, not Ascension-split)
5. One Ascension filter: All Ascensions, A0 to A4, A5 to A7, A8 to A9, A10+
6. Highest-agreement cards, traps, and relics with Avg impact plus the selected-tier pick rate
7. Spire Codex strategy tables follow the filter (`standard:v0.111.1` for All Ascensions and mid tiers; `standard:a10` for A10+)
8. Per Codex bracket: Act 1 / Act 2 / Act 3+ drafting priorities
9. Per Codex bracket: Top cards by Lift and by Win% (tap/click preview)
10. Per Codex bracket: Trap cards to skip
11. Per Codex bracket: Key relics and Ancient (boss-style) relic picks
12. Per Codex bracket: Upgrade priorities

## Verification

- [ ] `refresh_data.py` and `build_site.py` run cleanly
- [ ] `tests/test_site.py` passes
- [ ] Zero em dashes across `docs/` and `SKILL.md`
- [ ] No Fool / Blitz / Dread leakage on pages
- [ ] Desktop + mobile screenshots of Overview and at least one character page
- [ ] Card tiles show real art without black bleed
- [ ] Site nav stays separate from Ascension view controls
- [ ] Each Ascension view labels its Spire Codex bracket and sample scope
- [ ] Sticky header uses an opaque background (no content bleed through nav)
- [ ] Climbing A1 through A10 uses `/api/ascensions` names with no fabricated per-level card stats
- [ ] Character intro copy has no literal markdown backticks around `a10`
- [ ] Consensus ranking shows Avg impact with hover source tooltip and one tier pick-rate line
- [ ] One Ascension filter row (All Ascensions, A0 to A4, A5 to A7, A8 to A9, A10+) controls page tables and captions
- [ ] Overview source method section explains Avg impact
- [ ] Fool / Blitz / Dread stay excluded from pages and source extracts
