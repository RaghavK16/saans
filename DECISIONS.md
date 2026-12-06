# Decision log

Every meaningful product or technical decision: the context, the options considered, what we
chose, why, and what would make us revisit it. Newest last. Statuses: **Accepted**,
**Proposed** (default applied, waiting on confirmation), **Pending** (needs a choice),
**Superseded** (link to the replacement).

---

## D-001 · Use India's CPCB NAQI, not US AQI
*2026-10-18 · Accepted · Owner: user*

**Context.** Most free AQI APIs (WAQI, Open-Meteo's `us_aqi`) report the US EPA scale. Indian
health advisories, the CPCB bulletin and IITM forecasts use NAQI, which has different
breakpoints and categories. The same air can read as "Unhealthy" in the US index and
"Moderate" in NAQI.
**Options.** (a) Show US AQI as provided. (b) Show both. (c) Compute NAQI ourselves from
concentrations.
**Decision.** (c). Third-party AQI numbers are never shown raw.
**Why.** The brief has to agree with the official numbers the user sees in Delhi news and
advisories, and the scorecard has to compare like with like.
**Revisit if.** CPCB revises the NAQI breakpoints.

## D-002 · Hourly outlook: official rolling NAQI *and* an "instant" hourly index
*2026-10-18 · Proposed (default applied; the user delegated it)*

**Context.** Official NAQI uses 24 h averages for PM2.5/PM10/NO₂/SO₂/NH₃ and 8 h for CO/O₃.
An hourly value computed that way lags real conditions by up to a day, which is useless for
"can I train outdoors at 8 pm?".
**Options.** (a) Official rolling only: faithful but laggy. (b) "Instant": NAQI breakpoints
applied to hourly concentrations, actionable but not an official number. (c) Both, each in its
own place.
**Decision.** (c). Official NAQI for headlines and the scorecard (comparable with CPCB/IITM).
Instant NAQI for timing decisions (workout, windows, commute), always labelled "instant".
**Why.** Each question needs a different number. Labelling them stops the brief from appearing
to contradict the CPCB bulletin.
**Revisit if.** The user finds two numbers confusing in practice.
**Watch (2026-10-18, first real data; resolved by D-014).** Instant NAQI compares *one hour* of O₃ against breakpoints
built for *8 h* averages. On the first forecast, midday ozone pushed instant NAQI to "Poor"
(224–239) while the 24 h value was ~116. Before Phase 2 rules rely on instant NAQI, decide whether
O₃/CO should use their 8 h rolling mean even in instant mode. CAMS is also known to overestimate
ozone over the Indo-Gangetic plain, and the scorecard will tell us.

## D-003 · Manual runs for now, with no background schedule
*2026-10-18 · Superseded by D-016 (2026-12-02) · Owner: user*

**Context.** The original brief asked for a launchd collector. The user chose to run Saans
manually ("only when I run an execution").
**Options.** (a) launchd every hour. (b) Manual `saans run`. (c) Manual now, cloud schedule later.
**Decision.** (c): one command, `saans run`, does collect → store → brief. A launchd template ships
in `ops/` but isn't installed.
**Consequences (accepted knowingly).**
- **Lost for good** on days we don't run: Open-Meteo AQ forecasts (no previous-runs archive
  for air quality; tested), the data.gov.in station snapshot (latest only), WAQI and IITM forecasts.
- **Recoverable**: each run catches up on the CPCB bulletin (by date), FIRMS (by date),
  Open-Meteo weather (previous runs), and OpenAQ (history, Phase 2).
- Without a schedule we get one snapshot a day, not 24 hourly ones. Official 24 h NAQI for
  scoring is still possible from OpenAQ hourly history and the bulletin.
**Mitigation.** Run log records the gap since the last run, and the brief shows a "data health" line.
**Revisit if.** The scorecard has too many holes, or when we move online (D-006).

## D-004 · Raw-first storage: immutable files plus a SQLite index
*2026-10-18 · Accepted*

