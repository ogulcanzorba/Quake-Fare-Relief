"""External validation of the urgency model against an independent, real-world
signal: USGS data for real earthquakes in and around Turkey.

The model is trained on rule-derived labels (see train_urgency_model.py), so its
test R² only proves it can imitate the rule. This script asks a different
question: does the model rank REAL earthquakes the way an independent source
does? For every M5+ event since 2000 in a Turkey bounding box, USGS publishes:

- `mmi`:   maximum Modified Mercalli shaking intensity (ShakeMap estimate)
- `alert`: PAGER impact level (green < yellow < orange < red), an estimate of
           fatalities / economic losses

We score each event as if the route's city sat at the epicentre right after the
event (distance 0 km, recency 0 h), so only magnitude and depth vary, and
compare rankings with Spearman's rank correlation. Two baselines keep this
honest: magnitude alone, and the noise-free rule the model was trained on.

Limitations (also written into the output): this validates the magnitude/depth
part only — not the distance or recency weights — and USGS magnitudes are
mostly Mw, while AFAD reports ML or Mw.

Run as: python -m app.ml.validate_urgency_model   (needs network access)
Writes: app/ml/urgency_model_validation.json
"""

import datetime as dt
import json
from pathlib import Path

import httpx
import numpy as np

from app.ml.discount_engine import _load_model, urgency_to_discount_percent
from app.ml.features import FEATURE_NAMES
from app.ml.train_urgency_model import MAGNITUDE_RANGE, _rule_based_urgency

VALIDATION_PATH = Path(__file__).parent / "urgency_model_validation.json"

USGS_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"
USGS_QUERY = {
    "format": "geojson",
    "starttime": "2000-01-01",
    "minmagnitude": 5,
    "minlatitude": 35.8,
    "maxlatitude": 42.2,
    "minlongitude": 25.6,
    "maxlongitude": 44.9,
    "orderby": "time",
}
USER_AGENT = "quake-fare-relief-portfolio-project/1.0"
PAGER_LEVELS = ["green", "yellow", "orange", "red"]


def _fetch_usgs_events() -> list[dict]:
    response = httpx.get(USGS_URL, params=USGS_QUERY, headers={"User-Agent": USER_AGENT}, timeout=60)
    response.raise_for_status()
    events = []
    for feature in response.json()["features"]:
        props = feature["properties"]
        lon, lat, depth_km = feature["geometry"]["coordinates"]
        events.append({
            "place": props.get("place"),
            "time_utc": dt.datetime.fromtimestamp(props["time"] / 1000, dt.timezone.utc)
            .isoformat(timespec="seconds"),
            "magnitude": float(props["mag"]),
            "depth_km": max(float(depth_km), 0.0),
            "mmi": props.get("mmi"),
            "alert": props.get("alert"),
        })
    return events


def _epicentral_features(events: list[dict]) -> np.ndarray:
    # City at the epicentre, right after the event: only magnitude and depth vary.
    columns = {
        "magnitude": [e["magnitude"] for e in events],
        "depth_km": [e["depth_km"] for e in events],
        "distance_km": [0.0] * len(events),
        "recency_hours": [0.0] * len(events),
    }
    return np.column_stack([columns[name] for name in FEATURE_NAMES])


def _spearman(a, b) -> dict:
    # Lazy import: the API imports VALIDATION_PATH from this module and
    # shouldn't pay for loading scipy at startup.
    from scipy.stats import spearmanr

    result = spearmanr(a, b)
    return {"rho": round(float(result.statistic), 3), "p_value": float(f"{result.pvalue:.2e}")}


def validate() -> dict:
    events = _fetch_usgs_events()
    x = _epicentral_features(events)
    model_scores = _load_model().predict(x)
    rule_scores = _rule_based_urgency(*x.T)
    magnitudes = x[:, FEATURE_NAMES.index("magnitude")]
    for event, score in zip(events, model_scores):
        event["urgency"] = round(float(score), 3)
        event["discount_percent"] = urgency_to_discount_percent(float(score))

    with_mmi = [i for i, e in enumerate(events) if e["mmi"] is not None]
    mmi = [events[i]["mmi"] for i in with_mmi]
    with_alert = [i for i, e in enumerate(events) if e["alert"] in PAGER_LEVELS]
    alert_rank = [PAGER_LEVELS.index(events[i]["alert"]) for i in with_alert]

    pager_by_level = {}
    for level in PAGER_LEVELS:
        scores = [model_scores[i] for i in with_alert if events[i]["alert"] == level]
        if scores:
            pager_by_level[level] = {
                "n": len(scores),
                "mean_urgency": round(float(np.mean(scores)), 3),
                "mean_discount_percent": urgency_to_discount_percent(float(np.mean(scores))),
            }
    means = [pager_by_level[level]["mean_urgency"] for level in PAGER_LEVELS if level in pager_by_level]

    return {
        "run_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "source": "USGS ComCat (earthquake.usgs.gov/fdsnws/event/1), public, no API key",
        "query": USGS_QUERY,
        "n_events": len(events),
        "n_above_training_magnitude": sum(e["magnitude"] > MAGNITUDE_RANGE[1] for e in events),
        "scoring": "epicentral: distance_km=0, recency_hours=0; only magnitude and depth vary",
        "vs_usgs_mmi": {
            "n": len(with_mmi),
            "model": _spearman(model_scores[with_mmi], mmi),
            "baseline_magnitude_only": _spearman(magnitudes[with_mmi], mmi),
            "baseline_noise_free_rule": _spearman(rule_scores[with_mmi], mmi),
        },
        "vs_usgs_pager_alert": {
            "n": len(with_alert),
            "model": _spearman(model_scores[with_alert], alert_rank),
            "baseline_magnitude_only": _spearman(magnitudes[with_alert], alert_rank),
            "mean_urgency_by_level": pager_by_level,
            "levels_in_increasing_order": bool(all(a < b for a, b in zip(means, means[1:]))),
        },
        "top_events_by_mmi": sorted(
            (events[i] for i in with_mmi), key=lambda e: e["mmi"], reverse=True
        )[:10],
        "limitations": [
            "Validates the magnitude/depth part of the model only; distance and recency weights "
            "are not covered because USGS mmi/alert describe the event, not a specific city.",
            "USGS magnitudes are mostly Mw; AFAD (used in production) reports ML or Mw.",
            "PAGER estimates impact (fatalities/losses), which also depends on population and "
            "building stock, not just shaking.",
            f"Events above M{MAGNITUDE_RANGE[1]} are outside the training range and score the same "
            "as M7.5 (trees cannot extrapolate).",
        ],
    }


def main() -> None:
    report = validate()
    VALIDATION_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "top_events_by_mmi"}, indent=2, ensure_ascii=False))
    print(f"Doğrulama raporu kaydedildi: {VALIDATION_PATH}")


if __name__ == "__main__":
    main()
