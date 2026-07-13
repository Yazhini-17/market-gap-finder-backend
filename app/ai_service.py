"""AI-powered market gap analysis, backed by the Anthropic Claude API.

Two capabilities:
  * generate_insights  – summarize/explain a filtered slice of opportunities
  * analyze_new_area   – score a brand-new area the user types in, that
                          isn't in the seed dataset yet
"""
from __future__ import annotations

import json
import os
import re
from typing import Optional

from anthropic import Anthropic, APIError
from fastapi import HTTPException

from app.models import AnalyzeRequest, AnalyzeResponse, Opportunity

MODEL = "claude-sonnet-5"

_client: Optional[Anthropic] = None


def _get_client() -> Anthropic:
    global _client
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=503,
            detail=(
                "AI features are not configured on this server. "
                "Set ANTHROPIC_API_KEY in the environment."
            ),
        )
    if _client is None:
        _client = Anthropic(api_key=api_key)
    return _client


def _extract_json(text: str) -> dict:
    """Claude is instructed to return raw JSON, but strip code fences
    defensively in case it wraps the response anyway."""
    cleaned = re.sub(r"^```(json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    return json.loads(cleaned)


def generate_insights(
    opportunities: list[Opportunity],
    district: str,
    category: str,
    focus: Optional[str],
) -> dict:
    client = _get_client()

    rows = "\n".join(
        f"- {o.area} ({o.pincode}, {o.district}) | {o.category} | "
        f"pop {o.population} | competitors {o.competitors} | "
        f"demand {o.demand_score} | competition {o.competition_score} | gap {o.gap_score}"
        for o in opportunities[:40]
    )

    focus_line = f'\nThe user specifically wants to know: "{focus}"' if focus else ""

    system = (
        "You are a market-intelligence analyst for a business-opportunity dashboard "
        "covering Tamil Nadu, India. You are given a table of pincode-level market "
        "gap data (higher gapScore = more underserved = better opportunity). "
        "Respond ONLY with raw JSON, no markdown fences, no preamble, matching exactly:\n"
        '{"summary": "2-4 sentence plain-English summary of the pattern in this data", '
        '"recommendations": ["short actionable recommendation", "..."]}\n'
        "Give 3-5 recommendations. Be specific, referencing real area/category names "
        "from the data provided. Do not invent pincodes not present in the data."
    )

    user_message = (
        f"Filters applied — District: {district}, Category: {category}.{focus_line}\n\n"
        f"Data ({len(opportunities)} matching pincodes, showing up to 40):\n{rows or '(no rows match the current filters)'}"
    )

    try:
        response = client.messages.create(
            model=MODEL,
            max_tokens=1000,
            system=system,
            messages=[{"role": "user", "content": user_message}],
        )
    except APIError as exc:
        raise HTTPException(status_code=502, detail=f"AI provider error: {exc}") from exc

    text = "".join(block.text for block in response.content if block.type == "text")
    try:
        parsed = _extract_json(text)
    except (json.JSONDecodeError, ValueError):
        parsed = {"summary": text.strip(), "recommendations": []}

    parsed.setdefault("summary", "")
    parsed.setdefault("recommendations", [])
    return parsed


def analyze_new_area(payload: AnalyzeRequest) -> AnalyzeResponse:
    client = _get_client()

    system = (
        "You are a market-intelligence analyst for a business-opportunity dashboard "
        "covering Tamil Nadu, India. Given details about a candidate area for a new "
        "business, estimate three 0-100 scores the same way the platform's existing "
        "data is scored: demandScore (population size and inferred footfall/purchasing "
        "need for this category), competitionScore (how saturated the category already "
        "is in that area — higher means MORE saturated/worse), and gapScore (the overall "
        "opportunity: roughly demandScore minus a penalty scaled by competitionScore, "
        "0-100, higher = better opportunity). Respond ONLY with raw JSON, no markdown "
        "fences, no preamble, matching exactly:\n"
        '{"demandScore": <int 0-100>, "competitionScore": <int 0-100>, '
        '"gapScore": <int 0-100>, "grade": "<Excellent|Good|Moderate|Low>", '
        '"reasoning": "<2-3 sentences explaining the scores>", '
        '"recommendation": "<1-2 sentence actionable recommendation>"}\n'
        "Grade thresholds on gapScore: Excellent >=80, Good >=65, Moderate >=50, else Low."
    )

    user_message = (
        f"Area: {payload.area}\n"
        f"District: {payload.district}\n"
        f"Category: {payload.category}\n"
        f"Pincode: {payload.pincode or 'unknown'}\n"
        f"Population: {payload.population}\n"
        f"Existing competitors in category: {payload.competitors}\n"
        f"Additional notes: {payload.notes or 'none'}"
    )

    try:
        response = client.messages.create(
            model=MODEL,
            max_tokens=600,
            system=system,
            messages=[{"role": "user", "content": user_message}],
        )
    except APIError as exc:
        raise HTTPException(status_code=502, detail=f"AI provider error: {exc}") from exc

    text = "".join(block.text for block in response.content if block.type == "text")
    try:
        parsed = _extract_json(text)
    except (json.JSONDecodeError, ValueError) as exc:
        raise HTTPException(
            status_code=502, detail="AI provider returned an unparseable response."
        ) from exc

    return AnalyzeResponse(
        demandScore=int(parsed["demandScore"]),
        competitionScore=int(parsed["competitionScore"]),
        gapScore=int(parsed["gapScore"]),
        grade=str(parsed["grade"]),
        reasoning=str(parsed["reasoning"]),
        recommendation=str(parsed["recommendation"]),
    )
