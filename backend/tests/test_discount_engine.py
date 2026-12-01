import datetime as dt

import pytest

from app.ml.discount_engine import (
    MAX_DISCOUNT_PERCENT,
    MIN_DISCOUNT_PERCENT,
    evaluate_route,
    explain_urgency_score,
    urgency_to_discount_percent,
)
from app.ml.features import FEATURE_NAMES, UrgencyFeatures, haversine_km
from app.routes_config import ROUTES_BY_ID
from app.schemas import EarthquakeData

MALATYA_ROUTE = ROUTES_BY_ID["malatya-istanbul"]


def _quake(**overrides) -> EarthquakeData:
    defaults = dict(
        event_id="1",
        location="Test",
        province="Malatya",
        district="Merkez",
        latitude=MALATYA_ROUTE.origin_lat,
        longitude=MALATYA_ROUTE.origin_lon,
        depth_km=8.0,
        magnitude=5.5,
        magnitude_type="ML",
        occurred_at=dt.datetime(2026, 8, 4, 10, 0, 0),
    )
    defaults.update(overrides)
    return EarthquakeData(**defaults)


NOW = dt.datetime(2026, 8, 4, 12, 0, 0)


def test_haversine_km_zero_distance_for_identical_points():
    assert haversine_km(41.0, 29.0, 41.0, 29.0) == pytest.approx(0.0, abs=1e-6)


def test_haversine_km_istanbul_to_ankara_is_roughly_correct():
    # known real-world distance ~350km
    distance = haversine_km(41.0082, 28.9784, 39.9334, 32.8597)
    assert 300 < distance < 420


def test_urgency_to_discount_percent_respects_guardrails():
    assert urgency_to_discount_percent(0.0) == MIN_DISCOUNT_PERCENT
    assert urgency_to_discount_percent(1.0) == MAX_DISCOUNT_PERCENT
    mid = urgency_to_discount_percent(0.5)
    assert MIN_DISCOUNT_PERCENT < mid < MAX_DISCOUNT_PERCENT


def test_evaluate_route_not_eligible_without_matching_earthquake():
    other_city_quake = _quake(province="Ankara")
    result = evaluate_route(MALATYA_ROUTE, [other_city_quake], now=NOW)

    assert result.eligible is False
    assert result.discount_percent == 0.0
    assert result.triggering_earthquake is None


def test_evaluate_route_not_eligible_when_earthquake_too_old():
    stale_quake = _quake(occurred_at=NOW - dt.timedelta(hours=200))
    result = evaluate_route(MALATYA_ROUTE, [stale_quake], now=NOW)

    assert result.eligible is False


def test_evaluate_route_not_eligible_below_magnitude_threshold():
    weak_quake = _quake(magnitude=5.9)
    result = evaluate_route(MALATYA_ROUTE, [weak_quake], now=NOW)

    assert result.eligible is False


def test_evaluate_route_eligible_and_within_discount_bounds():
    quake = _quake(magnitude=6.0, occurred_at=NOW - dt.timedelta(hours=1))
    result = evaluate_route(MALATYA_ROUTE, [quake], now=NOW)

    assert result.eligible is True
    assert result.triggering_earthquake.event_id == "1"
    assert MIN_DISCOUNT_PERCENT <= result.discount_percent <= MAX_DISCOUNT_PERCENT
    assert 0.0 <= result.urgency_score <= 1.0


def test_evaluate_route_picks_the_strongest_matching_earthquake():
    weak = _quake(event_id="weak", magnitude=4.1, occurred_at=NOW - dt.timedelta(hours=2))
    strong = _quake(event_id="strong", magnitude=6.5, occurred_at=NOW - dt.timedelta(hours=3))
    result = evaluate_route(MALATYA_ROUTE, [weak, strong], now=NOW)

    assert result.triggering_earthquake.event_id == "strong"


def test_explain_urgency_score_returns_a_contribution_per_feature():
    features = UrgencyFeatures(magnitude=6.0, depth_km=8.0, distance_km=10.0, recency_hours=1.0)

    contributions = explain_urgency_score(features)

    assert set(contributions.keys()) == set(FEATURE_NAMES)
    assert all(isinstance(v, float) for v in contributions.values())
