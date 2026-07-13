from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import ai_service, data
from app.auth import get_current_user
from app.db import get_db
from app.models import (
    AnalyzeRequest,
    AnalyzeResponse,
    AuthUser,
    InsightsRequest,
    InsightsResponse,
)

router = APIRouter(prefix="/api", tags=["ai"])


@router.post("/insights", response_model=InsightsResponse, response_model_by_alias=True)
def get_insights(
    payload: InsightsRequest,
    db: Session = Depends(get_db),
    _user: AuthUser = Depends(get_current_user),
) -> InsightsResponse:
    """AI-generated plain-English summary + recommendations for whatever
    slice of the dashboard the user currently has filtered/visible."""
    matching = data.filter_opportunities(db, payload.district, payload.category, payload.search)
    result = ai_service.generate_insights(
        matching, payload.district, payload.category, payload.focus
    )
    return InsightsResponse(
        summary=result["summary"],
        recommendations=result["recommendations"],
        consideredOpportunities=len(matching),
    )


@router.post("/analyze", response_model=AnalyzeResponse, response_model_by_alias=True)
def analyze_area(
    payload: AnalyzeRequest, _user: AuthUser = Depends(get_current_user)
) -> AnalyzeResponse:
    """AI-scored market gap analysis for a new area/category combination
    that isn't in the seed dataset — the core 'market gap finder' feature."""
    return ai_service.analyze_new_area(payload)
