"""Real-world pincode lookups via India Post's free public Pincode API.

No API key required. https://api.postalpincode.in/pincode/{pincode}
"""
from __future__ import annotations

import asyncio

import httpx

POSTAL_API = "https://api.postalpincode.in/pincode/{pincode}"

_MAX_ATTEMPTS = 3
_RETRY_DELAY_SECONDS = 1.5


class PostalLookupUnavailable(httpx.HTTPError):
    """Raised when the India Post API can't be reached at all (DNS/connect/
    timeout failure) after retries, as opposed to the API responding with an
    error. Callers can show this message directly — it's already explains the
    likely cause instead of a raw socket error like 'getaddrinfo failed'.
    """


async def lookup_pincode(pincode: str) -> dict | None:
    """Returns {area, district, state, block} for a valid Indian pincode,
    or None if the pincode doesn't exist / lookup fails.

    Retries transient network/DNS failures a few times before giving up,
    since 'getaddrinfo failed' etc. are usually momentary (flaky Wi-Fi, a
    VPN/proxy hiccup, or the free public API being briefly unreachable)
    rather than a real code problem.
    """
    last_error: Exception | None = None
    for attempt in range(1, _MAX_ATTEMPTS + 1):
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(POSTAL_API.format(pincode=pincode))
                resp.raise_for_status()
                payload = resp.json()
            break
        except (httpx.ConnectError, httpx.TimeoutException) as exc:
            last_error = exc
            if attempt < _MAX_ATTEMPTS:
                await asyncio.sleep(_RETRY_DELAY_SECONDS * attempt)
                continue
            raise PostalLookupUnavailable(
                "Could not reach India Post's Pincode API (api.postalpincode.in). "
                "This is a network/DNS problem on this machine, not a bug in the "
                "app — check your internet connection, disable any VPN/proxy, and "
                "confirm https://api.postalpincode.in/pincode/600001 opens in a "
                "browser. This will work automatically once deployed on Render, "
                "which has normal outbound internet access."
            ) from exc

    if not payload or payload[0].get("Status") != "Success":
        return None

    offices = payload[0].get("PostOffice") or []
    if not offices:
        return None

    po = offices[0]
    return {
        "area": po.get("Name") or po.get("Block") or pincode,
        "district": po.get("District"),
        "state": po.get("State"),
        "block": po.get("Block"),
    }
