# LP Prospect Enrichment & Scoring Engine
**PaceZero Capital Partners — AI Developer Challenge**

A pipeline that ingests a CSV of LP prospects, enriches each organisation using AI-powered web research, scores them across four dimensions, and presents the results in a filterable dashboard.

---

## What it does

1. **Cleans** the raw contact CSV — standardises columns, handles missing values
2. **Enriches** each organisation using OpenAI GPT-4o Search Preview — researches LP status, AUM, mandate alignment, halo value, and emerging manager appetite
3. **Scores** each contact across four weighted dimensions into a composite score out of 10
4. **Persists** all results to a local SQLite database
5. **Visualises** the scored pipeline in a Flask dashboard with filters, sorting, and per-contact detail panels

---

## Requirements

- Python 3.10+
- An OpenAI API key with billing enabled

---

## Setup

**1. Clone the repo**
```bash
git clone https://github.com/abenezerbrh/lp-prospect-engine.git
cd lp-prospect-engine
```

**2. Create and activate a virtual environment**
```bash
python -m venv venv

# Windows
venv\Scripts\activate

# Mac / Linux
source venv/bin/activate
```

**3. Install dependencies**
```bash
pip install -r requirements.txt
```

**4. Add your OpenAI API key**

Create a `.env` file in the project root:
```
OPENAI_API_KEY=sk-your-key-here
```

---

## Dependencies

```
pandas
openai
python-dotenv
flask
openpyxl
```

Install all at once:
```bash
pip install pandas openai python-dotenv flask openpyxl
```

---

## How to run

### Option 1 — Full pipeline from the command line

Runs all four stages in order: clean → enrich → score → save to database.

```bash
python src/dashboard.py
```

This reads from `data/raw/challenge_contacts.csv` and saves results to `data/processed/` and `db/prospects.db`.

### Option 2 — Run each stage individually

```bash
python src/clean.py
python src/enrich.py
python src/score.py
python src/database.py
```

### Option 3 — Launch the dashboard

```bash
python src/app.py
```

Open `http://localhost:5000` in your browser.

From the dashboard you can also upload a new CSV or Excel file directly — the pipeline will run automatically and the table will refresh when it finishes.

### Make sure to delete all csv files before uploading a new file via the dashboard. If implementing option 1 or 2, add the raw csv file in data/raw/ directory. 
---

## Project structure

```
lp-prospect-engine/
├── src/
│   ├── clean.py          # Stage 1 — data cleaning
│   ├── enrich.py         # Stage 2 — AI enrichment
│   ├── score.py          # Stage 3 — 4-dimension scoring
│   ├── database.py       # Stage 4 — SQLite persistence
│   ├── dashboard.py      # Pipeline entry point
│   └── app.py            # Flask web server
├── templates/
│   └── dashboard.html    # Frontend dashboard
├── data/
│   ├── raw/              # Input CSV files go here
│   └── processed/        # Pipeline outputs
├── db/
│   └── prospects.db      # SQLite database (auto-created)
├── .env                  # Your API key (never commit this)
├── .gitignore
└── requirements.txt
```

---

## Scoring dimensions

| Dimension | Weight | Signal |
|---|---|---|
| Sector & Mandate Fit | 35% | Is this org an LP? Do they allocate to private credit and/or sustainability funds? |
| Relationship Depth | 30% | Pre-computed CRM score — used directly from the input CSV |
| Halo & Strategic Value | 20% | Would winning this LP send a strong signal to other LPs? |
| Emerging Manager Fit | 15% | Does this LP back Fund I / Fund II managers? |

**Tier classification:**

| Score | Tier |
|---|---|
| >= 8.0 | PRIORITY CLOSE |
| >= 6.5 | STRONG FIT |
| >= 5.0 | MODERATE FIT |
| < 5.0 | WEAK FIT |

---

## Cost

Enrichment uses OpenAI GPT-4o Search Preview with web search enabled.

| Batch size | Estimated cost |
|---|---|
| 100 contacts | ~$0.30 – $0.50 |
| 1,000 contacts | ~$3 – $5 |

Costs are tracked and printed at the end of each enrichment run. Re-running the pipeline skips already-enriched organisations so you only pay for new contacts.

---

## Notes

- The `.env` file, `venv/`, `db/`, and `data/processed/` are all listed in `.gitignore` and will not be committed to Git
- If the pipeline is interrupted, re-running it will pick up from where it left off — already-enriched organisations are skipped automatically
- AUM data is looked up by organisation name. For HNWI contacts, the individual's name is used instead