"""Real-time data import: given any real Tamil Nadu pincode + business
category, this pipeline:

  1. Validates the pincode and gets its locality/district via India Post's
     free Pincode API (app/services/postal_service.py).
  2. Geocodes the locality via OpenStreetMap Nominatim, or reuses the
     lat/lon already stored for that pincode (app/services/geocode_service.py).
  3. Counts real nearby competitors of that category via OpenStreetMap's
     Overpass API (app/services/osm_service.py).
  4. Computes Demand/Competition/Gap scores (app/scoring.py) and persists
     the result to MySQL, so it shows up in every other endpoint
     (/api/opportunities, /api/heatmap, /api/export, ...) from then on.

This is the "expand real data to many TN pincodes" feature — any user can
pull a pincode not in the seed set and get it backed by live public data.
"""
from __future__ import annotations

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db import get_db
from app.db_models import OpportunityRecord, Pincode
from app.models import AuthUser, LiveImportRequest, LiveImportResponse
from app.scoring import compute_scores
from app.services import geocode_service, osm_service, postal_service

router = APIRouter(prefix="/api/live", tags=["live-data"])


@router.post("/import", response_model=LiveImportResponse, response_model_by_alias=True)
async def import_live_data(
    payload: LiveImportRequest,
    db: Session = Depends(get_db),
    _user: AuthUser = Depends(get_current_user),
) -> LiveImportResponse:
    try:
        postal = await postal_service.lookup_pincode(payload.pincode)
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"India Post API lookup failed: {exc}") from exc

    if postal is None:
        raise HTTPException(404, f"Pincode {payload.pincode} was not found by India Post's API.")
    if postal["state"] and postal["state"] != "Tamil Nadu":
        raise HTTPException(
            400,
            f"Pincode {payload.pincode} is in {postal['state']}, not Tamil Nadu — "
            "this dashboard is scoped to Tamil Nadu.",
        )

    pin_row = db.query(Pincode).filter(Pincode.pincode == payload.pincode).first()

    if pin_row and pin_row.latitude is not None:
        lat, lon = pin_row.latitude, pin_row.longitude
    else:
        coords = await geocode_service.geocode(
            f"{postal['area']}, {postal['district']}, Tamil Nadu, India",
            district=postal["district"],
        )
        if coords is None:
            raise HTTPException(
                502,
                "Could not geocode this pincode's location — OpenStreetMap's "
                "geocoders (Nominatim and Photon) were both unavailable and "
                f"'{postal['district']}' isn't in the offline district fallback table.",
            )
        lat, lon = coords

    population = (
        pin_row.population
        if pin_row is not None
        else (payload.estimated_population or 50000)
    )

    if pin_row is None:
        pin_row = Pincode(
            pincode=payload.pincode,
            area=postal["area"],
            district=postal["district"],
            state=postal["state"] or "Tamil Nadu",
            latitude=lat,
            longitude=lon,
            population=population,
            population_source=(
                "User-supplied estimate (no seeded Census figure for this pincode yet)"
                if payload.estimated_population
                else "Default placeholder estimate — pass estimatedPopulation for accuracy"
            ),
        )
        db.add(pin_row)
        db.commit()
        db.refresh(pin_row)
    elif pin_row.latitude is None:
        pin_row.latitude, pin_row.longitude = lat, lon
        db.commit()

    try:
        competitors = await osm_service.count_businesses(lat, lon, payload.category, payload.radius_m)
    except httpx.HTTPError as exc:
        detail = str(exc) or exc.__class__.__name__
        raise HTTPException(
            502,
            f"OpenStreetMap Overpass query failed ({detail}). Both overpass-api.de and "
            "overpass.kumi.systems were unreachable — this is almost always a local "
            "network/firewall/antivirus block or a temporary outage of these free public "
            "services, not a bug in the app. Try opening https://overpass-api.de/api/interpreter "
            "directly in a browser to confirm.",
        ) from exc

    demand, competition, gap = compute_scores(population, competitors, payload.category)

    record = (
        db.query(OpportunityRecord)
        .filter(
            OpportunityRecord.pincode == payload.pincode,
            OpportunityRecord.category == payload.category,
        )
        .first()
    )
    if record:
        record.population = population
        record.competitors = competitors
        record.demand_score = demand
        record.competition_score = competition
        record.gap_score = gap
        record.data_source = "live_osm"
    else:
        record = OpportunityRecord(
            pincode=payload.pincode,
            area=postal["area"],
            district=postal["district"],
            category=payload.category,
            population=population,
            competitors=competitors,
            demand_score=demand,
            competition_score=competition,
            gap_score=gap,
            data_source="live_osm",
        )
        db.add(record)
    db.commit()
    db.refresh(record)

    return LiveImportResponse(
        pincode=record.pincode,
        area=record.area,
        district=record.district,
        category=record.category,
        population=record.population,
        competitors=record.competitors,
        demandScore=record.demand_score,
        competitionScore=record.competition_score,
        gapScore=record.gap_score,
        source="India Post API (geo) + OpenStreetMap Overpass API (live competitor count)",
    )
