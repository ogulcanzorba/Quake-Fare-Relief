import datetime as dt

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.ingestion.obilet_scraper import ProviderFare
from app.models import FareSnapshot
from app.repository import get_latest_fares, insert_fare_snapshot


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    try:
        yield session
    finally:
        session.close()


def test_get_latest_fares_returns_most_recent_batch_sorted_by_price(db_session):
    fares = [
        ProviderFare(provider="A", price=500.0, currency="TRY", trip_count=2),
        ProviderFare(provider="B", price=300.0, currency="TRY", trip_count=1),
    ]
    insert_fare_snapshot(db_session, "test-route", "bus", fares)

    result = get_latest_fares(db_session, "test-route", "bus", max_age_hours=24)

    assert [row.provider for row in result] == ["B", "A"]


def test_get_latest_fares_returns_empty_when_no_data_exists(db_session):
    assert get_latest_fares(db_session, "unknown-route", "bus", max_age_hours=24) == []


def test_get_latest_fares_returns_empty_when_only_stale_data_exists(db_session):
    fares = [ProviderFare(provider="A", price=500.0, currency="TRY", trip_count=2)]
    insert_fare_snapshot(db_session, "test-route", "bus", fares)

    row = db_session.query(FareSnapshot).one()
    row.scraped_at = dt.datetime.now() - dt.timedelta(hours=100)
    db_session.commit()

    assert get_latest_fares(db_session, "test-route", "bus", max_age_hours=3) == []


def test_get_latest_fares_ignores_other_routes_and_transport_types(db_session):
    insert_fare_snapshot(
        db_session, "route-a", "bus", [ProviderFare(provider="A", price=1.0, currency="TRY", trip_count=1)]
    )
    insert_fare_snapshot(
        db_session, "route-a", "flight", [ProviderFare(provider="X", price=2.0, currency="TRY", trip_count=1)]
    )
    insert_fare_snapshot(
        db_session, "route-b", "bus", [ProviderFare(provider="Y", price=3.0, currency="TRY", trip_count=1)]
    )

    result = get_latest_fares(db_session, "route-a", "bus", max_age_hours=24)

    assert [row.provider for row in result] == ["A"]
