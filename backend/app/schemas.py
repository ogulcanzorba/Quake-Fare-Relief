import datetime as dt

from pydantic import BaseModel, ConfigDict, Field


class EarthquakeData(BaseModel):
    """Parsed representation of a single AFAD earthquake event, shared by the
    ingestion client, the DB layer and the API response."""

    model_config = ConfigDict(from_attributes=True)

    event_id: str
    location: str
    province: str
    district: str | None
    latitude: float
    longitude: float
    depth_km: float
    magnitude: float
    magnitude_type: str
    occurred_at: dt.datetime
    is_test: bool = False


class MockEarthquakeRequest(BaseModel):
    route_id: str
    magnitude: float = Field(ge=1.0, le=9.0)


class FareData(BaseModel):
    """A single real, scraped provider fare for a route, as read back from the DB."""

    model_config = ConfigDict(from_attributes=True)

    route_id: str
    transport_type: str
    provider: str
    price: float
    currency: str
    trip_count: int
    scraped_at: dt.datetime


class DiscountInfo(BaseModel):
    route_id: str
    eligible: bool
    reason: str
    urgency_score: float
    discount_percent: float
    triggering_earthquake: EarthquakeData | None = None


class DiscountedFare(FareData):
    discount_percent: float
    discounted_price: float
