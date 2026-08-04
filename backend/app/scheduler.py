import datetime as dt
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.config import get_settings
from app.db import SessionLocal
from app.ingestion.afad_client import AfadClientError, fetch_recent_earthquakes
from app.ingestion.obilet_scraper import ObiletScraperError, fetch_route_fares
from app.repository import insert_fare_snapshot, upsert_earthquakes
from app.routes_config import ROUTES, TRANSPORT_TYPES

logger = logging.getLogger(__name__)


async def refresh_earthquakes() -> None:
    # Ingest every magnitude so nothing is lost to storage; callers of
    # GET /earthquakes apply their own min_magnitude filter at read time.
    try:
        earthquakes = await fetch_recent_earthquakes(min_magnitude=0.0)
    except AfadClientError:
        logger.exception("AFAD verisi yenilenemedi, bir sonraki zamanlanmış denemede tekrar denenecek")
        return

    db = SessionLocal()
    try:
        inserted = upsert_earthquakes(db, earthquakes)
        logger.info("AFAD yenilendi: %d kayıt işlendi, %d yeni", len(earthquakes), inserted)
    finally:
        db.close()


async def refresh_fares() -> None:
    """Scrape real, current fares for every configured route/transport_type.
    A failure on one route/transport_type is logged and skipped — it never
    causes another route's real data to be replaced with anything fabricated."""
    db = SessionLocal()
    try:
        for route in ROUTES:
            for transport_type in TRANSPORT_TYPES:
                try:
                    fares = await fetch_route_fares(
                        route.origin_slug, route.destination_slug, transport_type
                    )
                except ObiletScraperError:
                    logger.exception(
                        "Fiyat scrape edilemedi, bu rota/tür atlanıyor: %s/%s",
                        route.id,
                        transport_type,
                    )
                    continue
                insert_fare_snapshot(db, route.id, transport_type, fares)
                logger.info(
                    "Fiyat yenilendi: %s/%s -> %d sağlayıcı", route.id, transport_type, len(fares)
                )
    finally:
        db.close()


def build_scheduler() -> AsyncIOScheduler:
    settings = get_settings()
    scheduler = AsyncIOScheduler(timezone="Europe/Istanbul")
    scheduler.add_job(
        refresh_earthquakes,
        trigger="interval",
        minutes=settings.afad_refresh_interval_minutes,
        id="refresh_earthquakes",
    )
    scheduler.add_job(
        refresh_fares,
        trigger="interval",
        minutes=settings.fare_refresh_interval_minutes,
        id="refresh_fares",
        next_run_time=dt.datetime.now(),
    )
    return scheduler
