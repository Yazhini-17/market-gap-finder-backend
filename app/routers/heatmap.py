from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import data
from app.auth import get_current_user
from app.db import get_db
from app.models import AuthUser, CategoryGap, HeatMapPoint

router = APIRouter(prefix="/api", tags=["heatmap-analytics"])


@router.get("/heatmap", response_model=list[HeatMapPoint], response_model_by_alias=True)
def get_heatmap(
    district: str = Query("All Districts"),
    db: Session = Depends(get_db),
    _user: AuthUser = Depends(get_current_user),
) -> list[HeatMapPoint]:
    return data.filter_heatmap(db, district)


@router.get(
    "/analytics/category-gap", response_model=list[CategoryGap], response_model_by_alias=True
)
def get_category_gap(
    db: Session = Depends(get_db), _user: AuthUser = Depends(get_current_user)
) -> list[CategoryGap]:
    return data.category_gap_data(db)
