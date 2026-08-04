"""Trains the urgency-scoring regression model.

There is no labeled real-world dataset for "how urgent is this earthquake for
discount purposes" — nobody has ever hand-labeled that. So, as documented in
the project plan, we train against a domain-rule-derived synthetic *training
target* (magnitude/depth/distance/recency combined into a 0-1 score, plus
noise) sampled over a synthetic feature grid. This is a standard technique
for bootstrapping a learned scorer in the absence of labels; it is NOT the
same thing as fabricating real earthquake or fare data — no synthetic value
from this script ever reaches a user-facing earthquake or price. The model
it produces just learns a smoothed, non-linear version of the domain rule
that `discount_engine.py` then applies to REAL earthquakes and REAL fares.

Run as: python -m app.ml.train_urgency_model
"""

import logging
from pathlib import Path

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split

from app.ml.features import FEATURE_NAMES

logger = logging.getLogger(__name__)

MODEL_PATH = Path(__file__).parent / "urgency_model.pkl"

N_SAMPLES = 5000
RANDOM_STATE = 42

MAGNITUDE_RANGE = (3.0, 7.5)
DEPTH_RANGE_KM = (1.0, 60.0)
DISTANCE_RANGE_KM = (0.0, 300.0)
RECENCY_RANGE_HOURS = (0.0, 96.0)
LABEL_NOISE_STD = 0.03


def _clip01(x: np.ndarray) -> np.ndarray:
    return np.clip(x, 0.0, 1.0)


def _rule_based_urgency(
    magnitude: np.ndarray, depth_km: np.ndarray, distance_km: np.ndarray, recency_hours: np.ndarray
) -> np.ndarray:
    magnitude_component = _clip01((magnitude - 3.0) / 5.0)
    depth_component = _clip01(1 - depth_km / 30.0)
    distance_component = _clip01(1 - distance_km / 150.0)
    recency_component = _clip01(1 - recency_hours / 72.0)

    return (
        0.5 * magnitude_component
        + 0.15 * depth_component
        + 0.2 * distance_component
        + 0.15 * recency_component
    )


def _make_synthetic_training_set(
    n_samples: int, rng: np.random.Generator
) -> tuple[np.ndarray, np.ndarray]:
    magnitude = rng.uniform(*MAGNITUDE_RANGE, n_samples)
    depth_km = rng.uniform(*DEPTH_RANGE_KM, n_samples)
    distance_km = rng.uniform(*DISTANCE_RANGE_KM, n_samples)
    recency_hours = rng.uniform(*RECENCY_RANGE_HOURS, n_samples)

    label = _rule_based_urgency(magnitude, depth_km, distance_km, recency_hours)
    label = _clip01(label + rng.normal(0, LABEL_NOISE_STD, n_samples))

    features = np.column_stack([magnitude, depth_km, distance_km, recency_hours])
    return features, label


def train() -> RandomForestRegressor:
    rng = np.random.default_rng(RANDOM_STATE)
    x, y = _make_synthetic_training_set(N_SAMPLES, rng)
    x_train, x_test, y_train, y_test = train_test_split(
        x, y, test_size=0.2, random_state=RANDOM_STATE
    )

    model = RandomForestRegressor(n_estimators=200, max_depth=6, random_state=RANDOM_STATE)
    model.fit(x_train, y_train)

    predictions = model.predict(x_test)
    r2 = r2_score(y_test, predictions)
    mae = mean_absolute_error(y_test, predictions)
    logger.info("urgency_model eğitildi: R²=%.4f, MAE=%.4f", r2, mae)
    print(f"Feature names: {FEATURE_NAMES}")
    print(f"Test R²: {r2:.4f}")
    print(f"Test MAE: {mae:.4f}")
    print(
        "Feature importances:",
        dict(zip(FEATURE_NAMES, model.feature_importances_.round(4).tolist())),
    )

    return model


def main() -> None:
    import joblib

    model = train()
    joblib.dump(model, MODEL_PATH)
    print(f"Model kaydedildi: {MODEL_PATH}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
