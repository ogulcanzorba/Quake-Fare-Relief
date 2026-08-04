from dataclasses import dataclass


@dataclass(frozen=True)
class Route:
    id: str
    origin_city: str
    """Must match AFAD's `province` field exactly, since this is how the
    discount engine decides a route's origin was hit by a recent earthquake."""
    origin_slug: str
    """obilet.com URL slug for the origin city."""
    origin_lat: float
    origin_lon: float
    """Approximate origin city-center coordinates, used to compute the
    epicenter-to-city distance feature for the urgency model."""
    destination_city: str
    destination_slug: str


TRANSPORT_TYPES: tuple[str, ...] = ("bus", "flight")

# Fixed set of routes departing from cities in/near Turkey's most earthquake-prone
# zone (the 2023 Kahramanmaraş-centered fault rupture) toward the main hub,
# Istanbul. Slugs verified live against obilet.com.
ROUTES: list[Route] = [
    Route(
        id="malatya-istanbul",
        origin_city="Malatya",
        origin_slug="malatya",
        origin_lat=38.3552,
        origin_lon=38.3095,
        destination_city="İstanbul",
        destination_slug="istanbul",
    ),
    Route(
        id="kahramanmaras-istanbul",
        origin_city="Kahramanmaraş",
        origin_slug="kahramanmaras",
        origin_lat=37.5753,
        origin_lon=36.9228,
        destination_city="İstanbul",
        destination_slug="istanbul",
    ),
    Route(
        id="hatay-istanbul",
        origin_city="Hatay",
        origin_slug="antakya_hatay",
        origin_lat=36.2025,
        origin_lon=36.1573,
        destination_city="İstanbul",
        destination_slug="istanbul",
    ),
    Route(
        id="adiyaman-istanbul",
        origin_city="Adıyaman",
        origin_slug="adiyaman",
        origin_lat=37.7648,
        origin_lon=38.2786,
        destination_city="İstanbul",
        destination_slug="istanbul",
    ),
    Route(
        id="gaziantep-istanbul",
        origin_city="Gaziantep",
        origin_slug="gaziantep",
        origin_lat=37.0662,
        origin_lon=37.3833,
        destination_city="İstanbul",
        destination_slug="istanbul",
    ),
]

ROUTES_BY_ID: dict[str, Route] = {route.id: route for route in ROUTES}
