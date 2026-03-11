import os
import pandas as pd

# Paths
INPUT_PATH = "data/processed/contacts_enriched.csv"
OUTPUT_PATH = "data/processed/contacts_scored.csv"

# Dimension weights
WEIGHTS = {
    "sector_fit": 0.35,
    "relationship_depth": 0.30,
    "halo_value": 0.20,
    "emerging_fit": 0.15,
}

# Tier thresholds
TIERS = [
    (8.0, "PRIORITY CLOSE"),
    (6.5, "STRONG FIT"),
    (5.0, "MODERATE FIT"),
    (0.0, "WEAK FIT"),
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def to_bool(val):
    """Convert CSV string booleans to Python bools."""
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        if val.strip().lower() == "true":
            return True
        if val.strip().lower() == "false":
            return False
    return None


# ---------------------------------------------------------------------------
# Dimension 1: Sector & Mandate Fit (35%)
# ---------------------------------------------------------------------------

def score_sector_fit(row):
    """
    Score 1-10 based on whether the org is an LP with a private credit
    and/or sustainability mandate aligned with PaceZero.
    """
    is_lp = to_bool(row.get("is_lp"))
    lp_confidence = str(row.get("lp_confidence", "Low")).strip()
    has_both = to_bool(row.get("has_both"))
    has_credit = to_bool(row.get("has_private_credit_allocation"))
    has_sustainability = to_bool(row.get("has_sustainability_mandate"))

    # Hard floor — not an LP at all
    if is_lp is False:
        return 1, "Not an LP — originates loans, manages assets for others, or is a service provider"

    # Unknown LP status
    if is_lp is None:
        return 3, "LP status unclear — insufficient public data"

    # LP confirmed — score on mandate alignment
    if has_both is True:
        base = 9 if lp_confidence == "High" else 8
        return base, "LP with both private credit allocation and sustainability mandate — strong fit"

    if has_credit is True and has_sustainability is None:
        return 7, "LP with private credit allocation — sustainability mandate unclear"

    if has_sustainability is True and has_credit is None:
        return 6, "LP with sustainability mandate — private credit allocation unclear"

    if has_credit is True and has_sustainability is False:
        return 6, "LP with private credit allocation but no sustainability mandate"

    if has_sustainability is True and has_credit is False:
        return 5, "LP with sustainability mandate but no known private credit allocation"

    if has_credit is False and has_sustainability is False:
        return 3, "LP but no evidence of private credit or sustainability mandate"

    return 4, "LP confirmed but mandate alignment unclear — insufficient public data"


# ---------------------------------------------------------------------------
# Dimension 2: Relationship Depth (30%)
# ---------------------------------------------------------------------------

def score_relationship_depth(row):
    """
    Use the pre-computed Relationship Depth from the CSV directly.
    Already on a 1-10 scale.
    """
    val = row.get("Relationship Depth")
    try:
        score = float(val)
        score = max(1.0, min(10.0, score))
        return score, f"Pre-computed CRM relationship score: {score}"
    except (TypeError, ValueError):
        return 1, "Relationship Depth missing or invalid"


# ---------------------------------------------------------------------------
# Dimension 3: Halo & Strategic Value (20%)
# ---------------------------------------------------------------------------

def score_halo_value(row):
    """
    Score 1-10 based on how recognizable and strategically valuable
    winning this LP would be for PaceZero's fundraising.
    """
    halo = str(row.get("halo_value", "")).strip().lower()
    aum = str(row.get("aum", "Unknown")).strip().lower()

    if halo == "high":
        base = 9
        reason = "Highly recognized institution — winning this LP would send a strong market signal"
    elif halo == "medium":
        base = 5
        reason = "Moderately recognized — some strategic value but not a marquee name"
    elif halo == "low":
        base = 2
        reason = "Limited brand recognition — low strategic signaling value"
    else:
        base = 3
        reason = "Halo value unknown — defaulting to low-medium"

    # Bump slightly for large known AUM
    if any(x in aum for x in ["$5b", "$6b", "$7b", "$8b", "$9b", "$10b", "$20b", "$50b", "$100b"]):
        base = min(10, base + 1)
        reason += f" | Large AUM ({row.get('aum')}) adds institutional weight"

    return base, reason


# ---------------------------------------------------------------------------
# Dimension 4: Emerging Manager Fit (15%)
# ---------------------------------------------------------------------------

def score_emerging_fit(row):
    """
    Score 1-10 based on whether this LP has structural appetite for
    backing a Fund I/II or emerging manager like PaceZero.

    Uses two layers:
    1. Enrichment signal — what the model found about emerging manager programs
    2. Org type caps and floors — structural reality of how these institutions operate
    """
    appetite = str(row.get("emerging_manager_appetite", "")).strip().lower()
    org_type = str(row.get("Org Type", "")).strip().lower()

    # ── Org type structural rules ──
    # These caps and floors apply regardless of what enrichment found.
    # They reflect how these institution types structurally behave.

    # Hard caps — these org types almost never back emerging managers
    hard_cap_types = {
        "pension":        4,
        "insurance":      4,
        "asset manager":  4,
    }

    # Soft floors — these org types are structurally open to emerging managers
    soft_floor_types = {
        "fund of funds":        6,
        "single family office": 5,
        "multi-family office":  5,
        "hnwi":                 5,
    }

    # Neutral types — no cap or floor, enrichment signal drives the score
    # foundation, endowment, ria, fia, private capital firm → no structural rule

    def get_cap():
        for key, cap in hard_cap_types.items():
            if key in org_type:
                return cap
        return None

    def get_floor():
        for key, floor in soft_floor_types.items():
            if key in org_type:
                return floor
        return None

    cap = get_cap()
    floor = get_floor()

    # ── Base score from enrichment signal ──
    if appetite == "high":
        base = 9
        reason = "Known emerging manager program or documented history of Fund I/II commitments"

    elif appetite == "medium":
        base = 6
        reason = "Some openness to emerging managers — moderate evidence found"

    elif appetite == "low":
        base = 2
        reason = "Prefers established managers — low structural fit for PaceZero as Fund II"

    else:
        # Unknown — use org type as the signal
        if floor is not None:
            base = floor
            reason = f"Emerging manager appetite unknown — org type ({row.get('Org Type')}) is structurally open to emerging managers"
        elif cap is not None:
            base = 3
            reason = f"Emerging manager appetite unknown — org type ({row.get('Org Type')}) structurally favours established managers"
        else:
            base = 4
            reason = "Emerging manager appetite unknown — insufficient evidence, defaulting to cautious mid-low"

    # ── Apply cap and floor ──
    if cap is not None and base > cap:
        base = cap
        reason += f" | Capped at {cap} — {row.get('Org Type')} institutions structurally prefer established managers"

    if floor is not None and base < floor:
        base = floor
        reason += f" | Floored at {floor} — {row.get('Org Type')} org type is structurally open to emerging managers"

    return base, reason

# ---------------------------------------------------------------------------
# Composite scoring and tiering
# ---------------------------------------------------------------------------

def assign_tier(composite):
    for threshold, label in TIERS:
        if composite >= threshold:
            return label
    return "WEAK FIT"


def estimate_check_size(row):
    """
    Estimate a likely commitment range based on AUM and org type.
    """
    aum_str = str(row.get("aum", "Unknown")).strip().lower()
    org_type = str(row.get("Org Type", "")).strip().lower()

    allocation_map = {
        "pension": (0.005, 0.02),
        "insurance": (0.005, 0.02),
        "endowment": (0.01, 0.03),
        "foundation": (0.01, 0.03),
        "fund of funds": (0.02, 0.05),
        "multi-family office": (0.02, 0.05),
        "single family office": (0.03, 0.10),
        "hnwi": (0.03, 0.10),
        "asset manager": (0.005, 0.03),
        "ria": (0.005, 0.03),
        "fia": (0.005, 0.03),
    }

    # Parse AUM string to numeric
    aum_numeric = None
    try:
        clean = aum_str.replace("$", "").replace(",", "").strip()
        if clean.endswith("b"):
            aum_numeric = float(clean[:-1]) * 1_000_000_000
        elif clean.endswith("m"):
            aum_numeric = float(clean[:-1]) * 1_000_000
        elif clean.endswith("t"):
            aum_numeric = float(clean[:-1]) * 1_000_000_000_000
        elif clean.replace(".", "").isdigit():
            aum_numeric = float(clean)
    except (ValueError, AttributeError):
        pass

    if aum_numeric is None:
        return "Unknown — AUM not found"

    alloc_low, alloc_high = 0.01, 0.03  # default
    for key, (lo, hi) in allocation_map.items():
        if key in org_type:
            alloc_low, alloc_high = lo, hi
            break

    def fmt(n):
        if n >= 1_000_000_000:
            return f"${n / 1_000_000_000:.1f}B"
        if n >= 1_000_000:
            return f"${n / 1_000_000:.0f}M"
        return f"${n:,.0f}"

    return f"{fmt(aum_numeric * alloc_low)} – {fmt(aum_numeric * alloc_high)}"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def score_contacts(df):
    results = []

    for _, row in df.iterrows():
        s1, r1 = score_sector_fit(row)
        s2, r2 = score_relationship_depth(row)
        s3, r3 = score_halo_value(row)
        s4, r4 = score_emerging_fit(row)

        composite = round(
            s1 * WEIGHTS["sector_fit"] +
            s2 * WEIGHTS["relationship_depth"] +
            s3 * WEIGHTS["halo_value"] +
            s4 * WEIGHTS["emerging_fit"],
            2
        )

        result = row.to_dict()
        result.update({
            "score_sector_fit": s1,
            "score_relationship_depth": s2,
            "score_halo_value": s3,
            "score_emerging_fit": s4,
            "composite_score": composite,
            "tier": assign_tier(composite),
            "estimated_check_size": estimate_check_size(row),
            "reasoning_sector_fit": r1,
            "reasoning_relationship_depth": r2,
            "reasoning_halo_value": r3,
            "reasoning_emerging_fit": r4,
        })
        results.append(result)

    df_scored = pd.DataFrame(results)
    df_scored = df_scored.sort_values("composite_score", ascending=False).reset_index(drop=True)
    return df_scored


def main():
    if not os.path.exists(INPUT_PATH):
        raise FileNotFoundError(
            f"Input file not found: {INPUT_PATH}\n"
            "Make sure you have run src/enrich.py first."
        )

    df = pd.read_csv(INPUT_PATH)
    print(f"Scoring {len(df)} contacts across 4 dimensions...")

    df_scored = score_contacts(df)

    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    df_scored.to_csv(OUTPUT_PATH, index=False)

    print(f"Scored file saved to {OUTPUT_PATH}")

    # Tier summary
    print(f"\nTier breakdown:")
    tier_counts = df_scored["tier"].value_counts()
    for tier, count in tier_counts.items():
        print(f"  {tier}: {count}")

    # Top 10 preview
    preview_cols = [
        "Contact Name", "Organization", "composite_score", "tier",
        "score_sector_fit", "score_relationship_depth",
        "score_halo_value", "score_emerging_fit", "estimated_check_size"
    ]
    available = [c for c in preview_cols if c in df_scored.columns]
    print(f"\nTop 10 prospects:")
    print(df_scored[available].head(10).to_string(index=False))


if __name__ == "__main__":
    main()