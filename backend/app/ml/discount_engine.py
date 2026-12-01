import datetime as dt
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.ml.features import FEATURE_NAMES, UrgencyFeatures, build_features
from app.ml.train_urgency_model import MODEL_PATH
from app.routes_config import Route
from app.schemas import EarthquakeData

# Guardrails: the ML urgency score (0-1) is mapped onto this discount range —
# it can never push a discount below/above these bounds, no matter what the
# model predicts.
MIN_DISCOUNT_PERCENT = 5.0
MAX_DISCOUNT_PERCENT = 35.0

# A route is only eligible if its origin province was hit by a real,
# affecting earthquake within this window and at/above this magnitude —
# this is the "only tickets departing the affected city" rule. Smaller
# earthquakes are still ingested and shown in the UI; they just don't
# trigger a discount.
ELIGIBILITY_WINDOW_HOURS = 72.0
ELIGIBILITY_MIN_MAGNITUDE = 6.0


class ModelNotTrainedError(Exception):
    """Raised when urgency_model.pkl doesn't exist yet. This is a setup problem
    (run `python -m app.ml.train_urgency_model`), not a data-availability
    problem — it must never be papered over by guessing a discount."""


@dataclass(frozen=True)
class DiscountResult:
    eligible: bool
    route_id: str
    reason: str
    triggering_earthquake: EarthquakeData | None = None
    features: UrgencyFeatures | None = None
    urgency_score: float = 0.0
    discount_percent: float = 0.0


@lru_cache
def _load_model(model_path: Path = MODEL_PATH):
    if not model_path.exists():
        raise ModelNotTrainedError(
            f"Urgency model not found ({model_path}). Train it first with: "
            "python -m app.ml.train_urgency_model"
        )
    import joblib

    return joblib.load(model_path)


def score_urgency(features: UrgencyFeatures) -> float:
    model = _load_model()
    raw_score = float(model.predict([features.as_vector()])[0])
    return min(max(raw_score, 0.0), 1.0)


def urgency_to_discount_percent(urgency_score: float) -> float:
    span = MAX_DISCOUNT_PERCENT - MIN_DISCOUNT_PERCENT
    return round(MIN_DISCOUNT_PERCENT + urgency_score * span, 2)


def explain_urgency_score(features: UrgencyFeatures) -> dict[str, float]:
    """Per-feature SHAP contributions to the urgency score, so the API/UI can
    show *why* a discount came out the way it did."""
    import numpy as np
    import shap

    model = _load_model()
    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(np.array([features.as_vector()]))
    return dict(zip(FEATURE_NAMES, (float(v) for v in shap_values[0])))


def _select_triggering_earthquake(
    route: Route, earthquakes: list[EarthquakeData], now: dt.datetime
) -> EarthquakeData | None:
    cutoff = now - dt.timedelta(hours=ELIGIBILITY_WINDOW_HOURS)
    candidates = [
        eq
        for eq in earthquakes
        if eq.province == route.origin_city
        and eq.magnitude >= ELIGIBILITY_MIN_MAGNITUDE
        and eq.occurred_at >= cutoff
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda eq: eq.magnitude)


def evaluate_route(
    route: Route, earthquakes: list[EarthquakeData], now: dt.datetime | None = None
) -> DiscountResult:
    """Decide whether `route` currently qualifies for a discount, using only
    real earthquakes matching its origin province. Returns eligible=False with
    discount_percent=0 when nothing qualifies — never a guessed discount."""
    now = now or dt.datetime.now()
    earthquake = _select_triggering_earthquake(route, earthquakes, now)
    if earthquake is None:
        return DiscountResult(
            eligible=False,
            route_id=route.id,
            reason=(
                f"No M{ELIGIBILITY_MIN_MAGNITUDE:.1f}+ earthquake in {route.origin_city} "
                f"in the last {ELIGIBILITY_WINDOW_HOURS:.0f} hours — discounts start at "
                f"M{ELIGIBILITY_MIN_MAGNITUDE:.1f}"
            ),
        )

    features = build_features(
        magnitude=earthquake.magnitude,
        depth_km=earthquake.depth_km,
        epicenter_lat=earthquake.latitude,
        epicenter_lon=earthquake.longitude,
        city_lat=route.origin_lat,
        city_lon=route.origin_lon,
        occurred_at=earthquake.occurred_at,
        now=now,
    )
    urgency_score = score_urgency(features)
    discount_percent = urgency_to_discount_percent(urgency_score)

    return DiscountResult(
        eligible=True,
        route_id=route.id,
        reason=(
            f"M{earthquake.magnitude:.1f} earthquake in {route.origin_city} "
            f"(eventID {earthquake.event_id})"
        ),
        triggering_earthquake=earthquake,
        features=features,
        urgency_score=urgency_score,
        discount_percent=discount_percent,
    )
