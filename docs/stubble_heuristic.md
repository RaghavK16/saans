# Stubble-smoke early warning: heuristic v1

**What it answers:** *Is smoke from crop-residue fires in Punjab and Haryana likely to push
Delhi's air worse in the next 12–48 hours?*

**What it is not:** a forecast of Delhi's AQI number. It's a yes/maybe/no flag with the
evidence spelled out, designed to be replaced by a trained model once we have the history
(see [How this becomes a model](#how-this-becomes-a-model)).

Code: [`saans/plan/stubble.py`](../saans/plan/stubble.py) · thresholds: `stubble:` in
[`config.yaml`](../config.yaml) · decision record: [DECISIONS.md D-018](../DECISIONS.md).

---

## The three questions

### 1. Are many fires burning? (fire load)
NASA's VIIRS satellites spot active fires. We count detections in the last 24 hours inside the
Punjab/Haryana box. Two details:

- **We take the busiest satellite, not the sum.** Three satellites (S-NPP, NOAA-20, NOAA-21)
  photograph the same fields at different times. Adding them up would count one fire up to three
  times. Taking the busiest also copes when one satellite drops out: S-NPP reported nothing after
  3 November 2026.
- **Delhi-NCR's own fires are left out.** Garbage and local burning inside a small box around Delhi
  isn't stubble, so it doesn't count toward the belt's load.

| Fires in 24 h (busiest satellite) | Meaning | Where the number comes from |
|---|---|---|
| under 150 | few fires | early October and December 2026: 4–120 a day |
| 150–299 | elevated | late-season shoulder days |
| 300 or more | high | peak 2026 (29 Oct – 16 Nov): 290–460 a day |

### 2. Will the wind carry the smoke to Delhi? (transport)
For six points across the belt (Amritsar, Bathinda, Ludhiana, Patiala, Hisar, Karnal) we take
the hourly wind forecast for the next 36 hours **at 850 hPa**, roughly 1.5 km up. Smoke from crop
fires travels in that layer, and wind there is steadier than at ground level.

An hour counts as "carrying smoke to Delhi" when both hold:
- **Direction:** the wind blows from that point toward Delhi, within 35°. Each point has its own
  line: from Ludhiana, Delhi lies to the south-south-east, so the wind needs to come from the
  north-north-west. From Hisar it needs to come from roughly the west.
- **Speed:** between 8 and 40 km/h. Calmer air leaves the smoke near the fields; a gale spreads it
  too thin to matter by the time it arrives.

The **transport share** is the fraction of those point-hours that qualify:
**25%** or more means partial, **50%** or more means favourable.

### 3. Can Delhi flush it out? (trapping)
The **ventilation index** is the height of the air layer that mixes near the ground multiplied by
the wind speed. High means pollution gets diluted and carried away; low means it sits on the city.
For each of the next two days we take Delhi's best daytime value (10:00–17:00). If the worse of
those days is below **6,000 m²/s** (the usual "poor ventilation" line in Indian air-quality
forecast bulletins), incoming smoke would linger.

---

## Putting it together

| Fires | Wind toward Delhi | Delhi trapping | Call |
|---|---|---|---|
| few (< 150) | any | any | **none**: not enough burning |
| elevated or high | < 25% of hours | any | **none**: the wind is taking it elsewhere |
| high (≥ 300) | ≥ 50% | any | **likely** |
| elevated (150–299) | ≥ 50% | yes (< 6,000) | **likely**: smaller load, but it will sit on Delhi |
| elevated or high | 25–50%, or ≥ 50% without trapping at elevated load | | **watch** |
| no fresh fire data, or no wind forecast | | | **unknown**: never silently "none" |

Every call in the brief shows the three numbers that drove it, for example:

> **Stubble smoke: likely in the next 12–48 h (busy fire belt and winds toward Delhi)**
> - Fire belt: 420 detections in 24 h (VIIRS_NOAA20_NRT, the busiest satellite), 1,890 MW total FRP
> - Winds over the belt (850 hPa, next 36 h): toward Delhi 62% of the time, mostly from the NW; Ludhiana 80%, Patiala 71%, Bathinda 58%
> - Delhi ventilation: best daytime index on Fri only 3,100 m²/s (poor: smoke would linger, threshold 6,000)

## Known weaknesses (honest list)
- **The thresholds are calibrated on one partial season** (Oct–Dec 2026, with gaps while runs were manual).
- **Satellite counts are a proxy for burning:** clouds and haze hide fires, and VIIRS passes at fixed times.
- **There's no travel-time model.** "12–48 h" is a broad window, not an arrival time.
- **The fire box is a rectangle,** not the real state borders. It also covers a strip of north Rajasthan,
  which burns stubble too and lies upwind, so that inclusion is defensible but unplanned.
- **Wind forecasts at 850 hPa come from one model** (Open-Meteo's default), with no ensemble.
- **There's no measure of the smoke actually arriving.** Delhi's own PM2.5 isn't an input, only an outcome.

## How this becomes a model
Every run stores one row in `stubble_assessments`: the call, the version (`stubble-v1`), the
window it's about, and **all the input numbers as they were at that moment** (`features_json`).
That gives two things:
1. **Labels:** what actually happened to Delhi's air in each window (from CPCB bulletins or station
   data), joined on the window.
2. **No look-ahead:** a model trained on these rows only ever sees what was knowable at the time.

The same rows let `stubble-v1` and any successor be scored side by side on the forecast scorecard (Phase 4).

## Not yet done
**The backtest on the 2025 season is deferred.** CPCB's bulletin archive went offline in its late-Nov 2026
site rebuild (D-017), so the plan is to use station data from OpenAQ as ground truth once that key is in.
