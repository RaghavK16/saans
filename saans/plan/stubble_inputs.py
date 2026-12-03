"""Build StubbleInputs from the database, and store assessments (the only I/O for stubble)."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from saans.config import Config
from saans.plan.stubble import (
    VERSION, FireCount, StubbleAssessment, StubbleInputs, VentSample, WindSample, assess,
)

FIRE_DATA_MAX_AGE = timedelta(hours=30)
TARGET_KEY = "delhi"


def _utc(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_fires(conn: sqlite3.Connection, config: Config, now: datetime) -> list[FireCount] | None:
    last = conn.execute("SELECT MAX(fetched_at) FROM raw_responses WHERE source='firms' AND ok=1").fetchone()[0]
    if last is None or now - _utc(last) > FIRE_DATA_MAX_AGE:
        return None
    excl = " AND ".join(
        "NOT (lon BETWEEN ? AND ? AND lat BETWEEN ? AND ?)" for _ in config.fire_exclude) or "1"
    args = [v for w, s, e, n in config.fire_exclude for v in (w, e, s, n)]
    rows = conn.execute(
        f"""SELECT product,
                   SUM(acquired_at >= ?), COUNT(*), COALESCE(SUM(CASE WHEN acquired_at >= ? THEN frp_mw END), 0)
            FROM fire_hotspots WHERE acquired_at >= ? AND {excl} GROUP BY product""",
        [_iso(now - timedelta(hours=24)), _iso(now - timedelta(hours=24)), _iso(now - timedelta(hours=48)), *args],
    ).fetchall()
    return [FireCount(r[0], int(r[1] or 0), int(r[2]), float(r[3])) for r in rows]


def _latest_weather(conn: sqlite3.Connection, key: str) -> list[sqlite3.Row]:
    latest = conn.execute("SELECT MAX(raw_id) FROM weather_forecast_hourly WHERE location_key = ?",
                          (key,)).fetchone()[0]
    if latest is None:
        return []
    return conn.execute("SELECT * FROM weather_forecast_hourly WHERE raw_id = ? AND location_key = ? "
                        "ORDER BY valid_at", (latest, key)).fetchall()


def load_inputs(conn: sqlite3.Connection, config: Config, now: datetime) -> StubbleInputs:
    tz = ZoneInfo(config.timezone)
    target = next((p for p in config.wind_points if p.key == TARGET_KEY), config.locations["home"])
    winds = []
    for p in config.wind_points:
        if p.key == TARGET_KEY:
            continue
        for r in _latest_weather(conn, p.key):
            upper = r["wind_dir_850_deg"] is not None and r["wind_speed_850_kmh"] is not None
            winds.append(WindSample(
                p.key, p.lat, p.lon, _utc(r["valid_at"]),
                r["wind_dir_850_deg"] if upper else r["wind_dir_deg"],
                r["wind_speed_850_kmh"] if upper else r["wind_speed_kmh"],
            ))
    delhi = [VentSample(_utc(r["valid_at"]).astimezone(tz), r["blh_m"], r["wind_speed_kmh"])
             for r in _latest_weather(conn, target.key)]
    return StubbleInputs(now, load_fires(conn, config, now), winds, delhi, (target.lat, target.lon))


def assess_now(conn: sqlite3.Connection, config: Config, now: datetime) -> StubbleAssessment:
    return assess(load_inputs(conn, config, now), config.stubble)


def record(conn: sqlite3.Connection, config: Config, now: datetime, run_id: int | None) -> StubbleAssessment:
    a = assess_now(conn, config, now)
    conn.execute(
        "INSERT OR REPLACE INTO stubble_assessments VALUES (?,?,?,?,?,?,?)",
        (_iso(now), VERSION, run_id, a.level, _iso(now + timedelta(hours=12)),
         _iso(now + timedelta(hours=48)), json.dumps(a.features, sort_keys=True)),
    )
    conn.commit()
    return a
