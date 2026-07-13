import os

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth import seed_admin_user, seed_demo_user
from app.db import SessionLocal, init_db
from app.db_models import OpportunityRecord, Pincode
from app.routers import admin, auth, export, heatmap, insights, live, opportunities
from app.seed_data import build_seed_rows

app = FastAPI(
    title="MarketGap API",
    description="Backend for the MarketGap Tamil Nadu business-opportunity dashboard.",
    version="2.0.0",
)

origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()] or [
    "http://localhost:5173",
    "http://localhost:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(opportunities.router)
app.include_router(heatmap.router)
app.include_router(export.router)
app.include_router(insights.router)
app.include_router(live.router)


def _seed_if_empty() -> None:
    db = SessionLocal()
    try:
        if db.query(Pincode).count() > 0:
            return
        pincode_rows, opportunity_rows = build_seed_rows()

        db.bulk_insert_mappings(
            Pincode,
            [
                {
                    "pincode": p, "area": area, "district": district, "state": state,
                    "population": pop, "population_source": src,
                }
                for p, area, district, state, pop, src in pincode_rows
            ],
        )
        db.bulk_insert_mappings(
            OpportunityRecord,
            [
                {
                    "pincode": p, "area": area, "district": district, "category": cat,
                    "population": pop, "competitors": comp, "demand_score": dem,
                    "competition_score": comp_s, "gap_score": gap, "data_source": src,
                }
                for (p, area, district, cat, pop, comp, dem, comp_s, gap, src) in opportunity_rows
            ],
        )
        db.commit()
    finally:
        db.close()


def _seed_demo_user() -> None:
    db = SessionLocal()
    try:
        seed_demo_user(db)
        seed_admin_user(db)
    finally:
        db.close()


@app.on_event("startup")
def on_startup() -> None:
    init_db()
    _seed_if_empty()
    _seed_demo_user()


@app.get("/api/health", tags=["health"])
def health_check() -> dict:
    return {"status": "ok"}
