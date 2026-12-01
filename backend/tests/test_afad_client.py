import datetime as dt

import httpx
import pytest

from app.ingestion.afad_client import AfadClientError, fetch_recent_earthquakes

SAMPLE_PAYLOAD = [
    {
        "rms": "0.38",
        "eventID": "724117",
        "location": "Bergama (İzmir)",
        "latitude": "39.05233",
        "longitude": "27.0895",
        "depth": "7.64",
        "type": "ML",
        "magnitude": "4.8",
        "country": "Türkiye",
        "province": "İzmir",
        "district": "Bergama",
        "neighborhood": "Bozköy",
        "date": "2026-07-28T00:12:35",
        "isEventUpdate": False,
        "lastUpdateDate": None,
    },
    {
        "rms": "0.1",
        "eventID": "724114",
        "location": "Tuz Gölü (Ankara)",
        "latitude": "39.113",
        "longitude": "33.30667",
        "depth": "7.04",
        "type": "ML",
        "magnitude": "0.9",
        "country": "Türkiye",
        "province": "Ankara",
        "district": "Şereflikoçhisar",
        "neighborhood": "Akın",
        "date": "2026-07-28T00:07:01",
        "isEventUpdate": False,
        "lastUpdateDate": None,
    },
]


def _client_returning(json_body, status_code: int = 200) -> httpx.AsyncClient:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json=json_body)

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


@pytest.mark.asyncio
async def test_fetch_recent_earthquakes_parses_and_filters_by_magnitude():
    client = _client_returning(SAMPLE_PAYLOAD)
    earthquakes = await fetch_recent_earthquakes(hours=24, min_magnitude=4.0, client=client)

    assert len(earthquakes) == 1
    assert earthquakes[0].event_id == "724117"
    assert earthquakes[0].province == "İzmir"
    assert earthquakes[0].magnitude == 4.8
    # AFAD's `date` is UTC; we store naive Turkey local time (UTC+3).
    assert earthquakes[0].occurred_at == dt.datetime(2026, 7, 28, 3, 12, 35)


@pytest.mark.asyncio
async def test_fetch_recent_earthquakes_skips_unparseable_records():
    payload = [*SAMPLE_PAYLOAD, {"eventID": "broken", "location": "???"}]
    client = _client_returning(payload)

    earthquakes = await fetch_recent_earthquakes(hours=24, min_magnitude=0.0, client=client)

    assert {eq.event_id for eq in earthquakes} == {"724117", "724114"}


@pytest.mark.asyncio
async def test_fetch_recent_earthquakes_raises_on_http_error():
    client = _client_returning({"error": "unavailable"}, status_code=503)

    with pytest.raises(AfadClientError):
        await fetch_recent_earthquakes(hours=24, min_magnitude=0.0, client=client)


@pytest.mark.asyncio
async def test_fetch_recent_earthquakes_raises_on_non_list_body():
    client = _client_returning({"not": "a list"})

    with pytest.raises(AfadClientError):
        await fetch_recent_earthquakes(hours=24, min_magnitude=0.0, client=client)
