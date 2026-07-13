"""MySQL-backed data access layer.

This replaces the original in-memory OPPORTUNITIES/HEAT_MAP_DATA lists —
same function names/signatures the routers already call, but every
function now takes a `db: Session` and reads from the `opportunities`
table (populated at startup by app/seed_data.py, and kept fresh via the
/api/live/import endpoint in app/routers/live.py).
"""
from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db_models import OpportunityRecord
from app.models import CategoryGap, HeatMapPoint, Opportunity

DISTRICTS = [
    "All Districts", "Chennai", "Coimbatore", "Madurai", "Trichy",
    "Salem", "Tirunelveli", "Erode", "Vellore", "Tiruppur",
    "Thanjavur", "Kanchipuram", "Dindigul", "Karur", "Namakkal",
]

CATEGORIES = [
    "All Categories", "Pharmacy", "Supermarket", "Restaurant", "Clinic",
    "Coaching Centre", "Bakery", "Hardware Store", "Salon",
]


def _to_opportunity(row: OpportunityRecord, rank: int) -> Opportunity:
    return Opportunity(
        rank=rank,
        pincode=row.pincode,
        area=row.area,
        district=row.district,
        category=row.category,
        population=row.population,
        competitors=row.competitors,
        demandScore=row.demand_score,
        competitionScore=row.competition_score,
        gapScore=row.gap_score,
    )


def filter_opportunities(
    db: Session,
    district: str = "All Districts",
    category: str = "All Categories",
    search: str = "",
) -> list[Opportunity]:
    query = db.query(OpportunityRecord)
    if district and district != "All Districts":
        query = query.filter(OpportunityRecord.district == district)
    if category and category != "All Categories":
        query = query.filter(OpportunityRecord.category == category)
    search = search.strip()
    if search:
        like = f"%{search}%"
        query = query.filter(
            (OpportunityRecord.area.ilike(like)) | (OpportunityRecord.pincode.ilike(like))
        )
    rows = query.order_by(OpportunityRecord.gap_score.desc()).all()
    return [_to_opportunity(row, i + 1) for i, row in enumerate(rows)]


def get_opportunity_by_pincode(db: Session, pincode: str) -> Opportunity | None:
    row = (
        db.query(OpportunityRecord)
        .filter(OpportunityRecord.pincode == pincode)
        .order_by(OpportunityRecord.gap_score.desc())
        .first()
    )
    if row is None:
        return None
    return _to_opportunity(row, 1)


def filter_heatmap(db: Session, district: str = "All Districts") -> list[HeatMapPoint]:
    query = db.query(OpportunityRecord)
    if district and district != "All Districts":
        query = query.filter(OpportunityRecord.district == district)
    rows = query.all()

    best_per_pincode: dict[str, OpportunityRecord] = {}
    for row in rows:
        current = best_per_pincode.get(row.pincode)
        if current is None or row.gap_score > current.gap_score:
            best_per_pincode[row.pincode] = row

    return [
        HeatMapPoint(pincode=r.pincode, area=r.area, district=r.district, gapScore=r.gap_score)
        for r in best_per_pincode.values()
    ]


def category_gap_data(db: Session) -> list[CategoryGap]:
    rows = (
        db.query(
            OpportunityRecord.category,
            func.avg(OpportunityRecord.gap_score),
            func.count(OpportunityRecord.id),
        )
        .group_by(OpportunityRecord.category)
        .order_by(func.avg(OpportunityRecord.gap_score).desc())
        .all()
    )
    return [
        CategoryGap(category=category, avgGap=round(float(avg_gap), 1), opportunities=count)
        for category, avg_gap, count in rows
    ]


def total_pincodes(db: Session) -> int:
    return db.query(func.count(func.distinct(OpportunityRecord.pincode))).scalar() or 0
