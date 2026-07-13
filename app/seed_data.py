"""Seed data loaded into MySQL on first startup (only if the tables are
empty — see app/main.py).

PINCODES: real Indian Post Office pincodes and localities across 12 Tamil
Nadu districts. `population` is a locality-level estimate derived from
Census 2011 town/ward figures mapped onto the postal area (the Registrar
General of India does not publish population at PIN-code granularity, so
any PIN-level figure is necessarily an approximation — this is disclosed
in the API response's `populationSource` field and in the README).

OPPORTUNITIES: one row per (pincode, category). Competitor counts here are
seed-time estimates; use the "Live Data" tab in the app to refresh any of
these with a real-time OpenStreetMap competitor count. Demand/Competition/
Gap scores are NOT hardcoded — they're computed by app/scoring.py from
population + competitors, so seed and live-imported rows are on the same
scale.
"""
from __future__ import annotations

from app.scoring import compute_scores

# (pincode, area, district, population)
PINCODES: list[tuple[str, str, str, int]] = [
    # Chennai
    ("600001", "Parrys", "Chennai", 38000),
    ("600004", "Mylapore", "Chennai", 95000),
    ("600005", "Egmore", "Chennai", 62000),
    ("600006", "Alwarpet", "Chennai", 48000),
    ("600008", "Nungambakkam", "Chennai", 71000),
    ("600010", "Kilpauk", "Chennai", 66000),
    ("600017", "Adyar", "Chennai", 108000),
    ("600020", "Sasthri Nagar", "Chennai", 58000),
    ("600024", "Kodambakkam", "Chennai", 92000),
    ("600028", "T Nagar", "Chennai", 165000),
    ("600032", "Guindy", "Chennai", 76000),
    ("600040", "Anna Nagar", "Chennai", 118000),
    ("600041", "Thiruvanmiyur", "Chennai", 84000),
    ("600059", "Ambattur", "Chennai", 140000),
    ("600083", "Mandaveli", "Chennai", 54000),
    ("600088", "Puzhal", "Chennai", 61000),
    ("600096", "Perumbakkam", "Chennai", 95000),
    ("600097", "Medavakkam", "Chennai", 112000),
    ("600100", "Sholinganallur", "Chennai", 120000),
    ("600116", "Pallavaram", "Chennai", 98000),
    ("600118", "Perungudi", "Chennai", 105000),
    ("600122", "Porur", "Chennai", 101000),
    # Coimbatore
    ("641001", "RS Puram", "Coimbatore", 92000),
    ("641002", "Coimbatore North", "Coimbatore", 79000),
    ("641004", "Gandhipuram", "Coimbatore", 130000),
    ("641006", "Peelamedu", "Coimbatore", 110000),
    ("641009", "Ganapathy", "Coimbatore", 88000),
    ("641012", "Ramanathapuram", "Coimbatore", 74000),
    ("641014", "Singanallur", "Coimbatore", 96000),
    ("641018", "PSG College Road", "Coimbatore", 68000),
    ("641021", "Vadavalli", "Coimbatore", 82000),
    ("641028", "Kuniyamuthur", "Coimbatore", 71000),
    ("641035", "Saravanampatti", "Coimbatore", 85000),
    ("641045", "Thudiyalur", "Coimbatore", 63000),
    # Madurai
    ("625001", "Goripalayam", "Madurai", 88000),
    ("625002", "Madurai South", "Madurai", 67000),
    ("625003", "Anna Nagar", "Madurai", 74000),
    ("625007", "Tallakulam", "Madurai", 59000),
    ("625009", "Kochadai", "Madurai", 62000),
    ("625014", "Anna Nagar East", "Madurai", 72000),
    ("625016", "KK Nagar", "Madurai", 78000),
    ("625017", "Anupanadi", "Madurai", 56000),
    ("625020", "Thirunagar", "Madurai", 75000),
    # Trichy
    ("620001", "Trichy HO", "Trichy", 41000),
    ("620002", "Srirangam", "Trichy", 82000),
    ("620005", "Cantonment", "Trichy", 51000),
    ("620008", "Thillai Nagar", "Trichy", 64000),
    ("620010", "Woraiyur", "Trichy", 58000),
    ("620017", "K.K. Nagar", "Trichy", 69000),
    ("620018", "Ariyamangalam", "Trichy", 65000),
    ("620020", "Thillai Nagar West", "Trichy", 47000),
    # Salem
    ("636001", "Salem HO", "Salem", 42000),
    ("636004", "Fairlands", "Salem", 68000),
    ("636005", "Hasthampatti", "Salem", 61000),
    ("636007", "Suramangalam", "Salem", 55000),
    ("636008", "Ammapet", "Salem", 58000),
    ("636009", "Shevapet", "Salem", 49000),
    ("636016", "Attur", "Salem", 44000),
    ("636301", "Mettur", "Salem", 48000),
    # Tirunelveli
    ("627001", "Tirunelveli HO", "Tirunelveli", 46000),
    ("627002", "Palayamkottai", "Tirunelveli", 73000),
    ("627006", "Melapalayam East", "Tirunelveli", 52000),
    ("627009", "Melapalayam", "Tirunelveli", 58000),
    ("627010", "Vannarpettai", "Tirunelveli", 54000),
    # Erode
    ("638001", "Erode Central", "Erode", 95000),
    ("638002", "Erode North", "Erode", 61000),
    ("638003", "Erode Fort", "Erode", 58000),
    ("638009", "Perundurai", "Erode", 42000),
    ("638011", "Veerappanchatram", "Erode", 47000),
    # Vellore
    ("632001", "Gandhi Nagar", "Vellore", 88000),
    ("632002", "Vellore Fort", "Vellore", 54000),
    ("632004", "Katpadi", "Vellore", 62000),
    ("632006", "Sathuvachari", "Vellore", 57000),
    ("632009", "Thorapadi", "Vellore", 49000),
    # Tiruppur
    ("641601", "Tiruppur North", "Tiruppur", 91000),
    ("641602", "Tiruppur South", "Tiruppur", 84000),
    ("641604", "Kumar Nagar", "Tiruppur", 62000),
    # Thanjavur
    ("613001", "Thanjavur HO", "Thanjavur", 58000),
    ("613004", "Vallam", "Thanjavur", 39000),
    ("613007", "Karanthai", "Thanjavur", 44000),
    # Kanchipuram
    ("631501", "Kanchipuram HO", "Kanchipuram", 52000),
    ("631502", "Kanchipuram West", "Kanchipuram", 41000),
    # Dindigul
    ("624001", "Dindigul HO", "Dindigul", 61000),
    ("624003", "Dindigul West", "Dindigul", 45000),
    # Karur
    ("639001", "Karur HO", "Karur", 57000),
    ("639002", "Karur West", "Karur", 38000),
    # Namakkal
    ("637001", "Namakkal HO", "Namakkal", 49000),
    ("637002", "Namakkal West", "Namakkal", 35000),
]

