"""The Market Gap Score formula.

This is the one place the "Demand Score - Competition Score = Gap Score"
logic from the spec actually lives, so every code path (seed data, live
OpenStreetMap import, /api/analyze) produces numbers the same way.

DEMAND SCORE (0-100)
  Driven by population on a log curve (so a 20k-person town and a
  200k-person town aren't 10x apart the way population itself is), then
  adjusted by a per-category demand weight — e.g. pharmacies/restaurants
  have a higher baseline demand ceiling than hardware stores.

COMPETITION SCORE (0-100)
  Driven by competitor density: competitors per 10,000 residents. A
  handful of pharmacies in a 100k-person area scores low competition; the
  same count in a 10k-person area scores high.

GAP SCORE
  demand_score - competition_score, clamped to [0, 100]. Higher = more
  under-served relative to demand = better opportunity, matching the
  product spec exactly.
"""
from __future__ import annotations

import math

# Relative baseline demand for each category (1.0 = average). These are
# editorial judgment calls, not derived from a dataset — tune freely.
CATEGORY_DEMAND_WEIGHT: dict[str, float] = {
    "Pharmacy": 1.15,
    "Supermarket": 1.05,
    "Restaurant": 1.10,
    "Clinic": 1.10,
    "Coaching Centre": 0.95,
    "Bakery": 0.90,
    "Hardware Store": 0.85,
    "Salon": 0.90,
}

DEFAULT_WEIGHT = 1.0


def compute_scores(population: int, competitors: int, category: str) -> tuple[int, int, int]:
    """Returns (demand_score, competition_score, gap_score), each 0-100."""
    population = max(int(population), 1000)
    competitors = max(int(competitors), 0)
    weight = CATEGORY_DEMAND_WEIGHT.get(category, DEFAULT_WEIGHT)

    # log10(1,000) = 3 -> 0 baseline; log10(300,000) ~= 5.48 -> ~100 baseline (pre-weight)
    pop_factor = (math.log10(population) - 3) * 45.0
    demand_score = round(min(100, max(10, pop_factor * weight)))

    density_per_10k = competitors / max(population / 10000, 0.1)
    competition_score = round(min(100, density_per_10k * 12.0))

    gap_score = max(0, min(100, demand_score - competition_score))
    return demand_score, competition_score, gap_score
