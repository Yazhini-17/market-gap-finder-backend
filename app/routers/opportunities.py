from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app import data
from app.auth import get_current_user
from app.db import get_db
from app.models import AuthUser, Kpis, Meta, Opportunity

router = APIRouter(prefix="/api", tags=["opportunities"])


@router.get("/meta", response_model=Meta, response_model_by_alias=True)
def get_meta() -> Meta:
    return Meta(districts=data.DISTRICTS, categories=data.CATEGORIES)


@router.get("/opportunities", response_model=list[Opportunity], response_model_by_alias=True)
def list_opportunities(
    district: str = Query("All Districts"),
    category: str = Query("All Categories"),
    search: str = Query(""),
    sort_by: Literal["gapScore", "demandScore", "population", "rank"] = Query(
        "gapScore", alias="sortBy"
    ),
    sort_dir: Literal["asc", "desc"] = Query("desc", alias="sortDir"),
    limit: Optional[int] = Query(None, ge=1),
    db: Session = Depends(get_db),
    _user: AuthUser = Depends(get_current_user),
) -> list[Opportunity]:
    results = data.filter_opportunities(db, district, category, search)

    key_map = {
        "gapScore": lambda o: o.gap_score,
        "demandScore": lambda o: o.demand_score,
        "population": lambda o: o.population,
        "rank": lambda o: o.rank,
    }
    results = sorted(results, key=key_map[sort_by], reverse=(sort_dir == "desc"))

    if limit is not None:
        results = results[:limit]
    return results


@router.get("/opportunities/{pincode}", response_model=Opportunity, response_model_by_alias=True)
def get_opportunity(
    pincode: str, db: Session = Depends(get_db), _user: AuthUser = Depends(get_current_user)
) -> Opportunity:
    result = data.get_opportunity_by_pincode(db, pincode)
    if result is None:
        raise HTTPException(status_code=404, detail=f"No opportunity found for pincode {pincode}")
    return result


@router.get("/kpis", response_model=Kpis, response_model_by_alias=True)
def get_kpis(
    district: str = Query("All Districts"),
    category: str = Query("All Categories"),
    search: str = Query(""),
    db: Session = Depends(get_db),
    _user: AuthUser = Depends(get_current_user),
) -> Kpis:
    filtered = data.filter_opportunities(db, district, category, search)
    heat = data.filter_heatmap(db, district)

    avg_gap = round(sum(o.gap_score for o in filtered) / len(filtered)) if filtered else 0
    high_opportunity = len([h for h in heat if h.gap_score >= 65])

    return Kpis(
        pincodesAnalyzed=data.total_pincodes(db),
        highOpportunityZones=high_opportunity,
        avgMarketGapScore=avg_gap,
        businessCategories=len(data.CATEGORIES) - 1,
    )
