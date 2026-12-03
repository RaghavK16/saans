"""Stubble-smoke early warning, heuristic v1 (docs/stubble_heuristic.md, DECISIONS.md D-018).

Three plain questions, each a number with a threshold in config.yaml (`stubble:`):
  1. Fire load: are many fires burning in the Punjab/Haryana belt? (busiest satellite, last 24 h)
  2. Transport: will the wind carry their smoke toward Delhi in the next ~36 h?
     (share of forecast hours, at the belt points, with 850 hPa wind blowing toward Delhi
     at a speed that moves smoke without scattering it)
  3. Trapping: will Delhi be unable to flush it out? (daytime ventilation index)
Combined into none / watch / likely / unknown, always with the numbers behind the call.
Pure: no DB, no clock. Inputs are built by stubble_inputs.py.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta

VERSION = "stubble-v1"

DEFAULTS = {
    "fires_elevated": 150,          # busiest satellite, last 24 h (2026 season: shoulder days)
    "fires_high": 300,              # 2026 season peak days ran 300-460
    "window_hours": 36,             # forecast hours examined for transport
    "direction_tolerance_deg": 35,  # wind may be this far off the point->Delhi line
    "speed_min_kmh": 8,             # calmer than this, smoke mostly stays put
    "speed_max_kmh": 40,            # stronger than this, it disperses before arriving
    "transport_partial": 0.25,
    "transport_favourable": 0.5,
    "ventilation_poor_m2s": 6000,   # Indian forecast-bulletin convention for "poor" ventilation
}
DAYTIME = (time(10, 0), time(17, 0))
LEVELS = ("none", "watch", "likely")


@dataclass(frozen=True)
class FireCount:
    product: str
    count_24h: int
    count_48h: int
    frp_24h_mw: float


@dataclass(frozen=True)
class WindSample:
    point: str
    lat: float
    lon: float
    valid_at: datetime
    dir_from_deg: float | None
    speed_kmh: float | None


@dataclass(frozen=True)
class VentSample:
    local_time: datetime
    blh_m: float | None
    wind_kmh: float | None

    @property
    def index_m2s(self) -> float | None:
        if self.blh_m is None or self.wind_kmh is None:
            return None
        return self.blh_m * self.wind_kmh / 3.6


@dataclass
class StubbleInputs:
    now: datetime
    fires: list[FireCount] | None      # None = no fresh fire data
    winds: list[WindSample]
    delhi: list[VentSample]
    target: tuple[float, float]         # Delhi lat, lon


@dataclass
class StubbleAssessment:
    level: str                          # none | watch | likely | unknown
    headline: str
    reasons: list[str] = field(default_factory=list)
    features: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.level != "unknown"


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Initial great-circle bearing from point 1 to point 2, degrees clockwise from north."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(x, y)) + 360) % 360


def angle_diff(a: float, b: float) -> float:
    return abs((a - b + 180) % 360 - 180)


def compass(deg: float) -> str:
    names = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
             "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
    return names[round(deg / 22.5) % 16]


def carries_to_target(w: WindSample, target: tuple[float, float], p: dict) -> bool | None:
    """Wind *from* the opposite of the point->Delhi bearing, at a transporting speed."""
    if w.dir_from_deg is None or w.speed_kmh is None:
        return None
    needed_from = (bearing_deg(w.lat, w.lon, *target) + 180) % 360
    return (angle_diff(w.dir_from_deg, needed_from) <= p["direction_tolerance_deg"]
            and p["speed_min_kmh"] <= w.speed_kmh <= p["speed_max_kmh"])


def assess(inp: StubbleInputs, params: dict | None = None) -> StubbleAssessment:
    p = {**DEFAULTS, **(params or {})}
    features: dict = {"version": VERSION, "as_of": inp.now.isoformat()}

    # 1. fire load ------------------------------------------------------------------------
    if not inp.fires:
        return StubbleAssessment("unknown", "Stubble smoke: unknown (no recent fire data)",
                                 ["No FIRMS detections stored from the last day; check the fires source."],
                                 features)
    busiest = max(inp.fires, key=lambda f: f.count_24h)
    fires = busiest.count_24h
    features.update(fires_24h=fires, fires_48h=max(f.count_48h for f in inp.fires),
                    frp_24h_mw=round(busiest.frp_24h_mw), fires_product=busiest.product)
    fire_line = (f"Fire belt: {fires} detections in 24 h ({busiest.product}, the busiest satellite), "
                 f"{busiest.frp_24h_mw:.0f} MW total FRP")

    # 2. transport ------------------------------------------------------------------------
    horizon = inp.now + timedelta(hours=p["window_hours"])
    window = [w for w in inp.winds if inp.now <= w.valid_at < horizon]
    judged = [(w, carries_to_target(w, inp.target, p)) for w in window]
    judged = [(w, c) for w, c in judged if c is not None]
    if not judged:
        return StubbleAssessment("unknown", "Stubble smoke: unknown (no wind forecast)",
                                 [fire_line, "No wind forecast stored for the fire belt."], features)
    share = sum(c for _, c in judged) / len(judged)
    by_point: dict[str, list[bool]] = {}
    for w, c in judged:
        by_point.setdefault(w.point, []).append(c)
    top = sorted(by_point.items(), key=lambda kv: -sum(kv[1]) / len(kv[1]))[:3]
    dirs = [w.dir_from_deg for w, _ in judged]
    mean_dir = math.degrees(math.atan2(sum(math.sin(math.radians(d)) for d in dirs),
                                       sum(math.cos(math.radians(d)) for d in dirs))) % 360
    features.update(transport_share=round(share, 3), transport_hours=len(judged),
                    mean_wind_from_deg=round(mean_dir))
    wind_line = (f"Winds over the belt (850 hPa, next {p['window_hours']} h): toward Delhi "
                 f"{share:.0%} of the time, mostly from the {compass(mean_dir)}; "
                 + ", ".join(f"{k.title()} {sum(v) / len(v):.0%}" for k, v in top))

    # 3. trapping -------------------------------------------------------------------------
    day_max: dict = {}
    for v in inp.delhi:
        if (inp.now <= v.local_time < inp.now + timedelta(hours=48)
                and DAYTIME[0] <= v.local_time.time() <= DAYTIME[1] and v.index_m2s is not None):
            d = v.local_time.date()
            day_max[d] = max(day_max.get(d, 0.0), v.index_m2s)
    if day_max:
        worst_day = min(day_max, key=day_max.get)
        vent = day_max[worst_day]
        trapping = vent < p["ventilation_poor_m2s"]
        features.update(ventilation_min_daymax_m2s=round(vent))
        vent_line = (f"Delhi ventilation: best daytime index on {worst_day:%a} only {vent:,.0f} m²/s "
                     f"({'poor: smoke would linger' if trapping else 'enough to flush'}, "
                     f"threshold {p['ventilation_poor_m2s']:,})")
    else:
        trapping, vent_line = False, "Delhi ventilation: no forecast (not counted)"
    features["trapping"] = trapping

    # combine -----------------------------------------------------------------------------
    reasons = [fire_line, wind_line, vent_line]
    if fires < p["fires_elevated"]:
        level, why = "none", f"few fires: {fires} in 24 h, threshold {p['fires_elevated']}"
    elif share < p["transport_partial"]:
        level, why = "none", "winds aren't carrying smoke toward Delhi"
    elif share >= p["transport_favourable"] and (fires >= p["fires_high"] or trapping):
        level, why = "likely", ("busy fire belt and winds toward Delhi"
                                + (", and Delhi can't ventilate" if trapping else ""))
    else:
        level, why = "watch", "fires and winds partly line up"
    features["level"] = level
    when = "in the next 12–48 h" if level != "none" else ""
    headline = f"Stubble smoke: {level}{' ' + when if when else ''} ({why})"
    return StubbleAssessment(level, headline, reasons, features)
