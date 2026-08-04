import datetime as dt

from sqlalchemy import Boolean, DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Earthquake(Base):
    """A single AFAD-reported earthquake event. Primary key is AFAD's own eventID,
    so re-ingesting the same event is a natural upsert rather than a duplicate.

    `is_test` marks rows injected via the /debug/mock-earthquake endpoint for
    demoing the discount pipeline without waiting for a real earthquake. Real
    AFAD ingestion always writes is_test=False; the two are never conflated in
    the UI, which badges test rows explicitly."""

    __tablename__ = "earthquakes"

    event_id: Mapped[str] = mapped_column(String, primary_key=True)
    location: Mapped[str] = mapped_column(String)
    province: Mapped[str] = mapped_column(String, index=True)
    district: Mapped[str | None] = mapped_column(String, nullable=True)
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    depth_km: Mapped[float] = mapped_column(Float)
    magnitude: Mapped[float] = mapped_column(Float, index=True)
    magnitude_type: Mapped[str] = mapped_column(String)
    occurred_at: Mapped[dt.datetime] = mapped_column(DateTime, index=True)
    fetched_at: Mapped[dt.datetime] = mapped_column(
        DateTime, default=lambda: dt.datetime.now(dt.timezone.utc)
    )
    is_test: Mapped[bool] = mapped_column(Boolean, default=False, index=True)


class FareSnapshot(Base):
    """One real, scraped provider fare for a route at a point in time. Rows are
    append-only (never overwritten), so scrape history is preserved; readers
    pick the latest batch per route/transport_type via `scraped_at`."""

    __tablename__ = "fare_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    route_id: Mapped[str] = mapped_column(String, index=True)
    transport_type: Mapped[str] = mapped_column(String, index=True)
    provider: Mapped[str] = mapped_column(String)
    price: Mapped[float] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String)
    trip_count: Mapped[int] = mapped_column(Integer)
    scraped_at: Mapped[dt.datetime] = mapped_column(DateTime, index=True)
