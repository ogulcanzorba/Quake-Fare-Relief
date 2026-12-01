import datetime as dt

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routes import router
from app.db import Base, get_db
from app.ingestion.afad_client import TURKEY_TZ
from app.ingestion.obilet_scraper import ProviderFare
from app.repository import insert_fare_snapshot, upsert_earthquakes
from app.schemas import EarthquakeData

MALATYA_QUAKE_ORIGIN = {"latitude": 38.3552, "longitude": 38.3095}


def _now() -> dt.datetime:
    return dt.datetime.now(TURKEY_TZ).replace(tzinfo=None)


def _quake(**overrides) -> EarthquakeData:
    defaults = dict(
        event_id="1",
        location="Test",
        province="Malatya",
        district="Merkez",
        depth_km=8.0,
        magnitude=6.0,
        magnitude_type="ML",
        occurred_at=_now() - dt.timedelta(hours=1),
        **MALATYA_QUAKE_ORIGIN,
    )
    defaults.update(overrides)
    return EarthquakeData(**defaults)


@pytest.fixture
def client():
    """A FastAPI app with only our router mounted (no lifespan, no scheduler,
    no network) against an isolated in-memory DB — keeps these tests fast and
    hermetic while still exercising real HTTP request/response handling."""
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)

    app = FastAPI()
    app.include_router(router)

    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    yield TestClient(app), session_factory


def test_routes_endpoint_lists_configured_routes(client):
    test_client, _ = client
    response = test_client.get("/routes")

    assert response.status_code == 200
    assert "malatya-istanbul" in {route["id"] for route in response.json()}


def test_model_info_serves_the_model_card(client):
    test_client, _ = client
    response = test_client.get("/model/info")

    assert response.status_code == 200
    body = response.json()
    assert body["training"]["model"] == "RandomForestRegressor"
    assert "r2" in body["training"]["test_metrics"]
    assert "rule_fidelity" in body["training"]


def test_discount_endpoint_unknown_route_returns_404(client):
    test_client, _ = client
    assert test_client.get("/routes/unknown-route/discount").status_code == 404


def test_discount_endpoint_not_eligible_without_earthquakes(client):
    test_client, _ = client
    response = test_client.get("/routes/malatya-istanbul/discount")

    assert response.status_code == 200
    body = response.json()
    assert body["eligible"] is False
    assert body["discount_percent"] == 0.0
    assert body["triggering_earthquake"] is None


def test_discounted_fares_leave_price_unchanged_when_not_eligible(client):
    test_client, session_factory = client
    db = session_factory()
    insert_fare_snapshot(
        db, "malatya-istanbul", "bus", [ProviderFare(provider="Test Co", price=1000.0, currency="TRY", trip_count=5)]
    )
    db.close()

    response = test_client.get("/fares/malatya-istanbul/bus/discounted")

    assert response.status_code == 200
    [fare] = response.json()
    assert fare["discount_percent"] == 0.0
    assert fare["discounted_price"] == 1000.0


def test_discounted_fares_apply_discount_when_eligible(client):
    test_client, session_factory = client
    db = session_factory()
    insert_fare_snapshot(
        db, "malatya-istanbul", "bus", [ProviderFare(provider="Test Co", price=1000.0, currency="TRY", trip_count=5)]
    )
    upsert_earthquakes(db, [_quake()])
    db.close()

    response = test_client.get("/fares/malatya-istanbul/bus/discounted")

    assert response.status_code == 200
    [fare] = response.json()
    assert fare["discount_percent"] > 0
    assert fare["discounted_price"] < 1000.0
    assert fare["price"] == 1000.0  # real scraped price is preserved alongside the discount


def test_discount_explain_returns_no_contributions_when_not_eligible(client):
    test_client, _ = client
    response = test_client.get("/discount/explain/malatya-istanbul")

    assert response.status_code == 200
    body = response.json()
    assert body["eligible"] is False
    assert body["feature_contributions"] == {}


def test_discount_explain_returns_feature_contributions_when_eligible(client):
    test_client, session_factory = client
    db = session_factory()
    upsert_earthquakes(db, [_quake()])
    db.close()

    response = test_client.get("/discount/explain/malatya-istanbul")

    assert response.status_code == 200
    body = response.json()
    assert body["eligible"] is True
    assert set(body["feature_contributions"].keys()) == {
        "magnitude",
        "depth_km",
        "distance_km",
        "recency_hours",
    }


def test_mock_earthquake_is_flagged_and_makes_route_eligible(client):
    test_client, _ = client

    create_response = test_client.post(
        "/debug/mock-earthquake", json={"route_id": "malatya-istanbul", "magnitude": 6.5}
    )
    assert create_response.status_code == 200
    created = create_response.json()
    assert created["is_test"] is True
    assert created["province"] == "Malatya"

    discount_response = test_client.get("/routes/malatya-istanbul/discount")
    discount = discount_response.json()
    assert discount["eligible"] is True
    assert discount["triggering_earthquake"]["is_test"] is True


def test_mock_earthquake_unknown_route_returns_404(client):
    test_client, _ = client
    response = test_client.post(
        "/debug/mock-earthquake", json={"route_id": "unknown-route", "magnitude": 6.0}
    )
    assert response.status_code == 404


def test_clear_mock_earthquakes_removes_only_test_rows(client):
    test_client, session_factory = client
    db = session_factory()
    upsert_earthquakes(db, [_quake(event_id="real-1")])  # real, is_test defaults to False
    db.close()

    test_client.post("/debug/mock-earthquake", json={"route_id": "malatya-istanbul", "magnitude": 6.5})

    delete_response = test_client.delete("/debug/mock-earthquakes")
    assert delete_response.status_code == 200
    assert delete_response.json()["deleted"] == 1

    earthquakes = test_client.get("/earthquakes?min_magnitude=0&hours=999").json()
    assert len(earthquakes) == 1
    assert earthquakes[0]["event_id"] == "real-1"
    assert earthquakes[0]["is_test"] is False