**Context.** This season's data is the valuable part. Parsers will have bugs, and a later model
needs features we haven't thought of yet.
**Options.** (a) Parse on fetch, keep only clean rows. (b) Raw bodies as SQLite BLOBs.
(c) Raw files in `data/raw/<source>/<date>/…` (gzipped) with an index table in SQLite.
**Decision.** (c). All parsed tables are derived from raw and can be rebuilt (`saans reparse`).
**Why.** Fixing a parser never loses history. Files are easy to inspect, and they map directly onto
object storage when the project goes online. The DB stays small. Recorded raw responses also make
the test fixtures realistic.
**Revisit if.** The raw archive grows beyond a few GB (unlikely: about 0.5 MB/day, mostly PDFs).

## D-005 · Public GitHub repo: what is and isn't published
*2026-10-18 · Accepted*

**Context.** The repo will be public (portfolio). It holds a single user's routine and locations,
and some sources restrict redistribution.
**Decision.**
- `.env` (keys), `data/` (DB + raw archive) and `out/` (briefs) are gitignored.
- `config.yaml` holds **locality-level** coordinates only (rounded to 0.01°, ~1 km): never an
  address or building.
- Test fixtures are small, scrubbed samples. No WAQI responses are committed, because WAQI's terms
  forbid redistributing cached or archived data. Synthetic fixtures are used for WAQI instead.
- URLs are logged with keys stripped.
**Why.** Portfolio visibility without leaking secrets or personal data, and without breaching terms.
**Note.** Creating the GitHub repo and pushing are done only when the user explicitly says so.

## D-006 · Platform-neutral core, so it can move online later
*2026-10-18 · Accepted*

**Context.** The user plans to host Saans as a site later.
**Decision.** All logic is behind a CLI (`saans run`). No macOS-specific code in the package.
Scheduling (launchd now, cron or GitHub Actions later) and delivery are adapters. SQLite now,
with plain SQL so a Postgres move is mechanical.
**Why.** Moving online should mean adding a host and a scheduler, not a rewrite.
**Revisit if.** We choose a hosting platform with strong opinions (e.g. serverless with no disk).

## D-007 · Phase order: plan → stubble warning → scorecard
*2026-10-18 · Accepted*

**Context.** The original priority order was daily plan, stubble warning, scorecard.
Stubble burning peaks roughly late October to mid November, which is now.
**Options.** (a) Scorecard before stubble. (b) Stubble before scorecard.
**Decision.** (b). The scorecard's *inputs* are collected from Phase 1 onward, so scoring later
loses nothing, while an early-warning feature built after the season is over is worth little this year.
**Revisit if.** Phase 2 runs long and the season is ending; then skip ahead to Phase 4.

## D-008 · Tooling: venv + pip, httpx, respx, pytest-socket
*2026-10-18 · Accepted*

**Options.** `uv` (faster, but needs an install script on this Mac) vs. built-in `venv` + `pip`.
`requests` + `responses` vs. `httpx` + `respx`.
**Decision.** `venv` + `pip` + `pyproject.toml`. `httpx` (timeouts and retries as first-class
features, async later if needed) with `respx` for mocking. `pytest-socket` to *prove* tests are
offline.
**Why.** Nothing extra to install, and an SDET-friendly guarantee that tests never hit live APIs.

## D-009 · v1 source roles
*2026-10-18 · Accepted (see DATA_SOURCES.md for the evidence)*

| Need | Primary | Backup / later |
|---|---|---|
| Hourly forecast at a point | Open-Meteo AQ (CAMS) | WAQI forecast |
| Observed now (stations) | CPCB via data.gov.in | WAQI, OpenAQ |
| Observed history (concentrations) | OpenAQ (coverage to be verified) | — |
| Official ground truth, city daily | CPCB 4 PM bulletin (PDF) | — |
| Official forecast | IITM AQEWS (scraped, best effort) | IMD city bulletin PDF |
| Fires | NASA FIRMS VIIRS (SNPP, NOAA-20, NOAA-21) | MODIS |
| Wind / mixing | Open-Meteo Weather + Previous Runs | — |

