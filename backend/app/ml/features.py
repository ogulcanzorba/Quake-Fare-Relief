import datetime as dt
import math
from dataclasses import dataclass

FEATURE_NAMES = ["magnitude", "depth_km", "distance_km", "recency_hours"]


@dataclass(frozen=True)
class UrgencyFeatures:
    magnitude: float
    depth_km: float
    distance_km: float
    recency_hours: float

    def as_vector(self) -> list[float]:
        return [self.magnitude, self.depth_km, self.distance_km, self.recency_hours]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance between two lat/lon points, in kilometers."""
    earth_radius_km = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * earth_radius_km * math.asin(math.sqrt(a))


def build_features(
    magnitude: float,
    depth_km: float,
    epicenter_lat: float,
    epicenter_lon: float,
    city_lat: float,
    city_lon: float,
    occurred_at: dt.datetime,
    now: dt.datetime,
) -> UrgencyFeatures:
    distance_km = haversine_km(epicenter_lat, epicenter_lon, city_lat, city_lon)
    recency_hours = max((now - occurred_at).total_seconds() / 3600.0, 0.0)
    return UrgencyFeatures(
        magnitude=magnitude,
        depth_km=depth_km,
        distance_km=distance_km,
        recency_hours=recency_hours,
    )
