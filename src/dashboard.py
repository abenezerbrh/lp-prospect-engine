from clean import *
from enrich import *
from score import *
from database import init_db, save_scored_contacts

def scoring(output_path: str | Path, input_path: str | Path) -> None:
    if not os.path.exists(input_path):
        raise FileNotFoundError(
            f"Input file not found: {input_path}\n"
            "Make sure you have run src/enrich.py first."
        )

    df = pd.read_csv(input_path)
    print(f"Scoring {len(df)} contacts across 4 dimensions...")

    df_scored = score_contacts(df)

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    df_scored.to_csv(output_path, index=False)

    print(f"Scored file saved to {output_path}")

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



def enrich_contacts(output_path: str | Path, input_path: str | Path) -> None:
    # Load cleaned contacts
    if not os.path.exists(input_path):
        raise FileNotFoundError(
            f"Input file not found: {input_path}\n"
            "Make sure you have run src/clean.py first."
        )

    df = pd.read_csv(input_path)

    # Load existing enriched file if it exists (for skip logic)
    # Enrichment is at the ORG level — one API call per org, not per contact
    if os.path.exists(output_path):
        df_existing = pd.read_csv(output_path)
        already_enriched_orgs = set(df_existing["Organization"].tolist())
        print(f"Found {len(already_enriched_orgs)} already enriched orgs — skipping them.")
    else:
        df_existing = pd.DataFrame()
        already_enriched_orgs = set()

    # Group contacts by organization — this is the deduplication step
    orgs_to_enrich = df[~df["Organization"].isin(already_enriched_orgs)]
    org_groups = orgs_to_enrich.groupby("Organization")
    total_orgs = len(org_groups)

    if total_orgs == 0:
        print("All organizations are already enriched. Nothing to do.")
        return

    print(f"Enriching {total_orgs} organizations using {MODEL}...")
    print(f"Contacts sharing an org will reuse the same enrichment data.\n")

    enriched_rows = []
    failed_orgs = []

    for i, (org_name, group) in enumerate(org_groups):
        org_type = group["Org Type"].iloc[0] if "Org Type" in group.columns else "Unknown"
        contacts = group[["Contact Name", "Role"]].to_dict("records")

        print(f"[{i + 1}/{total_orgs}] {org_name} ({len(contacts)} contact(s))...")

        try:
            enrichment = enrich_org(org_name, org_type, contacts)

            # Apply the same enrichment to every contact at this org
            for _, row in group.iterrows():
                merged = row.to_dict()
                merged.update(enrichment)
                enriched_rows.append(merged)

            is_lp = enrichment.get("is_lp", "?")
            aum = enrichment.get("aum", "Unknown")
            confidence = enrichment.get("overall_enrichment_confidence", "?")
            print(f"  LP: {is_lp} | AUM: {aum} | Confidence: {confidence}")

        except Exception as e:
            print(f"  ERROR: {e}")
            failed_orgs.append(org_name)

            for _, row in group.iterrows():
                merged = row.to_dict()
                merged.update(empty_enrichment(org_type, str(e)))
                enriched_rows.append(merged)

        # Small delay to avoid rate limiting
        time.sleep(0.5)

    # Combine with any previously enriched rows
    df_newly_enriched = pd.DataFrame(enriched_rows)

    if not df_existing.empty:
        df_final = pd.concat([df_existing, df_newly_enriched], ignore_index=True)
    else:
        df_final = df_newly_enriched

    # Save output
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    df_final.to_csv(output_path, index=False)

    # Cost summary
    total_cost = calculate_cost(total_input_tokens, total_output_tokens)

    print(f"\nEnrichment complete.")
    print(f"Saved to {output_path}")
    print(f"\nAPI Usage Summary:")
    print(f"  Orgs enriched:  {total_orgs}")
    print(f"  Input tokens:   {total_input_tokens:,}")
    print(f"  Output tokens:  {total_output_tokens:,}")
    print(f"  Estimated cost: ${total_cost:.4f}")

    if failed_orgs:
        print(f"\nFailed orgs ({len(failed_orgs)}): {failed_orgs}")

    # Preview
    preview_cols = [
        "Contact Name", "Organization", "is_lp",
        "aum", "has_both", "halo_value", "overall_enrichment_confidence"
    ]
    available = [c for c in preview_cols if c in df_final.columns]
    print(f"\nSample enriched contacts:")
    print(df_final[available].head(10).to_string(index=False))


def file_pipeline(input_path: str | Path) -> None:
    """
    Full pipeline to process contacts from raw CSV to scored prospects.
    """
    input_path = Path(input_path)
    clean_path = Path("data/processed/contacts_clean.csv")
    enriched_path = Path("data/processed/contacts_enriched.csv")
    scored_path = Path("data/processed/contacts_scored.csv")

    # CLEANING
    raw_df = load_contacts(input_path)
    clean_df = clean_contacts(raw_df)
    save_cleaned_contacts(clean_df, clean_path)

    # ENRICHMENT
    cost = enrich_contacts(output_path=enriched_path, input_path=clean_path)

    # SCORING
    scoring(output_path=scored_path, input_path=enriched_path)

    #Save to database
    init_db()
    save_scored_contacts(str(scored_path))

    return cost or 0.0


if __name__ == "__main__":
    file_pipeline("data/raw/challenge_contacts.csv")
    scored_path = Path("data/processed/contacts_scored.csv")
    
    save_scored_contacts(str(scored_path))