from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    database_url: str = "sqlite:///./quake_fare_relief.db"

    afad_api_base_url: str = "https://servisnet.afad.gov.tr/apigateway/deprem/apiv2/event/filter"
    afad_lookback_hours: int = 24
    afad_min_magnitude: float = 4.0
    afad_refresh_interval_minutes: int = 10

    fare_refresh_interval_minutes: int = 60
    fare_freshness_hours: float = 3.0
    # Pause between consecutive obilet.com requests in one refresh run, so the
    # 10 page fetches are spread out instead of hitting the site in a burst.
    fare_request_delay_seconds: float = 2.0

    frontend_origin: str = "http://localhost:5173"

    amadeus_client_id: str | None = None
    amadeus_client_secret: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
