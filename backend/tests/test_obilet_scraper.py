from pathlib import Path

import pytest

from app.ingestion.obilet_scraper import ObiletScraperError, ProviderFare, _parse_page_html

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
