import datetime as dt
import json
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.ingestion.afad_client import TURKEY_TZ, AfadClientError, fetch_recent_earthquakes
from app.ml.discount_engine import (
    ELIGIBILITY_MIN_MAGNITUDE,
    ELIGIBILITY_WINDOW_HOURS,
    ModelNotTrainedError,
    evaluate_route,
    explain_urgency_score,
)
from app.ml.features import build_features
from app.ml.train_urgency_model import METRICS_PATH
from app.ml.validate_urgency_model import VALIDATION_PATH
from app.repository import (
    delete_test_earthquakes,
    get_latest_fares,
    list_recent_earthquakes,
    upsert_earthquakes,
)
from app.routes_config import ROUTES, ROUTES_BY_ID, TRANSPORT_TYPES
from app.schemas import DiscountedFare, DiscountInfo, EarthquakeData, FareData, MockEarthquakeRequest

router = APIRouter()


def _get_route_or_404(route_id: str):
    route = ROUTES_BY_ID.get(route_id)
    if route is None:
        raise HTTPException(status_code=404, detail=f"Unknown route: {route_id}")
    return route


def _discount_for_route(db: Session, route_id: str) -> DiscountInfo:
    route = _get_route_or_404(route_id)
    earthquakes = list_recent_earthquakes(
        db, hours=int(ELIGIBILITY_WINDOW_HOURS), min_magnitude=ELIGIBILITY_MIN_MAGNITUDE, limit=1000
    )
    earthquake_data = [EarthquakeData.model_validate(row) for row in earthquakes]
    now = dt.datetime.now(TURKEY_TZ).replace(tzinfo=None)

    try:
        result = evaluate_route(route, earthquake_data, now=now)
    except ModelNotTrainedError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return DiscountInfo(
        route_id=result.route_id,
        eligible=result.eligible,
        reason=result.reason,
        urgency_score=result.urgency_score,
        discount_percent=result.discount_percent,
        triggering_earthquake=result.triggering_earthquake,
    )


@router.get("/earthquakes", response_model=list[EarthquakeData])
def get_earthquakes(
    hours: int | None = Query(default=None, gt=0),
    min_magnitude: float | None = Query(default=None, ge=0),
    limit: int = Query(default=200, le=1000, gt=0),
    db: Session = Depends(get_db),
) -> list[EarthquakeData]:
    settings = get_settings()
    hours = settings.afad_lookback_hours if hours is None else hours
    min_magnitude = settings.afad_min_magnitude if min_magnitude is None else min_magnitude
    rows = list_recent_earthquakes(db, hours=hours, min_magnitude=min_magnitude, limit=limit)
    return [EarthquakeData.model_validate(row) for row in rows]


@router.post("/earthquakes/refresh", response_model=list[EarthquakeData])
async def refresh_earthquakes(db: Session = Depends(get_db)) -> list[EarthquakeData]:
    """Force an immediate pull from the live AFAD feed. Fails loudly (502) instead
    of falling back to any made-up data if AFAD is unreachable."""
    try:
        earthquakes = await fetch_recent_earthquakes(min_magnitude=0.0)
    except AfadClientError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    upsert_earthquakes(db, earthquakes)
    return earthquakes


@router.get("/routes")
def get_routes() -> list[dict]:
    return [
        {
            "id": route.id,
            "origin_city": route.origin_city,
            "origin_lat": route.origin_lat,
            "origin_lon": route.origin_lon,
            "destination_city": route.destination_city,
        }
        for route in ROUTES
    ]


@router.get("/fares/{route_id}/{transport_type}", response_model=list[FareData])
def get_fares(
    route_id: str,
    transport_type: str,
    db: Session = Depends(get_db),
) -> list[FareData]:
    """Latest real scraped fares for a route/transport_type. Returns an empty
    list if nothing fresh enough is available — never a made-up price."""
    if route_id not in ROUTES_BY_ID:
        raise HTTPException(status_code=404, detail=f"Unknown route: {route_id}")
    if transport_type not in TRANSPORT_TYPES:
        raise HTTPException(status_code=404, detail=f"Unknown transport type: {transport_type}")

    settings = get_settings()
    rows = get_latest_fares(db, route_id, transport_type, settings.fare_freshness_hours)
    return [FareData.model_validate(row) for row in rows]


