# sts2-guides

Data-backed Slay the Spire 2 strategy guides for the main branch.

Live site: https://dweeb11.github.io/sts2-guides/

## Scope

- Patch: `v0.111.1` main branch (Major Update #3)
- Characters: Ironclad, Silent, Regent, Necrobinder, Defect
- Excluded until main: The Fool, Blitz, Dread

## Build

```bash
python3 scripts/refresh_data.py
python3 scripts/build_site.py
python3 -m unittest tests.test_site -v
```

Static pages are generated under `docs/` for GitHub Pages. Cached Spire Codex JSON lives in `docs/data/`.

## Conventions

See `skills/sts2-guide/SKILL.md` for Style D layout rules, copy rules (including zero em dashes), and the Spire Codex endpoint list.
