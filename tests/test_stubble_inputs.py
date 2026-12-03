from __future__ import annotations

from datetime import timedelta

from saans.plan.stubble_inputs import load_fires
from tests.conftest import NOW


def _seed(ctx, fetched_at):
    raw = ctx.store.save(source="firms", url="u", fetched_at=fetched_at, body=b"latitude,longitude\n",
                         status_code=200, content_type="text/csv", ok=True)
    rows = [  # (lat, lon, hours ago)
        (30.9, 75.85, 2), (30.2, 74.95, 10),   # Punjab, last 24 h
        (29.7, 76.99, 30),                     # Haryana, 24-48 h ago
        (28.6, 77.2, 3),                       # inside the Delhi-NCR exclusion box
    ]
    for i, (lat, lon, ago) in enumerate(rows):
        ctx.conn.execute(
            "INSERT INTO fire_hotspots (product, lat, lon, acquired_at, raw_id, frp_mw) VALUES (?,?,?,?,?,?)",
            ("VIIRS_NOAA20_NRT", lat, lon, (NOW - timedelta(hours=ago)).strftime("%Y-%m-%dT%H:%M:%SZ"),
             raw.id, 5.0 + i))
    ctx.conn.commit()


def test_counts_exclude_delhi_ncr_and_split_24_48h(ctx):
    _seed(ctx, NOW - timedelta(hours=1))
    (f,) = load_fires(ctx.conn, ctx.config, NOW)
    assert (f.count_24h, f.count_48h, f.frp_24h_mw) == (2, 3, 11.0)


def test_stale_fire_data_is_none_not_zero(ctx):
    _seed(ctx, NOW - timedelta(hours=31))
    assert load_fires(ctx.conn, ctx.config, NOW) is None


def test_no_fetch_at_all_is_none(ctx):
    assert load_fires(ctx.conn, ctx.config, NOW) is None