**Notable findings that shaped this.** data.gov.in values appear to be sub-indices, not
concentrations. Open-Meteo AQ can't backfill forecasts. CPCB bulletins are fetchable back to at least
2025-11-01, which enables a backtest on last season. IITM is unreachable from the user's network
about half the time.

## D-010 · Routine model
*2026-10-18 · Proposed (defaults derived from the user's answers)*

- **Workout:** two candidate slots, 08:00–09:00 and 20:00–21:00. The choice is outdoors near home
  vs. the local gym (indoor). Default thresholds: outdoors if instant NAQI ≤ 100 for the whole slot;
  outdoors but lighter/shorter at 101–150; gym above 150.
- **Office:** any 3 days a week, hours 11:00–17:00. Commute options are evaluated for leaving
  home 09:00–10:30 and leaving the office 16:30–18:30. Saans also suggests the 3 best office days
  from the multi-day forecast.
- **Route (default, editable):** Model Town → ISBT Kashmere Gate → Ring Road (ITO) → DND → Noida.
  The office sector is a placeholder until the user sets it in `config.yaml`.
- **Windows open** only when instant NAQI ≤ 100. Purifier runs otherwise.
**Revisit if.** The user corrects any of it. All of these values live in `config.yaml`, not code.

---

## D-011 · Push channel: WhatsApp via Meta's official Cloud API
*2026-10-18 · Accepted · Owner: user · Build in Phase 2*

**Context.** After the HTML/Markdown brief, we need one push channel to the user's phone. I compared
Telegram, email and Google Calendar and recommended **Telegram** (least setup, easy to host).
The table is kept below as originally written. **The user chose WhatsApp**, the app they already
check every morning. A notification only helps if it lands where you already look, and that
outweighs setup cost. So I researched how to do WhatsApp properly (2026-10-18).

**WhatsApp options considered**

| Option | How | Verdict |
|---|---|---|
| **Meta WhatsApp Cloud API** (official) | Meta developer app + business portfolio. Messages go out from a business number. `POST https://graph.facebook.com/v23.0/<PHONE_NUMBER_ID>/messages` with a Bearer token | **Chosen** |
| CallMeBot | Free personal-use bot: a GET request with an apikey | Rejected: sign-ups currently closed ("the bot is currently full"), unofficial, no SLA, and a third party sees every message |
| Unofficial WhatsApp Web libraries (Baileys, whatsapp-web.js) | Automate your own logged-in account | Rejected: against WhatsApp's terms, and puts your personal number at risk of a ban |
| Twilio WhatsApp | Official provider (BSP) on top of Meta | Rejected for v1: same Meta rules and fees, plus Twilio's markup and another account |

**What the official API means for the product (from Meta's docs)**
- **Sender:** messages come from a business number, not from yourself. A number already active on
  WhatsApp *can't* be registered ("Numbers already in use with WhatsApp cannot be registered unless
  they are deleted first"). Start with the **test number Meta generates** during setup. Move to a
  dedicated number when hosting.
- **Templates:** a daily brief is a business-initiated message, so it must use a **pre-approved
  template** unless the user has messaged the bot in the last 24 h (the "customer service window").
  ⇒ Saans needs a **utility template** with a few variables. This is a useful product constraint:
  it forces the brief into about 5 one-line answers (workout · windows · commute · stubble · headline AQI).
  The full brief stays in the HTML file (and on the site link, once hosted).
- **Cost:** per-message pricing since 2025-07-01. Utility templates are charged only when delivered
  *outside* an open window, and are free inside one. Third-party sources put India's utility rate at
  about ₹0.115 per message (≈ ₹3.5/month for one daily brief). Not yet confirmed against Meta's INR rate card.
- **Token:** the dashboard's temporary token "expires quickly". Saans needs a **system-user
  token** (permissions `whatsapp_business_messaging`, `whatsapp_business_management`,
  `business_management`) stored in `.env`.
- **Later upgrade:** once hosted with a webhook, the user can reply "brief" to open a 24 h window, and
  replies become free-form and free. Out of scope until the project is online.

**Design.** Delivery is an adapter (`saans/delivery/whatsapp.py` behind a `Notifier` interface), so
Telegram, email or Calendar can be added without touching plan logic. Tests mock the Graph API
with recorded or synthetic responses. A failed send never fails the run, and the brief file is always written.

**What the user will need to do (Phase 2, steps verified then):** create a Meta developer account →
create an app with the WhatsApp product and a business portfolio → add their phone as a recipient of
the test number → create a system user and generate a token → submit the `saans_daily_brief` utility
template for approval. `.env`: `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_TO`.

**Risks / revisit if.** Meta tightens use of test numbers, the template is rejected (Meta may reject a
template that's all variables, so the template needs fixed wording around them), or costs change.
Fallback order: email, then Telegram.

<details><summary>Original comparison (Telegram recommended)</summary>

| | Telegram bot | Email | Google Calendar events |
|---|---|---|---|
| Setup | Create a bot via @BotFather, get chat id (~5 min) | SMTP + Gmail app password (needs 2FA) | Google Cloud project + OAuth consent |
| Phone experience | Instant push, readable on the lock screen | Lands in an inbox; easy to ignore | Time blocks ("Run outside 20:00", "Leave 09:40") with reminders |
| Fits "what to do today" | Good | OK | Excellent for windows, poor for explanations |
| Fails when | Telegram unavailable | Spam filters | Event duplication/updates are fiddly |
| Moves online | Trivially (one HTTPS call) | Easy | Needs token refresh handled on the server |
| Cost | Free | Free | Free |

</details>

## D-012 · How Saans computes NAQI where the CPCB table leaves gaps
*2026-10-18 · Accepted*

**Context.** CPCB's 2014 NAQI table gives integer concentration ranges (e.g. PM2.5 0–30, 31–60),
an open-ended Severe band ("250+"), and the rules (at least 3 pollutants including PM2.5 or PM10,
at least 16 h of data, the highest sub-index wins). The breakpoints were cross-checked on 2026-10-18
against two independent reproductions of the CPCB table (ies.gov.in Arthapedia, and the CPCB 2014
table as cited by PMC). The official CPCB PDF host wasn't reachable.
**Gaps and our choices.**
- *Between bands* (e.g. PM2.5 = 30.6): round concentrations half-up to the table's precision
  (integers; 1 decimal for CO and Pb) before lookup. Rejected: a continuous interpolation that
  ignores the integer edges, which gives values up to ~2 points off CPCB near band edges.
- *Severe band upper limit:* extrapolate with the width of the Very Poor band (PM2.5: 251→380 maps
  to 401→500), then cap at 500. Rejected: the US-EPA-style 500 ceiling at arbitrary concentrations.
- *8 h coverage for CO/O₃:* require at least 6 of 8 hours (CPCB only states the 16-of-24 rule).
- *Rolling 8 h for CO/O₃:* the mean of the last 8 hours. CPCB's dashboard may instead use the maximum
  8 h mean over the day. **To verify** against the CPCB dashboard in Phase 4. It only affects the
  official mode.
**Why.** Agreeing with the bulletin matters more than mathematical neatness. Each assumption is
isolated in `saans/naqi.py` and pinned by a test.
**Revisit if.** The scorecard shows a systematic offset between our computed city NAQI and the
CPCB bulletin.

## D-013 · FIRMS works without a key, using NASA's public regional files
*2026-10-18 · Accepted*

**Context.** We planned on the FIRMS area API, which needs a MAP_KEY. While checking the CSV format
I found that NASA also publishes South Asia files covering the last 24 h, 48 h and 7 d, with no key
and the same columns.
**Options.** (a) Key only. (b) Public files only. (c) Public files by default, the area API when a
key is present.
**Decision.** (c). With no key: fetch the 48 h file (7 d after a gap of more than 40 h) for each VIIRS
satellite and filter to the bbox at parse time. With a key: the area API for the exact bbox,
re-fetching from the last successful day in chunks of 5 days or fewer.
**Why.** Fire data starts accumulating today instead of waiting on a sign-up, during the stubble
season itself. Manual runs (D-003) can miss up to 7 days with no loss. The key still matters for
history (the 2025 backtest in Phase 3).
**Cost.** About 1.5 MB of raw data per run when no key is set (whole-region files). Acceptable.

## D-014 · Instant NAQI: scale one-hour O₃ and CO by India's own 1 h / 8 h limits
*2026-10-18 · Accepted · Resolves the "Watch" note on D-002*

**Context.** NAQI's O₃ and CO breakpoints are for 8 h averages. Instant mode (D-002) feeds them
one hour's concentration, which overstates afternoon ozone. India's NAAQS (2009) sets both limits
for these two pollutants: O₃ 100 µg/m³ (8 h) and 180 µg/m³ (1 h); CO 2 mg/m³ (8 h) and 4 mg/m³ (1 h).
**Options, measured on the 2026-10-18 forecast for home (instant NAQI):**

| IST | O₃ µg/m³ | (a) raw 1 h | (b) 8 h rolling | (c) NAAQS-scaled | official 24 h |
|---|---:|---:|---:|---:|---:|
| 12:30 | 178 | 224 O₃ | 96 O₃ | 99 O₃ | 116 |
| 13:30 | 184 | 239 O₃ | 123 O₃ | 102 O₃ | 123 |
| 16:30 | 134 | 150 O₃ | **181 O₃** | 124 PM10 | 181 |
| 17:30 | 108 | 128 PM10 | **182 O₃** | 128 PM10 | 182 |
| 20:30 | 53 | 197 PM10 | 197 PM10 | 197 PM10 | 132 |

- (a) Raw 1 h against 8 h breakpoints: midday reads "Poor" from ozone alone.
- (b) 8 h rolling mean even in instant mode: lags by hours. It flags the evening drive home
  (16:30–17:30) as ozone-driven *after* ozone has fallen. Wrong exactly when a decision is due.
- (c) Multiply one-hour O₃ by 100/180 and CO by 2/4 before the 8 h breakpoints. An hour at the
  legal 1 h limit then reads like the 8 h limit (sub-index 100).
- Rejected: US EPA 1 h ozone breakpoints (breaks D-001), and dropping O₃ from instant mode
  (hides a real midday exposure).
**Decision.** (c). It reacts to the current hour, and it's anchored to an official Indian standard,
not to a number we made up. PM-driven hours are unaffected, which covers both workout slots today.
**Caveat.** This is still a Saans construction, not a CPCB number. Instant stays labelled as such.
**Revisit if.** CPCB publishes a 1 h index, or the scorecard shows CAMS ozone is badly biased.

## D-015 · How the Phase 2 rules decide
*2026-10-18 · Accepted (thresholds are D-010 defaults, all in `config.yaml`)*

| Rule | Choice | Rejected alternative | Why |
|---|---|---|---|
| Workout slot score | **Worst** forecast hour overlapping the slot | Mean of the slot | You breathe hardest while training; one bad hour is the exposure that matters |
| Slot after it ended | Advise tomorrow's slots | Say nothing | An evening run of `saans run` should still answer "and tomorrow morning?" |
| Windows | Open only in waking hours with instant ≤ 100; spike call at ≥ 200 | Open whenever outdoor < indoor | No indoor sensor in v1 (out of scope), so outdoor-only rules, stated as such |
| Commute exposure | Sample each route point **at the time the car passes it**; score = mean, peak decides recirculation | Home-only NAQI at departure time | A 75-min drive crosses several hours and cells; departure time shifts *when* you reach Noida |
| Departure precision | If all departures are within 10 NAQI points: "any time in the window" | Always name the minimum | The first live Monday preview picked 10:00 at ~184 vs ~187 at 10:30, which is noise. False precision erodes trust |
| Recirculation wording | Whole way / "from X onward" / whole way if ≥ 60% bad / "around X" | List every bad point | The first preview said "around" 4 of 5 points; one switch point is something you can actually follow while driving |
| Office days | Rank the week's remaining weekdays by the mean of best morning and best return scores | Track days already attended | No attendance data in v1; Saans says so instead of pretending |
| Headlines | State the number and your threshold ("reaches 197, above your 150 limit") | Category words ("moderate") | NAQI "Moderate" spans 101–200, so "gym, air is moderate" read as a contradiction |
| No data | `ok = False`, "no forecast", never a default | Assume last known value | A wrong "go outside" is worse than "check before you go" |

**Known limits.** Route points share grid cells (3 cells for 5 points). The forecast model's
known Delhi biases pass straight through to the advice. The scorecard (Phase 4) and station-based
route values (2b) are the fixes.

## D-016 · Reversal of D-003: run daily at 06:00 via launchd
*2026-12-02 · Accepted · Owner: user · Supersedes D-003*

**What happened.** Under manual runs, Saans stored forecasts on **3 days out of the first month**
(Oct 18, Nov 6, Nov 17). The gaps between runs were 18 and 11 days. Everything D-003 listed as
"lost for good" was lost: Open-Meteo forecasts, station snapshots, and any chance of a
day-by-day scorecard for that period. The brief's "⚠ N days since the previous run" warning
did its job of making the cost visible, but a warning doesn't change behaviour.
**Options.**
(a) Keep manual runs and add reminders: relies on the same habit that already failed.
(b) launchd once a day at 06:00: the template was already in `ops/`; two commands to install.
(c) launchd every hour: more station snapshots, but the Mac sleeps most nights, so it would mostly
fire in catch-up bursts.
(d) Move collection to the cloud now (e.g. GitHub Actions): never misses a day, but needs
persistent storage for the raw archive and a secrets setup. This is the Phase 5 move, brought forward.
**Decision.** (b) now. 06:00 means the brief is ready before the 08:00 workout slot and the
09:00 commute window. CAMS updates every 12 h, so one run a day captures one forecast issue a day,
which is enough for the scorecard.
**Known limits.** launchd doesn't run while the Mac sleeps: a missed 06:00 run fires once on
wake. Days the laptop stays closed are still lost; the run log will show how often that happens.
**Revisit if.** The run log shows more than ~1 missed day a week. Then do (d).
**PM note.** The original call wasn't wrong to try (it was the user's preference, and cheap to
reverse), but it was the wrong default for a product whose value is *uninterrupted history*.

## D-017 · CPCB's bulletin archive disappeared in a site rebuild: what we do about it
*2026-12-02 · Accepted*

**What happened.** The bulletin backfill (278 dates, Oct 2025 → Jun 2026) failed on every date.
CPCB rebuilt cpcb.gov.in in late November 2026. The undocumented PDF URL scheme we relied on (D-009,
flagged as "observed, not documented" in DATA_SOURCES §4) now serves the new site's HTML, and the
new "Daily AQI Bulletin" page has no content yet. We hold 150 days locally (2026-06-21 → 2026-11-17).
That's the only copy we have, which shows why the raw-first archive (D-004) exists.
**Impact.**
- Phase 3's backtest on the **Oct–Nov 2025 stubble season has no official ground truth** for now.
- Phase 4's scorecard has official city-day truth only up to 2026-11-17.
**Options.**
(a) Wait for CPCB to repopulate the page; re-check weekly; nothing else changes.
(b) Scrape a mirror or third-party archive: rejected. Unofficial, unknown provenance, and
"never invent an endpoint" applies doubly to unofficial ones.
(c) Build our own city-day ground truth: official 24 h NAQI computed from station concentrations
(OpenAQ history, once there's a key), checked against the 150 bulletin days we do have.
**Decision.** (a) + (c). The collector gets a circuit breaker (stop after 3 non-PDF responses in a
row) so a broken source costs 3 requests a day, not 30. The Phase 3 backtest moves to station-derived
ground truth, validated against the bulletin days we hold. That needs the OpenAQ key.
**Lesson logged.** An undocumented endpoint is a liability even when it works. DATA_SOURCES.md
flagged this one as fragile; the raw archive turned that risk into a gap rather than a loss.

## D-018 · Stubble-smoke warning v1: three numbers, a lookup table, everything stored
*2026-12-04 · Accepted · Plain-English write-up: docs/stubble_heuristic.md*

**Context.** The original brief asked for "a transparent heuristic, documented in plain English,
with storage designed so a trained model can replace it". The user chose to ship the live warning
before the 2025 backtest, since CPCB's archive is offline (D-017).
**Choices and rejected alternatives.**

| Question | Choice | Rejected | Why |
|---|---|---|---|
| Fire load across 3 satellites | Busiest satellite's 24 h count | Sum; mean | The sum triple-counts one fire. The mean collapsed when S-NPP went silent after 3 Nov 2026 (0 detections) |
| Which fires count | Punjab/Haryana bbox minus a Delhi-NCR box | True state polygons | Polygons need a boundary dataset (licensing, and Indian border data is sensitive to get right); the rectangle is stated as a limitation |
| Thresholds | 150 / 300 detections, calibrated on 2026 data | Literature values in the thousands | Ours are per-satellite counts in our box; 2026 peak days ran 290–460, shoulders 150–300 |
| Wind height | 850 hPa (~1.5 km), 10 m as fallback | 10 m only | Crop smoke rides the mixed layer; surface wind is noisy and slowed by the ground |
| "Toward Delhi" | Per-point bearing to Delhi ± 35° | One fixed sector (270–340°) | From Hisar, Delhi lies due east-ish; from Amritsar it's south-east. One sector is wrong for half the points |
| Trapping | Daytime max ventilation index < 6,000 m²/s | Overnight minimum | It's always poor at night; whether *daytime* can flush the city is what separates bad days |
| Missing data | "unknown" | Default to "none" | A false all-clear is the most harmful output (same rule as D-015) |
| Storage | Every assessment + all inputs as of that moment (`stubble_assessments.features_json`) | Store only the level | Gives a trained successor labelled, look-ahead-free rows, and lets versions compete on the scorecard |

**Status.** It goes live at the end of the 2026 season, so live calls will mostly read "none" until
October 2027. The backtest waits on OpenAQ ground truth (D-017).
**Revisit if.** The backtest's hit rate or false alarms are poor, or a successor model beats it on the scorecard.

## D-019 · MIT license, and a README written for strangers
*2026-12-06 · Accepted · Owner: user delegated the choice*

**Context.** The repo has been public since October, but with no license, which legally means
"all rights reserved": people could read it but not reuse it. A fresh clone did install and run
in 15 s (244 tests passed), yet the README assumed the reader was the author.
**Options.** MIT, Apache-2.0, GPL-3.0, or no license.
**Decision.** MIT. It's the shortest permissive license and the one most readers recognise. Apache-2.0's
main extra is an explicit patent grant, which is irrelevant for a personal planner. GPL would push
copyleft onto anyone adapting it for their own city, which works against the point of sharing it.
Third-party *data* keeps its own terms (Open-Meteo CC BY 4.0, WAQI no redistribution), and the README says so.
**Also.** The README was rewritten for a newcomer: a "make it yours" table for `config.yaml`,
requirements, a sample plan, Linux cron next to launchd, the CPCB outage explained up front, and
a CI badge backed by GitHub Actions running the offline test suite on every push.