@router.get("/routes/{route_id}/discount", response_model=DiscountInfo)
def get_route_discount(route_id: str, db: Session = Depends(get_db)) -> DiscountInfo:
    return _discount_for_route(db, route_id)


@router.get("/fares/{route_id}/{transport_type}/discounted", response_model=list[DiscountedFare])
def get_discounted_fares(
    route_id: str,
    transport_type: str,
    db: Session = Depends(get_db),
) -> list[DiscountedFare]:
    """Real scraped fares for a route, with the ML-derived humanitarian discount
    applied on top. discount_percent is 0 when the route isn't currently
    eligible — the underlying price is always the real scraped one."""
    if transport_type not in TRANSPORT_TYPES:
        raise HTTPException(status_code=404, detail=f"Unknown transport type: {transport_type}")

    discount = _discount_for_route(db, route_id)
    settings = get_settings()
    rows = get_latest_fares(db, route_id, transport_type, settings.fare_freshness_hours)

    return [
        DiscountedFare(
            **FareData.model_validate(row).model_dump(),
            discount_percent=discount.discount_percent,
            discounted_price=round(row.price * (1 - discount.discount_percent / 100), 2),
        )
        for row in rows
    ]


def _read_json_report(path: Path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


@router.get("/model/info")
def get_model_info() -> dict:
    """Model card for the urgency model: offline training metrics (which only
    show how well it imitates its rule) and, if it has been run, the external
    validation against real USGS earthquake intensity and impact data."""
    return {
        "training": _read_json_report(METRICS_PATH),
        "external_validation": _read_json_report(VALIDATION_PATH),
        "how_to_regenerate": {
            "training": "python -m app.ml.train_urgency_model",
            "external_validation": "python -m app.ml.validate_urgency_model",
        },
    }


@router.get("/discount/explain/{route_id}")
def explain_route_discount(route_id: str, db: Session = Depends(get_db)) -> dict:
    discount = _discount_for_route(db, route_id)
    if not discount.eligible or discount.triggering_earthquake is None:
        return {"eligible": False, "reason": discount.reason, "feature_contributions": {}}

    route = _get_route_or_404(route_id)
    now = dt.datetime.now(TURKEY_TZ).replace(tzinfo=None)
    features = build_features(
        magnitude=discount.triggering_earthquake.magnitude,
        depth_km=discount.triggering_earthquake.depth_km,
        epicenter_lat=discount.triggering_earthquake.latitude,
        epicenter_lon=discount.triggering_earthquake.longitude,
        city_lat=route.origin_lat,
        city_lon=route.origin_lon,
        occurred_at=discount.triggering_earthquake.occurred_at,
        now=now,
    )
    return {
        "eligible": True,
        "reason": discount.reason,
        "urgency_score": discount.urgency_score,
        "discount_percent": discount.discount_percent,
        "feature_contributions": explain_urgency_score(features),
    }


@router.post("/debug/mock-earthquake", response_model=EarthquakeData)
def create_mock_earthquake(
    body: MockEarthquakeRequest, db: Session = Depends(get_db)
) -> EarthquakeData:
    """Injects a clearly-flagged (is_test=True) demo earthquake at a route's
    origin city, so the discount pipeline can be exercised live without
    waiting for a real earthquake. Never mixed with real AFAD data — always
    tagged is_test and shown as such by the UI."""
    route = _get_route_or_404(body.route_id)
    mock_earthquake = EarthquakeData(
        event_id=f"test-{uuid.uuid4().hex[:8]}",
        location=f"[TEST] {route.origin_city}",
        province=route.origin_city,
        district=None,
        latitude=route.origin_lat,
        longitude=route.origin_lon,
        depth_km=10.0,
        magnitude=body.magnitude,
        magnitude_type="Test",
        occurred_at=dt.datetime.now(TURKEY_TZ).replace(tzinfo=None),
        is_test=True,
    )
    upsert_earthquakes(db, [mock_earthquake])
    return mock_earthquake


@router.delete("/debug/mock-earthquakes")
def clear_mock_earthquakes(db: Session = Depends(get_db)) -> dict:
    deleted = delete_test_earthquakes(db)
    return {"deleted": deleted}