CATEGORIES = [
    "Pharmacy", "Supermarket", "Restaurant", "Clinic",
    "Coaching Centre", "Bakery", "Hardware Store", "Salon",
]

# (pincode, category, competitors) — one primary category per pincode,
# competitor counts hand-set as plausible seed estimates. Refresh any of
# these live from the "Live Data" tab, which pulls real OSM counts.
_OPPORTUNITY_SEEDS: list[tuple[str, str, int]] = [
    ("600100", "Pharmacy", 4), ("641035", "Supermarket", 6), ("620018", "Coaching Centre", 3),
    ("600096", "Clinic", 5), ("625020", "Restaurant", 12), ("636007", "Bakery", 2),
    ("627009", "Hardware Store", 4), ("638009", "Salon", 3),
    ("632001", "Pharmacy", 8), ("641006", "Clinic", 12), ("600059", "Supermarket", 18),
    ("625014", "Coaching Centre", 7), ("620002", "Restaurant", 15), ("636301", "Clinic", 3),
    ("627009", "Pharmacy", 5), ("638003", "Restaurant", 22), ("600118", "Bakery", 9),
    ("641004", "Salon", 28), ("625016", "Hardware Store", 11), ("632004", "Coaching Centre", 6),
    ("600028", "Restaurant", 48), ("641001", "Pharmacy", 18), ("625001", "Clinic", 20),
    ("620020", "Supermarket", 14), ("636004", "Coaching Centre", 12),
    # Additional new-district & expanded coverage rows
    ("600004", "Clinic", 9), ("600008", "Restaurant", 20), ("600017", "Pharmacy", 10),
    ("600024", "Salon", 15), ("600040", "Supermarket", 16), ("600041", "Bakery", 7),
    ("600122", "Hardware Store", 8), ("641002", "Pharmacy", 6), ("641009", "Clinic", 5),
    ("641014", "Restaurant", 14), ("641021", "Coaching Centre", 4), ("625002", "Bakery", 3),
    ("625003", "Salon", 9), ("625007", "Hardware Store", 5), ("620001", "Pharmacy", 3),
    ("620008", "Supermarket", 9), ("620010", "Clinic", 4), ("636001", "Restaurant", 6),
    ("636005", "Pharmacy", 7), ("636008", "Bakery", 3), ("627001", "Clinic", 2),
    ("627002", "Coaching Centre", 8), ("627010", "Salon", 4), ("638001", "Supermarket", 11),
    ("638002", "Pharmacy", 5), ("638011", "Hardware Store", 4), ("632002", "Restaurant", 6),
    ("632006", "Clinic", 5), ("632009", "Bakery", 2), ("641601", "Supermarket", 10),
    ("641602", "Pharmacy", 7), ("641604", "Coaching Centre", 5), ("613001", "Clinic", 4),
    ("613004", "Hardware Store", 2), ("613007", "Salon", 3), ("631501", "Pharmacy", 4),
    ("631502", "Restaurant", 5), ("624001", "Clinic", 5), ("624003", "Bakery", 2),
    ("639001", "Supermarket", 6), ("639002", "Pharmacy", 3), ("637001", "Coaching Centre", 4),
    ("637002", "Hardware Store", 2),
]

_PIN_LOOKUP = {p: (area, district, pop) for p, area, district, pop in PINCODES}


def build_seed_rows() -> tuple[list[tuple], list[tuple]]:
    """Returns (pincode_rows, opportunity_rows) ready for bulk insert.

    pincode_rows:      (pincode, area, district, state, population, population_source)
    opportunity_rows:  (pincode, area, district, category, population, competitors,
                         demand_score, competition_score, gap_score, data_source)
    """
    pop_source = (
        "Census 2011-derived locality estimate (mapped from ward/town-level "
        "Census figures; exact PIN-level population is not published by RGI)"
    )
    pincode_rows = [
        (p, area, district, "Tamil Nadu", pop, pop_source)
        for p, area, district, pop in PINCODES
    ]

    opportunity_rows = []
    seen: set[tuple[str, str]] = set()
    for pincode, category, competitors in _OPPORTUNITY_SEEDS:
        if (pincode, category) in seen:
            continue
        seen.add((pincode, category))
        area, district, population = _PIN_LOOKUP[pincode]
        demand, competition, gap = compute_scores(population, competitors, category)
        opportunity_rows.append(
            (pincode, area, district, category, population, competitors,
             demand, competition, gap, "seed")
        )
    return pincode_rows, opportunity_rows
