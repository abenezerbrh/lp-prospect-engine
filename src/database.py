import os
import sqlite3
import pandas as pd

# Path to the SQLite database
DB_PATH = "db/prospects.db"


def get_connection():
    """Get a connection to the SQLite database."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    return sqlite3.connect(DB_PATH)


def init_db():
    """
    Create the database tables if they don't exist yet.
    Run this once before saving any data.
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS prospects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,

            -- Original contact fields
            contact_name TEXT,
            organization TEXT,
            org_type TEXT,
            role TEXT,
            email TEXT,
            region TEXT,
            contact_status TEXT,
            relationship_depth REAL,

            -- Enrichment fields
            is_lp INTEGER,
            lp_confidence TEXT,
            lp_evidence TEXT,
            org_type_confirmed TEXT,
            aum TEXT,
            aum_source TEXT,
            has_private_credit_allocation INTEGER,
            has_sustainability_mandate INTEGER,
            has_both INTEGER,
            mandate_evidence TEXT,
            halo_value TEXT,
            halo_evidence TEXT,
            emerging_manager_appetite TEXT,
            emerging_manager_evidence TEXT,
            check_size_notes TEXT,
            overall_enrichment_confidence TEXT,
            research_notes TEXT,

            -- Scoring fields
            score_sector_fit REAL,
            score_relationship_depth REAL,
            score_halo_value REAL,
            score_emerging_fit REAL,
            composite_score REAL,
            tier TEXT,
            estimated_check_size TEXT,

            -- Reasoning fields
            reasoning_sector_fit TEXT,
            reasoning_relationship_depth TEXT,
            reasoning_halo_value TEXT,
            reasoning_emerging_fit TEXT,

            -- Metadata
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Index on org name for fast lookups
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_organization
        ON prospects (organization)
    """)

    # Index on composite score for fast sorting
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_composite_score
        ON prospects (composite_score DESC)
    """)

    conn.commit()
    conn.close()
    print(f"Database initialized at {DB_PATH}")


def save_scored_contacts(csv_path="data/processed/contacts_scored.csv"):
    """
    Load the scored CSV and upsert all records into the database.
    If a contact already exists (matched by contact_name + organization),
    their record is updated rather than duplicated.
    """
    if not os.path.exists(csv_path):
        raise FileNotFoundError(
            f"Scored file not found: {csv_path}\n"
            "Make sure you have run src/score.py first."
        )

    df = pd.read_csv(csv_path)

    # Normalize column names to lowercase with underscores
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]

    conn = get_connection()
    cursor = conn.cursor()

    inserted = 0
    updated = 0

    for _, row in df.iterrows():
        # Check if this contact already exists
        cursor.execute("""
            SELECT id FROM prospects
            WHERE contact_name = ? AND organization = ?
        """, (row.get("contact_name"), row.get("organization")))

        existing = cursor.fetchone()

        if existing:
            # Update existing record
            cursor.execute("""
                UPDATE prospects SET
                    org_type = ?,
                    role = ?,
                    email = ?,
                    region = ?,
                    contact_status = ?,
                    relationship_depth = ?,
                    is_lp = ?,
                    lp_confidence = ?,
                    lp_evidence = ?,
                    org_type_confirmed = ?,
                    aum = ?,
                    aum_source = ?,
                    has_private_credit_allocation = ?,
                    has_sustainability_mandate = ?,
                    has_both = ?,
                    mandate_evidence = ?,
                    halo_value = ?,
                    halo_evidence = ?,
                    emerging_manager_appetite = ?,
                    emerging_manager_evidence = ?,
                    check_size_notes = ?,
                    overall_enrichment_confidence = ?,
                    research_notes = ?,
                    score_sector_fit = ?,
                    score_relationship_depth = ?,
                    score_halo_value = ?,
                    score_emerging_fit = ?,
                    composite_score = ?,
                    tier = ?,
                    estimated_check_size = ?,
                    reasoning_sector_fit = ?,
                    reasoning_relationship_depth = ?,
                    reasoning_halo_value = ?,
                    reasoning_emerging_fit = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE contact_name = ? AND organization = ?
            """, (
                row.get("org_type"),
                row.get("role"),
                row.get("email"),
                row.get("region"),
                row.get("contact_status"),
                row.get("relationship_depth"),
                row.get("is_lp"),
                row.get("lp_confidence"),
                row.get("lp_evidence"),
                row.get("org_type_confirmed"),
                row.get("aum"),
                row.get("aum_source"),
                row.get("has_private_credit_allocation"),
                row.get("has_sustainability_mandate"),
                row.get("has_both"),
                row.get("mandate_evidence"),
                row.get("halo_value"),
                row.get("halo_evidence"),
                row.get("emerging_manager_appetite"),
                row.get("emerging_manager_evidence"),
                row.get("check_size_notes"),
                row.get("overall_enrichment_confidence"),
                row.get("research_notes"),
                row.get("score_sector_fit"),
                row.get("score_relationship_depth"),
                row.get("score_halo_value"),
                row.get("score_emerging_fit"),
                row.get("composite_score"),
                row.get("tier"),
                row.get("estimated_check_size"),
                row.get("reasoning_sector_fit"),
                row.get("reasoning_relationship_depth"),
                row.get("reasoning_halo_value"),
                row.get("reasoning_emerging_fit"),
                row.get("contact_name"),
                row.get("organization"),
            ))
            updated += 1

        else:
            # Insert new record
            cursor.execute("""
                INSERT INTO prospects (
                    contact_name, organization, org_type, role, email, region,
                    contact_status, relationship_depth,
                    is_lp, lp_confidence, lp_evidence, org_type_confirmed,
                    aum, aum_source, has_private_credit_allocation,
                    has_sustainability_mandate, has_both, mandate_evidence,
                    halo_value, halo_evidence, emerging_manager_appetite,
                    emerging_manager_evidence, check_size_notes,
                    overall_enrichment_confidence, research_notes,
                    score_sector_fit, score_relationship_depth,
                    score_halo_value, score_emerging_fit,
                    composite_score, tier, estimated_check_size,
                    reasoning_sector_fit, reasoning_relationship_depth,
                    reasoning_halo_value, reasoning_emerging_fit
                ) VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?,
                    ?, ?, ?, ?
                )
            """, (
                row.get("contact_name"),
                row.get("organization"),
                row.get("org_type"),
                row.get("role"),
                row.get("email"),
                row.get("region"),
                row.get("contact_status"),
                row.get("relationship_depth"),
                row.get("is_lp"),
                row.get("lp_confidence"),
                row.get("lp_evidence"),
                row.get("org_type_confirmed"),
                row.get("aum"),
                row.get("aum_source"),
                row.get("has_private_credit_allocation"),
                row.get("has_sustainability_mandate"),
                row.get("has_both"),
                row.get("mandate_evidence"),
                row.get("halo_value"),
                row.get("halo_evidence"),
                row.get("emerging_manager_appetite"),
                row.get("emerging_manager_evidence"),
                row.get("check_size_notes"),
                row.get("overall_enrichment_confidence"),
                row.get("research_notes"),
                row.get("score_sector_fit"),
                row.get("score_relationship_depth"),
                row.get("score_halo_value"),
                row.get("score_emerging_fit"),
                row.get("composite_score"),
                row.get("tier"),
                row.get("estimated_check_size"),
                row.get("reasoning_sector_fit"),
                row.get("reasoning_relationship_depth"),
                row.get("reasoning_halo_value"),
                row.get("reasoning_emerging_fit"),
            ))
            inserted += 1

    conn.commit()
    conn.close()

    print(f"Database updated: {inserted} inserted, {updated} updated")
    print(f"Database saved to {DB_PATH}")


