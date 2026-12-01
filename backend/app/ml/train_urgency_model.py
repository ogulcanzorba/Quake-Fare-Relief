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

Besides the model, this writes `urgency_model_metrics.json` (a small "model
card"): the offline metrics, how faithfully the model reproduces the rule it
imitates, and everything needed to reproduce the run. Note that a high R² here
only means "the model can imitate the rule" — the test set comes from the same
rule. Real-world validity is checked separately by validate_urgency_model.py.
"""

import datetime as dt
import json
import logging
from pathlib import Path

import numpy as np
import sklearn
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split

from app.ml.features import FEATURE_NAMES

logger = logging.getLogger(__name__)

MODEL_PATH = Path(__file__).parent / "urgency_model.pkl"
METRICS_PATH = Path(__file__).parent / "urgency_model_metrics.json"

N_SAMPLES = 5000
RANDOM_STATE = 42

MAGNITUDE_RANGE = (3.0, 7.5)
DEPTH_RANGE_KM = (1.0, 60.0)
DISTANCE_RANGE_KM = (0.0, 300.0)
RECENCY_RANGE_HOURS = (0.0, 96.0)
LABEL_NOISE_STD = 0.03

RULE_WEIGHTS = {"magnitude": 0.5, "depth_km": 0.15, "distance_km": 0.2, "recency_hours": 0.15}
HYPERPARAMETERS = {"n_estimators": 200, "max_depth": 6, "random_state": RANDOM_STATE}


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
        RULE_WEIGHTS["magnitude"] * magnitude_component
        + RULE_WEIGHTS["depth_km"] * depth_component
        + RULE_WEIGHTS["distance_km"] * distance_component
        + RULE_WEIGHTS["recency_hours"] * recency_component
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


def _rule_fidelity(model: RandomForestRegressor, x_test: np.ndarray) -> dict:
    """How closely the model reproduces the noise-free rule, overall and per
    urgency band. Tree ensembles average leaf values, so they pull extreme
    targets toward the mean — this makes that visible instead of hiding it."""
    rule = _rule_based_urgency(*x_test.T)
    error = model.predict(x_test) - rule
    bands = {}
    for low, high in [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.0)]:
        in_band = (rule >= low) & (rule < high if high < 1.0 else rule <= high)
        if in_band.any():
            bands[f"{low:.1f}-{high:.1f}"] = {
                "n": int(in_band.sum()),
                "mean_signed_error": round(float(error[in_band].mean()), 4),
            }
    return {
        "mae_vs_noise_free_rule": round(float(np.abs(error).mean()), 4),
        "max_abs_error_vs_rule": round(float(np.abs(error).max()), 4),
        "signed_error_by_rule_band": bands,
    }


def train() -> tuple[RandomForestRegressor, dict]:
    rng = np.random.default_rng(RANDOM_STATE)
    x, y = _make_synthetic_training_set(N_SAMPLES, rng)
    x_train, x_test, y_train, y_test = train_test_split(
        x, y, test_size=0.2, random_state=RANDOM_STATE
    )

    model = RandomForestRegressor(**HYPERPARAMETERS)
    model.fit(x_train, y_train)

    predictions = model.predict(x_test)
    r2 = r2_score(y_test, predictions)
    mae = mean_absolute_error(y_test, predictions)
    logger.info("urgency_model eğitildi: R²=%.4f, MAE=%.4f", r2, mae)

    metrics = {
        "model": "RandomForestRegressor",
        "trained_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "sklearn_version": sklearn.__version__,
        "hyperparameters": HYPERPARAMETERS,
        "features": FEATURE_NAMES,
        "training_data": {
            "kind": "synthetic, labelled by a transparent domain rule plus noise",
            "n_samples": N_SAMPLES,
            "test_size": 0.2,
            "random_state": RANDOM_STATE,
            "label_noise_std": LABEL_NOISE_STD,
            "rule_weights": RULE_WEIGHTS,
            "feature_ranges": {
                "magnitude": MAGNITUDE_RANGE,
                "depth_km": DEPTH_RANGE_KM,
                "distance_km": DISTANCE_RANGE_KM,
                "recency_hours": RECENCY_RANGE_HOURS,
            },
        },
        "test_metrics": {
            "r2": round(float(r2), 4),
            "mae": round(float(mae), 4),
            "note": "Test labels come from the same rule: this measures imitation, not real-world validity.",
        },
        "rule_fidelity": _rule_fidelity(model, x_test),
        "feature_importances": dict(
            zip(FEATURE_NAMES, model.feature_importances_.round(4).tolist())
        ),
    }
    return model, metrics


def main() -> None:
    import joblib

    model, metrics = train()
    joblib.dump(model, MODEL_PATH)
    METRICS_PATH.write_text(json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(metrics, indent=2, ensure_ascii=False))
    print(f"Model kaydedildi: {MODEL_PATH}")
    print(f"Metrikler kaydedildi: {METRICS_PATH}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
