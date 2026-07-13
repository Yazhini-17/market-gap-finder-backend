"""Pydantic schemas. Field names are camelCase to match the frontend's
TypeScript `Opportunity` type and friends exactly, so the React app can
consume these responses with zero mapping code.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

CamelModel = ConfigDict(populate_by_name=True)


class Opportunity(BaseModel):
    model_config = CamelModel

    rank: int
    pincode: str
    area: str
    district: str
    category: str
    population: int
    competitors: int
    demand_score: int = Field(alias="demandScore")
    competition_score: int = Field(alias="competitionScore")
    gap_score: int = Field(alias="gapScore")


class HeatMapPoint(BaseModel):
    model_config = CamelModel

    pincode: str
    area: str
    district: str
    gap_score: int = Field(alias="gapScore")


class CategoryGap(BaseModel):
    model_config = CamelModel

    category: str
    avg_gap: float = Field(alias="avgGap")
    opportunities: int


class Kpis(BaseModel):
    model_config = CamelModel

    pincodes_analyzed: int = Field(alias="pincodesAnalyzed")
    high_opportunity_zones: int = Field(alias="highOpportunityZones")
    avg_market_gap_score: int = Field(alias="avgMarketGapScore")
    business_categories: int = Field(alias="businessCategories")


class Meta(BaseModel):
    model_config = CamelModel

    districts: list[str]
    categories: list[str]


# ── Auth ──────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    name: Optional[str] = None


class AuthUser(BaseModel):
    model_config = CamelModel

    email: str
    name: Optional[str] = None
    is_admin: bool = Field(default=False, alias="isAdmin")


class AuthResponse(BaseModel):
    model_config = CamelModel

    token: str
    token_type: Literal["bearer"] = Field(default="bearer", alias="tokenType")
    user: AuthUser


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ForgotPasswordResponse(BaseModel):
    model_config = CamelModel

    message: str
    # Demo-only: in a production system this token would be emailed to the
    # user, never returned in the API response. It's surfaced here so the
    # reset flow can be exercised end-to-end without an email provider.
    reset_token: Optional[str] = Field(default=None, alias="resetToken")


class ResetPasswordRequest(BaseModel):
    token: str
    password: str = Field(min_length=6)


class MessageResponse(BaseModel):
    message: str


# ── Admin panel ──────────────────────────────────────────────────────────

class AdminUser(BaseModel):
    model_config = CamelModel

    id: int
    email: str
    name: Optional[str] = None
    is_admin: bool = Field(alias="isAdmin")
    created_at: str = Field(alias="createdAt")


class AdminUserUpdateRequest(BaseModel):
    model_config = CamelModel

    is_admin: Optional[bool] = Field(default=None, alias="isAdmin")
    name: Optional[str] = None


class AdminStats(BaseModel):
    model_config = CamelModel

    total_users: int = Field(alias="totalUsers")
    total_admins: int = Field(alias="totalAdmins")
    total_pincodes: int = Field(alias="totalPincodes")
    total_opportunities: int = Field(alias="totalOpportunities")
    total_districts: int = Field(alias="totalDistricts")
    total_categories: int = Field(alias="totalCategories")


class LoginHistoryEntry(BaseModel):
    model_config = CamelModel

    id: int
    user_id: Optional[int] = Field(default=None, alias="userId")
    email: str
    is_admin: bool = Field(alias="isAdmin")
    ip_address: Optional[str] = Field(default=None, alias="ipAddress")
    user_agent: Optional[str] = Field(default=None, alias="userAgent")
    created_at: str = Field(alias="createdAt")


class AdminActionLogEntry(BaseModel):
    model_config = CamelModel

    id: int
    admin_id: Optional[int] = Field(default=None, alias="adminId")
    admin_email: str = Field(alias="adminEmail")
    action: str
    target_user_id: Optional[int] = Field(default=None, alias="targetUserId")
    target_email: Optional[str] = Field(default=None, alias="targetEmail")
    details: Optional[str] = None
    created_at: str = Field(alias="createdAt")


# ── AI-powered endpoints ─────────────────────────────────────────────────

class InsightsRequest(BaseModel):
    model_config = CamelModel

    district: str = "All Districts"
    category: str = "All Categories"
    search: str = ""
    focus: Optional[str] = Field(
        default=None,
        description="Optional free-text question, e.g. 'which category should I invest in?'",
    )


class InsightsResponse(BaseModel):
    model_config = CamelModel

    summary: str
    recommendations: list[str]
    considered_opportunities: int = Field(alias="consideredOpportunities")


class AnalyzeRequest(BaseModel):
    model_config = CamelModel

    area: str
    district: str
    category: str
    pincode: Optional[str] = None
    population: int = Field(gt=0)
    competitors: int = Field(ge=0)
    notes: Optional[str] = Field(
        default=None, description="Any extra local context, e.g. nearby landmarks, footfall"
    )


class AnalyzeResponse(BaseModel):
    model_config = CamelModel

    demand_score: int = Field(alias="demandScore")
    competition_score: int = Field(alias="competitionScore")
    gap_score: int = Field(alias="gapScore")
    grade: str
    reasoning: str
    recommendation: str


# ── Live data import (real Census/OSM/India-Post-backed) ──────────────────

class LiveImportRequest(BaseModel):
    model_config = CamelModel

    pincode: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")
    category: str
    radius_m: int = Field(default=3000, ge=500, le=10000, alias="radiusM")
    estimated_population: Optional[int] = Field(
        default=None,
        alias="estimatedPopulation",
        description=(
            "Only used the first time a pincode is imported and no seeded "
            "Census-derived population exists for it yet."
        ),
    )


class LiveImportResponse(BaseModel):
    model_config = CamelModel

    pincode: str
    area: str
    district: str
    category: str
    population: int
    competitors: int
    demand_score: int = Field(alias="demandScore")
    competition_score: int = Field(alias="competitionScore")
    gap_score: int = Field(alias="gapScore")
    source: str