def query_prospects(
    tier=None,
    region=None,
    min_score=None,
    is_lp=None,
    limit=100
):
    """
    Query prospects from the database with optional filters.
    Returns a list of dicts.
    """
    conn = get_connection()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    query = "SELECT * FROM prospects WHERE 1=1"
    params = []

    if tier:
        query += " AND tier = ?"
        params.append(tier)

    if region:
        query += " AND region = ?"
        params.append(region)

    if min_score is not None:
        query += " AND composite_score >= ?"
        params.append(min_score)

    if is_lp is not None:
        query += " AND is_lp = ?"
        params.append(1 if is_lp else 0)

    query += " ORDER BY composite_score DESC"
    query += f" LIMIT {limit}"

    cursor.execute(query, params)
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows


def get_tier_summary():
    """Return a count of prospects per tier."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT tier, COUNT(*) as count
        FROM prospects
        GROUP BY tier
        ORDER BY count DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    return [{"tier": r[0], "count": r[1]} for r in rows]


def get_stats():
    """Return high-level pipeline stats."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM prospects")
    total = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM prospects WHERE is_lp = 1")
    total_lps = cursor.fetchone()[0]

    cursor.execute("SELECT AVG(composite_score) FROM prospects")
    avg_score = cursor.fetchone()[0]

    cursor.execute("SELECT MAX(composite_score) FROM prospects")
    top_score = cursor.fetchone()[0]

    conn.close()
    return {
        "total_prospects": total,
        "confirmed_lps": total_lps,
        "avg_composite_score": round(avg_score, 2) if avg_score else 0,
        "top_composite_score": round(top_score, 2) if top_score else 0,
    }


def main():
    """Initialize the database and load the scored contacts."""
    init_db()
    save_scored_contacts()

    # Print a quick summary
    stats = get_stats()
    print(f"\nDatabase summary:")
    print(f"  Total prospects:    {stats['total_prospects']}")
    print(f"  Confirmed LPs:      {stats['confirmed_lps']}")
    print(f"  Avg composite score: {stats['avg_composite_score']}")
    print(f"  Top composite score: {stats['top_composite_score']}")

    print(f"\nTier breakdown:")
    for row in get_tier_summary():
        print(f"  {row['tier']}: {row['count']}")


if __name__ == "__main__":
    main()