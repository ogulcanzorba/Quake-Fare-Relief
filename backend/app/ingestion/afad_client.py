import datetime as dt
import logging
from zoneinfo import ZoneInfo

import httpx

from app.config import get_settings
from app.schemas import EarthquakeData

logger = logging.getLogger(__name__)

TURKEY_TZ = ZoneInfo("Europe/Istanbul")
USER_AGENT = "quake-fare-relief-portfolio-project/1.0"


class AfadClientError(Exception):
    """Raised when the AFAD live feed cannot be reached or returns unusable data.
    Callers must surface this as a failure, never paper over it with made-up data."""


def _format(moment: dt.datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%S")


# AFAD's API speaks UTC: both the start/end query window and each event's `date`
# are naive UTC (verified against live data). The rest of the app stores naive
# Turkey local time, so convert at this boundary and nowhere else.
def _utc_to_turkey_naive(value: str) -> dt.datetime:
    moment = dt.datetime.fromisoformat(value)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=dt.timezone.utc)
    return moment.astimezone(TURKEY_TZ).replace(tzinfo=None)


def _parse_event(raw: dict) -> EarthquakeData | None:
    try:
        return EarthquakeData(
            event_id=str(raw["eventID"]),
            location=raw["location"],
            province=raw.get("province") or raw["location"],
            district=raw.get("district") or None,
            latitude=float(raw["latitude"]),
            longitude=float(raw["longitude"]),
            depth_km=float(raw["depth"]),
            magnitude=float(raw["magnitude"]),
            magnitude_type=raw.get("type", ""),
            occurred_at=_utc_to_turkey_naive(raw["date"]),
        )
    except (KeyError, TypeError, ValueError) as exc:
        logger.warning("AFAD kaydı ayrıştırılamadı, atlanıyor: %s (%s)", raw.get("eventID"), exc)
        return None


async def fetch_recent_earthquakes(
    hours: int | None = None,
    min_magnitude: float | None = None,
    limit: int = 500,
    client: httpx.AsyncClient | None = None,
) -> list[EarthquakeData]:
    """Fetch real, live earthquake events from AFAD. Raises AfadClientError on any
    network/parsing failure at the request level — no synthetic data is ever returned.

    `client` can be injected (e.g. an httpx.AsyncClient backed by a MockTransport)
    so tests can exercise this without hitting the real AFAD endpoint."""
    settings = get_settings()
    hours = settings.afad_lookback_hours if hours is None else hours
    min_magnitude = settings.afad_min_magnitude if min_magnitude is None else min_magnitude

    now = dt.datetime.now(dt.timezone.utc)  # AFAD's query window is UTC
    start = now - dt.timedelta(hours=hours)
    params = {
        "start": _format(start),
        "end": _format(now),
        "orderby": "timedesc",
        "limit": limit,
    }

    owns_client = client is None
    client = client or httpx.AsyncClient(timeout=15.0, headers={"User-Agent": USER_AGENT})
    try:
        try:
            response = await client.get(settings.afad_api_base_url, params=params)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise AfadClientError(f"AFAD API isteği başarısız oldu: {exc}") from exc
        try:
            payload = response.json()
        except ValueError as exc:
            raise AfadClientError("AFAD API geçerli bir JSON gövdesi döndürmedi") from exc
    finally:
        if owns_client:
            await client.aclose()

    if not isinstance(payload, list):
        raise AfadClientError(f"AFAD API beklenmeyen bir gövde döndürdü: {type(payload).__name__}")

    parsed = [_parse_event(raw) for raw in payload]
    earthquakes = [eq for eq in parsed if eq is not None]
    return [eq for eq in earthquakes if eq.magnitude >= min_magnitude]
