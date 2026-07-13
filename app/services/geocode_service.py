"""Geocoding for Tamil Nadu localities.

Tries, in order:
  1. OpenStreetMap Nominatim (free, no key) — with retries, since Nominatim's
     public server can return 403 to automated clients even with a correct
     identifying User-Agent (it fingerprints traffic, not just headers, and
     will intermittently block non-browser callers).
  2. Photon (https://photon.komoot.io) — a different free OSM-backed
     geocoder run by Komoot, used as a fallback when Nominatim blocks us.
  3. A built-in centroid table for Tamil Nadu's districts — a last-resort
     approximation so a valid pincode import never hard-fails just because
     both public geocoders are temporarily unavailable.

Respects Nominatim's usage policy: identifying User-Agent, max ~1 req/sec
(callers should not hammer this in a tight loop).
"""
from __future__ import annotations

import asyncio

import httpx

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
PHOTON_URL = "https://photon.komoot.io/api/"

_HEADERS = {
    "User-Agent": "MarketGapFinder/1.0 (contact: admin@example.com)",
    "Accept-Language": "en",
    # Some Nominatim front-ends are stricter with requests that have no
    # Referer at all; harmless to include.
    "Referer": "https://marketgapfinder.local/",
}

_NOMINATIM_RETRIES = 2
_NOMINATIM_RETRY_DELAY_S = 1.0

# Approximate district-headquarters centroids for Tamil Nadu, used only as
# a final fallback if both live geocoders fail.
_DISTRICT_CENTROIDS: dict[str, tuple[float, float]] = {
    "chennai": (13.0827, 80.2707),
    "coimbatore": (11.0168, 76.9558),
    "madurai": (9.9252, 78.1198),
    "trichy": (10.7905, 78.7047),
    "tiruchirappalli": (10.7905, 78.7047),
    "salem": (11.6643, 78.1460),
    "tirunelveli": (8.7139, 77.7567),
    "erode": (11.3410, 77.7172),
    "vellore": (12.9165, 79.1325),
    "tiruppur": (11.1085, 77.3411),
    "thanjavur": (10.7870, 79.1378),
    "kanchipuram": (12.8342, 79.7036),
    "dindigul": (10.3673, 77.9803),
    "karur": (10.9601, 78.0766),
    "namakkal": (11.2189, 78.1677),
}


async def _geocode_nominatim(query: str) -> tuple[float, float] | None:
    async with httpx.AsyncClient(timeout=10, headers=_HEADERS) as client:
        last_exc: Exception | None = None
        for attempt in range(_NOMINATIM_RETRIES + 1):
            try:
                resp = await client.get(
                    NOMINATIM_URL,
                    params={"q": query, "format": "json", "limit": 1, "countrycodes": "in"},
                )
                resp.raise_for_status()
                results = resp.json()
                return (float(results[0]["lat"]), float(results[0]["lon"])) if results else None
            except httpx.HTTPStatusError as exc:
                last_exc = exc
                # 403/429 from Nominatim's anti-bot layer — worth a retry
                # with a short delay, otherwise give up on this provider.
                if exc.response.status_code not in (403, 429) or attempt == _NOMINATIM_RETRIES:
                    break
                await asyncio.sleep(_NOMINATIM_RETRY_DELAY_S)
        if last_exc:
            raise last_exc
    return None


async def _geocode_photon(query: str) -> tuple[float, float] | None:
    async with httpx.AsyncClient(timeout=10, headers=_HEADERS) as client:
        resp = await client.get(PHOTON_URL, params={"q": query, "limit": 1, "osm_tag": "place"})
        resp.raise_for_status()
        payload = resp.json()

    features = payload.get("features") or []
    if not features:
        return None
    lon, lat = features[0]["geometry"]["coordinates"]
    return float(lat), float(lon)


def _geocode_district_fallback(district: str | None) -> tuple[float, float] | None:
    if not district:
        return None
    return _DISTRICT_CENTROIDS.get(district.strip().lower())


async def geocode(query: str, district: str | None = None) -> tuple[float, float] | None:
    """Best-effort geocode of a "locality, district, state, country" string.

    `district` is optional and only used for the final offline fallback if
    both live geocoders are unavailable.
    """
    try:
        coords = await _geocode_nominatim(query)
        if coords is not None:
            return coords
    except httpx.HTTPError:
        pass

    try:
        coords = await _geocode_photon(query)
        if coords is not None:
            return coords
    except httpx.HTTPError:
        pass

    return _geocode_district_fallback(district)
