import csv
import io
from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app import data
from app.auth import get_current_user
from app.db import get_db
from app.models import AuthUser

router = APIRouter(prefix="/api", tags=["export"])


@router.get("/export")
def export_opportunities(
    district: str = Query("All Districts"),
    category: str = Query("All Categories"),
    search: str = Query(""),
    format: Literal["csv", "json"] = Query("csv"),
    db: Session = Depends(get_db),
    _user: AuthUser = Depends(get_current_user),
) -> StreamingResponse:
    rows = data.filter_opportunities(db, district, category, search)

    if format == "json":
        import json

        payload = json.dumps([r.model_dump(by_alias=True) for r in rows], indent=2)
        return StreamingResponse(
            iter([payload]),
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=market-gap-opportunities.json"},
        )

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        ["Rank", "Pincode", "Area", "District", "Category", "Population",
         "Competitors", "Demand Score", "Competition Score", "Gap Score"]
    )
    for o in rows:
        writer.writerow(
            [o.rank, o.pincode, o.area, o.district, o.category, o.population,
             o.competitors, o.demand_score, o.competition_score, o.gap_score]
        )
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=market-gap-opportunities.csv"},
    )
