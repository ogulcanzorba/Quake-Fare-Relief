import json
import logging
import re
from dataclasses import dataclass

import httpx

logger = logging.getLogger(__name__)

BASE_URL = "https://www.obilet.com/en"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120 Safari/537.36 quake-fare-relief-portfolio-project/1.0"
)
TRANSPORT_SEGMENTS = {"bus": "bus-ticket", "flight": "flight-ticket"}


class ObiletScraperError(Exception):
    """Raised whenever a real fare can't be scraped from obilet.com — a changed
    page structure, a network failure, a route with no data, etc. Callers must
    treat this as "no data for this route", never substitute a made-up price."""


@dataclass(frozen=True)
class ProviderFare:
    provider: str
    price: float
    currency: str
    trip_count: int


def _extract_page_model(html: str) -> dict:
    """obilet.com embeds its page state as `ob = { ..., page: {<json>}, ... }` in
    an inline <script>. The outer `ob` object is a JS literal (unquoted keys,
    single-quoted strings) so it can't be json.loads'd directly, but the `page`
    value is itself a well-formed JSON blob — so we locate and balance-scan just
    that substring."""
    match = re.search(r"ob\s*=\s*\{", html)
    if match is None:
        raise ObiletScraperError("Sayfada beklenen 'ob' veri bloğu bulunamadı")

    page_key_idx = html.find("page:", match.end() - 1)
    if page_key_idx == -1:
        raise ObiletScraperError("Sayfada beklenen 'page' anahtarı bulunamadı")

    brace_start = html.find("{", page_key_idx)
    if brace_start == -1:
        raise ObiletScraperError("'page' değerinin başlangıcı bulunamadı")

    depth = 0
    in_string = False
    escaped = False
    end = None
    for i in range(brace_start, len(html)):
        char = html[i]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        else:
            if char == '"':
                in_string = True
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
    if end is None:
        raise ObiletScraperError("'page' veri bloğunun sonu bulunamadı (dengesiz süslü parantez)")

    try:
        return json.loads(html[brace_start:end])
    except json.JSONDecodeError as exc:
        raise ObiletScraperError(f"'page' veri bloğu geçerli JSON değil: {exc}") from exc


def _parse_page_html(html: str) -> list[ProviderFare]:
    model = _extract_page_model(html).get("model", {})
    rows = (model.get("bottomTable") or {}).get("data") or []
    if not rows:
        raise ObiletScraperError("obilet.com bu rota için fiyat verisi döndürmedi")

    fares: list[ProviderFare] = []
    for row in rows:
        try:
            fares.append(
                ProviderFare(
                    provider=row["Name"],
                    price=float(row["Price"]),
                    currency=row["Currency"],
                    trip_count=int(row.get("Count") or 0),
                )
            )
        except (KeyError, TypeError, ValueError) as exc:
            logger.warning("obilet.com fiyat satırı ayrıştırılamadı, atlanıyor: %s (%s)", row, exc)

    if not fares:
        raise ObiletScraperError("obilet.com satırları ayrıştırılamadı, kullanılabilir fiyat yok")

    return fares


def build_http_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=20.0, headers={"User-Agent": USER_AGENT}, follow_redirects=True
    )


async def fetch_route_fares(
    origin_slug: str,
    destination_slug: str,
    transport_type: str,
    client: httpx.AsyncClient | None = None,
) -> list[ProviderFare]:
    """Scrape real, live per-provider starting fares for a route from obilet.com.

    The `ob = {... page: {...}}` data block is server-rendered, so a plain HTTP
    GET is enough — no headless browser needed. transport_type must be "bus" or
    "flight". Raises ObiletScraperError on any failure — callers must not
    fabricate a price when this fails."""
    segment = TRANSPORT_SEGMENTS.get(transport_type)
    if segment is None:
        raise ValueError(f"Beklenmeyen transport_type: {transport_type!r}")

    url = f"{BASE_URL}/{segment}/{origin_slug}-{destination_slug}"

    owns_client = client is None
    client = client or build_http_client()
    try:
        try:
            response = await client.get(url)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise ObiletScraperError(f"obilet.com sayfası yüklenemedi ({url}): {exc}") from exc
    finally:
        if owns_client:
            await client.aclose()

    return _parse_page_html(response.text)
