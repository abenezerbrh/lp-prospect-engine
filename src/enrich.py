import os
import json
import time
import pandas as pd
from openai import OpenAI
from dotenv import load_dotenv

# Load API key from .env
load_dotenv()

# Paths
INPUT_PATH = "data/processed/contacts_clean.csv"
OUTPUT_PATH = "data/processed/contacts_enriched.csv"

# Model
MODEL = "gpt-4o-search-preview"

# Pricing per 1M tokens (as of 2025)
COST_PER_1M_INPUT = 2.50
COST_PER_1M_OUTPUT = 10.00

# Initialize OpenAI client
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Track total token usage across the run
total_input_tokens = 0
total_output_tokens = 0


def build_prompt(org_name, org_type, contacts):
    """
    Build a PaceZero-specific enrichment prompt for an organization.
    contacts is a list of dicts with Contact Name and Role.
    """
    contact_list = "\n".join(
        f"  - {c['Contact Name']} ({c['Role']})" for c in contacts
    )

    return f"""
You are a research analyst helping PaceZero Capital Partners — a sustainability-focused private
credit firm fundraising for Fund II — evaluate LP prospects.

Your job is to research the following organization and return structured enrichment data that will
be used to score them as a potential LP (limited partner).

Organization: {org_name}
Org Type (from CRM): {org_type}
Contacts at this org:
{contact_list}

CRITICAL DISTINCTION — LP vs GP vs Service Provider:
- An LP is an entity that allocates capital INTO funds managed by external GPs. Examples: pension
  funds, endowments, foundations, family offices, funds of funds.
- A GP is an entity that manages funds and deploys capital directly. Examples: private equity firms,
  venture capital firms, credit funds, asset managers that run their own funds.
- A service provider is an entity that brokers, advises, or provides services but does not allocate
  capital into funds. Examples: placement agents, investment banks, real estate brokers, consultants.
- Some organizations do BOTH (e.g., a family office that manages internal vehicles AND allocates
  to external managers). If there is evidence of external fund allocations, treat them as an LP.
- Foundations, Endowments, and Pensions almost always allocate to external managers even if their
  public profile emphasizes charitable mission. Research their INVESTMENT OFFICE activity, not
  their programs.

AUM RESEARCH GUIDANCE:
- Use the ORGANIZATION name as your primary search target for AUM, not the individual contact name.
- Exception: if Org Type is HNWI, use the individual contact's name to estimate personal wealth.
- For well-known institutions (endowments, pensions, foundations), AUM is usually publicly reported.
  Search for their investment office, annual report, or regulatory filings.

Research and return the following fields. Be honest about uncertainty — use "Unknown" rather
than guessing.

Return ONLY a valid JSON object with no extra text, preamble, or markdown fences.

{{
  "is_lp": true or false,
  "lp_confidence": "High", "Medium", or "Low",
  "lp_evidence": "1-2 sentences of specific evidence for why this is or is not an LP",

  "org_type_confirmed": "Corrected org type if CRM label seems wrong, otherwise repeat the CRM value",
  "aum": "Estimated AUM e.g. $2B, $500M, or Unknown",
  "aum_source": "Where you found the AUM figure, or Unknown",

  "has_private_credit_allocation": true, false, or null,
  "has_sustainability_mandate": true, false, or null,
  "has_both": true or false,
  "mandate_evidence": "1-2 sentences describing their investment mandate and any credit or sustainability focus",

  "halo_value": "High", "Medium", or "Low",
  "halo_evidence": "1-2 sentences on brand recognition, reputation, or strategic value to PaceZero",

  "emerging_manager_appetite": "High", "Medium", "Low", or "Unknown",
  "emerging_manager_evidence": "1-2 sentences on any known emerging manager programs or first-time fund commitments",

  "check_size_notes": "Any notes on typical commitment sizes you found, or Unknown",

  "overall_enrichment_confidence": "High", "Medium", or "Low",
  "research_notes": "Any important caveats, flags, or context the scoring system should know"
}}
"""

def enrich_org(org_name, org_type, contacts):
    """Call OpenAI to enrich a single organization. Returns enrichment dict."""
    global total_input_tokens, total_output_tokens

    prompt = build_prompt(org_name, org_type, contacts)

    response = client.chat.completions.create(
    model=MODEL,
    messages=[{"role": "user", "content": prompt}],
    web_search_options={},
)

    # Track tokens
    usage = response.usage
    total_input_tokens += usage.prompt_tokens
    total_output_tokens += usage.completion_tokens

    # Parse the JSON response
    raw = response.choices[0].message.content.strip()

    # Strip markdown code fences if present
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip()

    return json.loads(raw)


def calculate_cost(input_tokens, output_tokens):
    """Calculate estimated API cost in USD."""
    input_cost = (input_tokens / 1_000_000) * COST_PER_1M_INPUT
    output_cost = (output_tokens / 1_000_000) * COST_PER_1M_OUTPUT
    return input_cost + output_cost


def empty_enrichment(org_type, error_msg):
    """Return a blank enrichment record when an API call fails."""
    return {
        "is_lp": None,
        "lp_confidence": "Low",
        "lp_evidence": "Enrichment failed",
        "org_type_confirmed": org_type,
        "aum": "Unknown",
        "aum_source": "Unknown",
        "has_private_credit_allocation": None,
        "has_sustainability_mandate": None,
        "has_both": False,
        "mandate_evidence": "Enrichment failed",
        "halo_value": "Low",
        "halo_evidence": "Enrichment failed",
        "emerging_manager_appetite": "Unknown",
        "emerging_manager_evidence": "Enrichment failed",
        "check_size_notes": "Unknown",
        "overall_enrichment_confidence": "Low",
        "research_notes": f"Enrichment failed: {error_msg}",
    }


def main():
    # Load cleaned contacts
    if not os.path.exists(INPUT_PATH):
        raise FileNotFoundError(
            f"Input file not found: {INPUT_PATH}\n"
            "Make sure you have run src/clean.py first."
        )

    df = pd.read_csv(INPUT_PATH)

    # Load existing enriched file if it exists (for skip logic)
    # Enrichment is at the ORG level — one API call per org, not per contact
    if os.path.exists(OUTPUT_PATH):
        df_existing = pd.read_csv(OUTPUT_PATH)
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
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    df_final.to_csv(OUTPUT_PATH, index=False)

    # Cost summary
    total_cost = calculate_cost(total_input_tokens, total_output_tokens)

    print(f"\nEnrichment complete.")
    print(f"Saved to {OUTPUT_PATH}")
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
    return total_cost



if __name__ == "__main__":
    main()