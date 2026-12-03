from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from saans.plan.stubble import (
    FireCount, StubbleInputs, VentSample, WindSample, angle_diff, assess, bearing_deg, compass,
)

IST = ZoneInfo("Asia/Kolkata")
NOW = datetime(2026, 11, 4, 0, 30, tzinfo=timezone.utc)  # 06:00 IST, peak-season morning
DELHI = (28.63, 77.22)
BELT = {"amritsar": (31.63, 74.87), "bathinda": (30.21, 74.95), "ludhiana": (30.90, 75.85),
        "patiala": (30.34, 76.39), "hisar": (29.15, 75.72), "karnal": (29.69, 76.99)}


def winds(dir_from=None, speed=18.0, hours=36, toward_delhi=False):
    out = []
    for key, (lat, lon) in BELT.items():
        d = (bearing_deg(lat, lon, *DELHI) + 180) % 360 if toward_delhi else dir_from
        for h in range(hours):
            out.append(WindSample(key, lat, lon, NOW + timedelta(hours=h), d, speed))
    return out


def vent(index_m2s=9000.0):
    start = NOW.astimezone(IST).replace(minute=30)
    # wind 5 km/h, so blh = index * 3.6 / 5 gives exactly index_m2s
    return [VentSample(start + timedelta(hours=h), index_m2s * 3.6 / 5, 5.0) for h in range(48)]


def fires(n24, n48=None, product="VIIRS_NOAA20_NRT"):
    return [FireCount(product, n24, n48 or n24 * 2, n24 * 4.5),
            FireCount("VIIRS_NOAA21_NRT", n24 // 2, n24, n24 * 2.0)]


def run(f, w, v=None):
    return assess(StubbleInputs(NOW, f, w, v if v is not None else vent(), DELHI))


def test_geometry():
    # Ludhiana -> Delhi heads SSE, so smoke needs wind *from* the NNW
    b = bearing_deg(*BELT["ludhiana"], *DELHI)
    assert 140 < b < 160 and compass((b + 180) % 360) == "NNW"
    assert angle_diff(350, 10) == 20 and angle_diff(10, 350) == 20


def test_peak_fires_with_winds_toward_delhi_is_likely():
    a = run(fires(420), winds(toward_delhi=True))
    assert a.level == "likely"
    assert a.headline == "Stubble smoke: likely in the next 12–48 h (busy fire belt and winds toward Delhi)"
    assert a.features["fires_24h"] == 420 and a.features["transport_share"] == 1.0
    assert a.reasons[0].startswith("Fire belt: 420 detections in 24 h (VIIRS_NOAA20_NRT")


def test_busy_belt_but_southeasterly_winds_is_none():
    a = run(fires(420), winds(dir_from=135))  # wind from the SE blows smoke away from Delhi
    assert a.level == "none" and "winds aren't carrying smoke toward Delhi" in a.headline


def test_few_fires_is_none_even_with_perfect_winds():
    a = run(fires(70), winds(toward_delhi=True))
    assert a.headline == "Stubble smoke: none (few fires: 70 in 24 h, threshold 150)"


def test_shoulder_season_needs_trapping_to_reach_likely():
    shoulder = fires(200)
    assert run(shoulder, winds(toward_delhi=True), vent(9000)).level == "watch"
    trapped = run(shoulder, winds(toward_delhi=True), vent(3000))
    assert trapped.level == "likely" and "Delhi can't ventilate" in trapped.headline
    assert trapped.features["trapping"] is True


def test_partial_transport_is_watch():
    w = winds(toward_delhi=True)
    # make 2 of 3 hours blow from the SE
    w = [x if i % 3 == 0 else WindSample(x.point, x.lat, x.lon, x.valid_at, 135, x.speed_kmh)
         for i, x in enumerate(w)]
    a = run(fires(420), w)
    assert a.level == "watch" and a.features["transport_share"] == pytest.approx(0.333, abs=0.01)


@pytest.mark.parametrize("speed, expected", [(4, "none"), (18, "likely"), (55, "none")])
def test_calm_or_gale_doesnt_transport(speed, expected):
    assert run(fires(420), winds(toward_delhi=True, speed=speed)).level == expected


def test_busiest_satellite_is_used_when_one_drops_out():
    # 2026: S-NPP reported 0 after 3 Nov; the count must not be dragged down by it
    f = fires(400) + [FireCount("VIIRS_SNPP_NRT", 0, 0, 0.0)]
    assert run(f, winds(toward_delhi=True)).features["fires_24h"] == 400


def test_missing_inputs_are_unknown_not_none():
    assert run(None, winds(toward_delhi=True)).level == "unknown"
    assert run(fires(400), []).level == "unknown"
    no_vent = run(fires(400), winds(toward_delhi=True), v=[])
    assert no_vent.level == "likely" and "no forecast (not counted)" in no_vent.reasons[2]


def test_only_the_forecast_window_counts():
    past = [WindSample(k, la, lo, NOW - timedelta(hours=5), 330, 18) for k, (la, lo) in BELT.items()]
    assert run(fires(400), past).level == "unknown"


def test_config_numbers_print_without_decimals(config):
    from saans.plan.stubble import assess
    a = assess(StubbleInputs(NOW, fires(70), winds(toward_delhi=True), vent(), DELHI), config.stubble)
    assert "threshold 150)" in a.headline and "next 36 h" in a.reasons[1] and "6,000)" in a.reasons[2]
