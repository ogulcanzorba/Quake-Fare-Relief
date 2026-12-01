"""Behavioural tests for the trained urgency model.

There are no real-world urgency labels, so these tests check domain
expectations that must hold regardless of labels ("directional expectation"
tests): a stronger, shallower, closer or more recent earthquake must never
make a route *less* urgent. They run against the real committed model file.

Tree ensembles are piecewise-constant averages, so tiny wiggles are possible;
measured worst case is ~0.0006 urgency (≈0.02 discount percentage points), so
anything above MONOTONIC_TOLERANCE is treated as a real violation.
"""

import itertools
import json

import numpy as np
import pytest

from app.ml.discount_engine import _load_model
from app.ml.features import FEATURE_NAMES
from app.ml.train_urgency_model import MAGNITUDE_RANGE, METRICS_PATH

MONOTONIC_TOLERANCE = 0.001

GRIDS = {
    "magnitude": np.round(np.arange(3.0, 7.51, 0.1), 2),
    "depth_km": np.arange(1.0, 60.1, 2.0),
    "distance_km": np.arange(0.0, 300.1, 5.0),
    "recency_hours": np.arange(0.0, 96.1, 2.0),
}
# +1: urgency must not go down as the feature grows; -1: must not go up.
EXPECTED_DIRECTION = {"magnitude": +1, "depth_km": -1, "distance_km": -1, "recency_hours": -1}
CONTEXT_VALUES = {
    "magnitude": [5.0, 6.0, 7.0],
    "depth_km": [5.0, 10.0, 30.0],
    "distance_km": [0.0, 50.0, 150.0],
    "recency_hours": [0.0, 24.0, 48.0],
}


def _sweep(feature: str, context: dict[str, float]) -> np.ndarray:
    rows = []
    for value in GRIDS[feature]:
        row = {**context, feature: value}
        rows.append([row[name] for name in FEATURE_NAMES])
    return _load_model().predict(np.array(rows))


@pytest.mark.parametrize("feature", FEATURE_NAMES)
def test_urgency_moves_in_the_expected_direction(feature):
    others = [name for name in FEATURE_NAMES if name != feature]
    worst_violation = 0.0
    for combo in itertools.product(*(CONTEXT_VALUES[name] for name in others)):
        predictions = _sweep(feature, dict(zip(others, combo)))
        steps = np.diff(predictions) * EXPECTED_DIRECTION[feature]  # should all be >= 0
        worst_violation = max(worst_violation, float(-steps.min()))

    assert worst_violation <= MONOTONIC_TOLERANCE, (
        f"urgency moved the wrong way along {feature} by {worst_violation:.4f}"
    )


def test_urgency_stays_within_0_1_even_outside_training_ranges():
    rng = np.random.default_rng(0)
    extreme = np.column_stack([
        rng.uniform(0.0, 10.0, 2000),    # magnitudes far outside 3.0-7.5
        rng.uniform(0.0, 700.0, 2000),   # very deep events
        rng.uniform(0.0, 2000.0, 2000),  # very far away
        rng.uniform(0.0, 500.0, 2000),   # very old
    ])
    predictions = _load_model().predict(extreme)
    assert predictions.min() >= 0.0
    assert predictions.max() <= 1.0


def test_known_limitation_no_extrapolation_beyond_training_magnitude():
    """Documents (rather than hides) a known limitation: trees cannot
    extrapolate, so magnitudes above the training maximum score the same as
    the maximum itself. If a future model fixes this, update this test."""
    context = {"depth_km": 10.0, "distance_km": 0.0, "recency_hours": 0.0}
    rows = [
        [{**context, "magnitude": m}[name] for name in FEATURE_NAMES]
        for m in (MAGNITUDE_RANGE[1], 8.5, 9.5)
    ]
    at_max, m85, m95 = _load_model().predict(np.array(rows))
    assert m85 == pytest.approx(at_max)
    assert m95 == pytest.approx(at_max)


def test_model_card_matches_the_model():
    card = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    model = _load_model()

    assert card["features"] == FEATURE_NAMES
    assert card["hyperparameters"]["n_estimators"] == model.n_estimators
    assert card["hyperparameters"]["max_depth"] == model.max_depth
    assert set(card["feature_importances"]) == set(FEATURE_NAMES)
