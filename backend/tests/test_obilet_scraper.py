from pathlib import Path

import httpx
import pytest

from app.ingestion.obilet_scraper import (
    ObiletScraperError,
    ProviderFare,
    _parse_page_html,
    fetch_route_fares,
)

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_parse_page_html_extracts_real_provider_fares():
    fares = _parse_page_html(_load("obilet_bus_page.html"))

    assert fares == [
        ProviderFare(provider="Kamil Koç", price=999.0, currency="TRY", trip_count=53),
        ProviderFare(provider="Pamukkale Turizm", price=1000.0, currency="TRY", trip_count=38),
        ProviderFare(provider="Vip Kahramanmaraş Turizm", price=600.0, currency="TRY", trip_count=3),
    ]


def test_parse_page_html_raises_when_no_fare_rows():
    with pytest.raises(ObiletScraperError):
        _parse_page_html(_load("obilet_no_data_page.html"))


def test_parse_page_html_raises_when_ob_block_missing():
    with pytest.raises(ObiletScraperError):
        _parse_page_html("<html><body>completely unrelated page</body></html>")


def _client_returning(text: str, status_code: int = 200, seen_urls: list | None = None):
    def handler(request: httpx.Request) -> httpx.Response:
        if seen_urls is not None:
            seen_urls.append(str(request.url))
        return httpx.Response(status_code, text=text)

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


@pytest.mark.asyncio
async def test_fetch_route_fares_requests_route_page_and_parses_it():
    seen_urls: list[str] = []
    client = _client_returning(_load("obilet_bus_page.html"), seen_urls=seen_urls)

    fares = await fetch_route_fares("malatya", "istanbul", "bus", client=client)

    assert seen_urls == ["https://www.obilet.com/en/bus-ticket/malatya-istanbul"]
    assert [fare.provider for fare in fares] == ["Kamil Koç", "Pamukkale Turizm", "Vip Kahramanmaraş Turizm"]


@pytest.mark.asyncio
async def test_fetch_route_fares_raises_when_blocked():
    client = _client_returning("Access denied", status_code=403)
    with pytest.raises(ObiletScraperError):
        await fetch_route_fares("malatya", "istanbul", "bus", client=client)
