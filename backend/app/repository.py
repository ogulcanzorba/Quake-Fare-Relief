import datetime as dt

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.ingestion.afad_client import TURKEY_TZ
from app.ingestion.obilet_scraper import ProviderFare
from app.models import Earthquake, FareSnapshot
from app.schemas import EarthquakeData


def upsert_earthquakes(db: Session, earthquakes: list[EarthquakeData]) -> int:
    """Insert new earthquakes / update existing ones (keyed by AFAD's eventID).
    Returns the number of newly inserted rows."""
    inserted = 0
    for eq in earthquakes:
        existing = db.get(Earthquake, eq.event_id)
        if existing is None:
            db.add(Earthquake(**eq.model_dump()))
            inserted += 1
        else:
            for field, value in eq.model_dump().items():
                setattr(existing, field, value)
    db.commit()
    return inserted


def delete_test_earthquakes(db: Session) -> int:
    """Removes every mock/demo earthquake (is_test=True). Never touches real
    AFAD-sourced rows."""
    result = db.execute(delete(Earthquake).where(Earthquake.is_test.is_(True)))
    db.commit()
    return result.rowcount


def list_recent_earthquakes(
    db: Session, hours: int, min_magnitude: float, limit: int
) -> list[Earthquake]:
    cutoff = dt.datetime.now(TURKEY_TZ).replace(tzinfo=None) - dt.timedelta(hours=hours)
    stmt = (
        select(Earthquake)
        .where(Earthquake.occurred_at >= cutoff, Earthquake.magnitude >= min_magnitude)
        .order_by(Earthquake.occurred_at.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt))


def insert_fare_snapshot(
    db: Session, route_id: str, transport_type: str, fares: list[ProviderFare]
) -> None:
    scraped_at = dt.datetime.now(TURKEY_TZ).replace(tzinfo=None)
    for fare in fares:
        db.add(
            FareSnapshot(
                route_id=route_id,
                transport_type=transport_type,
                provider=fare.provider,
                price=fare.price,
                currency=fare.currency,
                trip_count=fare.trip_count,
                scraped_at=scraped_at,
            )
        )
    db.commit()


def get_latest_fares(
    db: Session, route_id: str, transport_type: str, max_age_hours: float
) -> list[FareSnapshot]:
    """Returns the most recent scraped batch for this route/transport_type, but
    only if it's fresh enough — otherwise returns []. We never serve arbitrarily
    stale scraped data as if it were current."""
    latest_scraped_at = db.scalar(
        select(func.max(FareSnapshot.scraped_at)).where(
            FareSnapshot.route_id == route_id,
            FareSnapshot.transport_type == transport_type,
        )
    )
    if latest_scraped_at is None:
        return []

    cutoff = dt.datetime.now(TURKEY_TZ).replace(tzinfo=None) - dt.timedelta(hours=max_age_hours)
    if latest_scraped_at < cutoff:
        return []

    stmt = (
        select(FareSnapshot)
        .where(
            FareSnapshot.route_id == route_id,
            FareSnapshot.transport_type == transport_type,
            FareSnapshot.scraped_at == latest_scraped_at,
        )
        .order_by(FareSnapshot.price.asc())
    )
    return list(db.scalars(stmt))
