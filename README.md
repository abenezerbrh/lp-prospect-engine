# lp-prospect-engine

- clean.py: ingests and normalises challenge_contacts.csv
- enrich.py: org-level enrichment via OpenAI GPT-4o mini with
  PaceZero-specific prompt (LP vs GP distinction, mandate alignment,
  halo value, emerging manager signals)
- score.py: 4-dimension weighted scoring (sector fit 35%, relationship
  depth 30%, halo value 20%, emerging manager fit 15%) with per-dimension
  reasoning and check size estimation
- database.py: SQLite persistence with upsert logic and query helpers
- app.py + dashboard.html: Flask dashboard with filters, sortable table,
  and slide-in detail panel per prospect

Enrichment deduplicates at org level to minimise API calls.
Skip logic prevents re-enriching contacts on subsequent runs.
Cost tracking included — 94 orgs enriched for $0.025.