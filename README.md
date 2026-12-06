# Saans (साँस, "breath")

[![tests](https://github.com/RaghavK16/saans/actions/workflows/tests.yml/badge.svg)](https://github.com/RaghavK16/saans/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)

**A Delhi air-quality planner that tells you what to _do_ today, not just what the AQI is.**

Each morning Saans collects air-quality forecasts, weather, and NASA fire data for Delhi,
then writes a short brief with plain answers and the numbers behind them:

```text
- Air (home), rest of today: instant NAQI 252–297; 24 h NAQI now 345 (Very Poor)
- Workout: gym; outdoor NAQI reaches 303 (20:00–21:00), above your 150 limit for training outside
- Windows: keep closed; purifier on, on high now
- Commute tomorrow (if you go in): leave at 10:30 (~127, recirculate the whole way, cleaner only near Noida); return at 17:00 (~56, fresh-air mode is fine)
- Office days (next week): Mon, Tue, Wed look best (commute ~71–92); Thu worst (~153)
- Stubble smoke: none (few fires: 45 in 24 h, threshold 150)
```
<sub>A real brief from 6 Dec 2026. The full brief (Markdown + HTML) adds hourly tables, the reasons behind every call, nearby stations, fire counts and a data-health check.</sub>

It uses **India's CPCB NAQI scale** throughout (not the US AQI), and it's built for **Delhi**:
the stubble-smoke warning watches the Punjab/Haryana fire belt upwind of the city.

## Requirements
- Python **3.12+**
- macOS or Linux (Windows should work, but it's untested)
- Internet access. **No API keys are needed** to get started.

## Quick start

```bash
git clone https://github.com/RaghavK16/saans.git && cd saans
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/saans run
open out/brief-$(date +%F).html      # Linux: xdg-open
```

The first run takes about 15 seconds and writes `out/brief-YYYY-MM-DD.md` and `.html`.
Everything it collects is kept in `data/` (a SQLite database plus every raw API response).

> **Expect `failed cpcb_bulletin` and `run: partial` for now.** CPCB rebuilt its website in late
> November 2026 and the daily AQI bulletin PDFs aren't available on the new site yet
> ([DATA_SOURCES.md §4](DATA_SOURCES.md), [D-017](DECISIONS.md)). Everything else works; the
> collector checks 3 dates and stops instead of hammering the site.

## Make it yours
Everything personal lives in [`config.yaml`](config.yaml). Edit these sections:

| Section | What to set | Notes |
|---|---|---|
| `locations.home`, `locations.office` | Name and `lat`/`lon` of your home and office | Locality level is plenty: 2 decimals ≈ 1 km. The repo's own config never stores an exact address |
| `route.points` | 2–4 points along your usual drive | Used to score departure times and say where to switch to recirculation |
| `routine` | `workout_slots`, `office_hours`, departure windows, `commute_minutes`, `office_days_per_week` | Times as `"HH:MM-HH:MM"` |
| `thresholds` | When it's OK to train outdoors (default ≤ 100), open windows (≤ 100), when to recirculate, and the "spike" alert level | All in instant NAQI |
| `stubble` | Fire-count and wind thresholds for the smoke warning | Explained in [docs/stubble_heuristic.md](docs/stubble_heuristic.md) |

Leave `fire_region`, `wind_points` and `sources` alone unless you know you want to change them.

### Optional keys
Copy `.env.example` to `.env` (it's gitignored) and add any of these. A missing key just skips that source.

| Key | Adds | How to get it |
|---|---|---|
| `DATAGOVIN_API_KEY` | Live readings from the CPCB stations nearest your home and office | [DATA_SOURCES.md §3](DATA_SOURCES.md) |
| `FIRMS_MAP_KEY` | Exact-area and historical fire data (NASA). Without it, the last 7 days come from NASA's public files | [§5](DATA_SOURCES.md) |
| `OPENAQ_API_KEY`, `WAQI_TOKEN` | Planned (Phase 2b) | [§6–7](DATA_SOURCES.md) |

## Run it every morning
Forecasts can't be fetched after the fact, so a skipped day is a gap in the history.

**macOS (launchd).** Runs at 06:00; a run missed while the Mac was asleep fires on wake:
```bash
sed "s#__REPO__#$PWD#g" ops/com.saans.run.plist > ~/Library/LaunchAgents/com.saans.run.plist
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.saans.run.plist
```
**Linux (cron).** Add with `crontab -e`:
```text
0 6 * * * cd /path/to/saans && .venv/bin/saans run >> data/cron.log 2>&1
```

## Commands
| Command | Does |
|---|---|
| `saans run` | Collect from every source, then write today's brief |
| `saans brief` | Rewrite today's brief from stored data (no network) |
| `saans collect` | Collect only |
| `saans reparse` | Rebuild every parsed table from the raw archive (after a parser fix) |
| `saans backfill <source>` | Fetch history where a source allows it |

In [Claude Code](https://claude.com/claude-code), `/saans` runs it and replies with the plan.

## How it works
- **[DATA_SOURCES.md](DATA_SOURCES.md):** every data source, tested on a stated date, with endpoints, limits and known gaps.
- **[DECISIONS.md](DECISIONS.md):** every product and technical decision, with the options considered and why,
  including the ones later reversed. Good places to start: how the hourly index handles ozone (D-014),
  the switch from manual to scheduled runs after losing data (D-016), and surviving CPCB's site rebuild (D-017).
- **[docs/stubble_heuristic.md](docs/stubble_heuristic.md):** the smoke warning in plain English.
- **[ROADMAP.md](ROADMAP.md):** phases, what's done, and what's next (WhatsApp delivery, backtest, forecast scorecard).
- **[CLAUDE.md](CLAUDE.md):** code conventions.

Design in one line: raw responses are stored first and never changed, parsers can be re-run from them,
the recommendation rules are pure functions, and every call in the brief shows its numbers.

## Tests
```bash
.venv/bin/pytest
```
244 tests, **fully offline**: the network is blocked in the test run, and fixtures are real recorded
API responses with secrets removed. CI runs the same suite on every push.

## Data and attribution
Forecasts: [Open-Meteo](https://open-meteo.com) (CC BY 4.0; free tier is non-commercial) using
Copernicus CAMS. Observations: CPCB via [data.gov.in](https://data.gov.in) and cpcb.gov.in.
Fires: NASA [FIRMS](https://firms.modaps.eosdis.nasa.gov). Each source's terms still apply to its
data. The MIT license below covers this code only.

## License
[MIT](LICENSE) © 2026 Raghav Khullar
