"""Real, live competitor counts from OpenStreetMap via the free Overpass API.

No API key required. https://overpass-api.de/api/interpreter

This is the "Google Maps business listings" data source called for in the
product spec, swapped for OSM because it's free and needs no API key —
the query shape (tag + radius search around a point) is the same idea
Google Places' nearbySearch uses.
"""
from __future__ import annotations

import httpx

# Primary + fallback mirror. The public overpass-api.de instance has been
# intermittently rejecting requests with 406 Not Acceptable since ~April 2026
# for clients that don't send a descriptive User-Agent / Accept header (it's
# filtering out generic/bot-like traffic). If the primary still fails, we
# retry against the kumi.systems mirror, which enforces this less strictly.
OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

# A descriptive User-Agent (with contact info) plus explicit Accept headers
# is what these public Overpass instances now expect from non-browser clients.
REQUEST_HEADERS = {
    "User-Agent": "MarketGapFinder/1.0 (Tamil Nadu market analysis tool)",
    "Accept": "application/json",
    "Accept-Encoding": "gzip, deflate, br",
}

# Maps our business categories to OpenStreetMap tags.
CATEGORY_OSM_TAGS: dict[str, tuple[str, str]] = {
    "Pharmacy": ("amenity", "pharmacy"),
    "Supermarket": ("shop", "supermarket"),
    "Restaurant": ("amenity", "restaurant"),
    "Clinic": ("amenity", "clinic"),
    "Coaching Centre": ("amenity", "school"),  # closest OSM proxy tag; treat as an approximation
    "Bakery": ("shop", "bakery"),
    "Hardware Store": ("shop", "hardware"),
    "Salon": ("shop", "hairdresser"),
}


async def count_businesses(lat: float, lon: float, category: str, radius_m: int = 3000) -> int:
    """Counts OSM nodes/ways matching the category's tag within radius_m
    metres of (lat, lon). Returns 0 if the category is unmapped or the
    query fails to find anything (not raising, since 0 competitors is a
    valid and useful result for the market-gap use case).
    """
    tag = CATEGORY_OSM_TAGS.get(category)
    if tag is None:
        return 0
    key, value = tag

    query = f"""
    [out:json][timeout:25];
    (
      node["{key}"="{value}"](around:{radius_m},{lat},{lon});
      way["{key}"="{value}"](around:{radius_m},{lat},{lon});
    );
    out count;
    """

    last_error: Exception | None = None
    result = None
    async with httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=10.0), headers=REQUEST_HEADERS) as client:
        for url in OVERPASS_URLS:
            try:
                resp = await client.post(url, data={"data": query})
                resp.raise_for_status()
                result = resp.json()
                break
            except (httpx.HTTPStatusError, httpx.TransportError) as exc:
                # HTTPStatusError: server responded but rejected us (e.g. 406).
                # TransportError: covers ConnectError/ConnectTimeout/ReadTimeout,
                # i.e. the connection itself never completed. Both are reasons
                # to fall through and try the next mirror.
                last_error = exc
                continue
        else:
            # Every mirror failed — raise so the caller/UI can surface it,
            # same behaviour as before, just after trying all mirrors.
            raise last_error if last_error else RuntimeError("All Overpass endpoints failed")

    try:
        return int(result["elements"][0]["tags"]["total"])
    except (KeyError, IndexError, ValueError, TypeError):
        return 0
