# County Tax Scraper + Analytics

Web scraper that extracts property tax records from Wisconsin county government websites, paired with an analytics module that surfaces the highest taxpayers, delinquency risk patterns, and municipality-level tax burden comparisons.

Built with Playwright for browser automation, YAML-driven county configs for scalability, and parallel processing for throughput. Currently covers **Brown, Green Lake, La Crosse, and Sheboygan** counties (~425 property records with tax data from 2021–2025).

---

## How This Project Came Together

The core problem: county tax data in Wisconsin is locked inside vendor-specific web portals (Tyler, Catalis, Transcendent) with no API access. Each county runs a different vendor, with different page structures, different form behaviors, and different rate-limiting policies.

The engineering challenge was building a scraper that's config-driven — add a new county by writing a YAML file, not by writing new code. The `county_adapter` is the only file that carries county-specific logic (timeouts, input methods, submit behavior). Everything else is generic.

After the scraper was working reliably, I added an analytics layer to actually answer questions about the data: who pays the most taxes, which municipalities have the highest burden, and which parcels are at risk of delinquency.

---

## Why This Matters — Property Tax in the US

Property taxes are the single largest source of local government revenue in the United States, accounting for about 29% of all state and local tax collections and 70% of local-only tax revenue. A few facts that frame why this data is worth scraping:

- **New Jersey has the highest effective property tax rate nationally at 2.23%**, with a median annual bill of ~$9,500. Illinois (2.07%) and Connecticut (1.92%) follow. Hawaii is the lowest at 0.27%.
- **Wisconsin ranks 8th nationally** for property tax competitiveness according to the Tax Foundation, with a statewide effective rate of ~1.25% and median payment of $3,680/year.
- **Dane County (Madison) has the highest property taxes in Wisconsin** — median annual payment of ~$6,494, nearly double the state median. Tax levies there grew 5.7% in 2024 alone, outpacing the statewide 4.2% growth, partly driven by three voter-approved referendums.
- **The national median property tax bill hit $4,271 in 2025**, representing 4% growth year-over-year. For the first time, all 50 states now exceed $1,000 in average annual property taxes.
- **The SALT deduction cap was raised to $40,000 in 2025** (up from $10,000), creating a temporary five-year window for high-tax-state homeowners to maximize federal deductions.

### Why Not Dane County? Why Not the Entire US?

This scraper currently covers 4 Wisconsin counties because each county runs a different web vendor (Tyler, Catalis, Transcendent) with completely different frontend implementations. The config-driven architecture is designed to scale — adding a new county means writing a YAML config, not new scraper code.

**Dane County** specifically uses a different portal infrastructure than the four counties currently supported. It's on the roadmap — the config generator tool can bootstrap a new county config in minutes once the vendor's selectors are mapped.

**Scaling nationally** is technically feasible with this architecture (there are ~3,143 counties in the US), but the bottleneck is vendor diversity — there are dozens of tax portal vendors across states, each requiring a new adapter. The YAML-driven approach was built with exactly this scaling challenge in mind.

---

## Analytics Reports

Run all five reports with one command:

```bash
python analytics/tax_analytics.py
```

### 1. Highest Tax-Paying Individuals
Ranks non-entity owners by 2025 tax bill. Example finding: a single property owner in Brown County (Green Bay) carries a $12.2K annual tax bill.

### 2. Highest Tax-Paying Entities
Ranks trusts, LLCs, corporations, and organizations. Top finding: **Bays Tundra Hospitality Corp** in Green Bay carries a **$329,493** tax bill on a single parcel (Lambeau Field area).

### 3. Tax Burden by Municipality
Aggregates average, median, and total tax per municipality. Reveals that Green Bay's average tax per parcel ($5,706) is 24x higher than Green Lake township ($240) — driven by commercial properties.

### 4. Delinquency Risk Profiler
Flags parcels with multi-year unpaid patterns:
- **CRITICAL** — 2+ years delinquent
- **HIGH** — current year delinquent + historical unpaid
- **MODERATE** — current year delinquent only

Found 4 CRITICAL parcels and 294 MODERATE across the dataset.

### 5. Year-over-Year Tax Change
Computes tax change between years for parcels with data in multiple periods. Flags the biggest increases and decreases.

```bash
# Filter to a single county
python analytics/tax_analytics.py --county brown

# Show top 20 results
python analytics/tax_analytics.py --top 20
```

Analytics CSVs are saved to `analytics/`.

---

## Scraper Architecture

```
Input CSV (Parcel IDs, Owner Names)
         │
         ▼
  ┌──────────────────┐
  │   Entry Point    │   Loads config, input CSV, starts workers
  └────────┬─────────┘
           ▼
  ┌──────────────────┐
  │ Parallel Scraper │   Manages concurrency, retries, batching
  │                  │   Brown: 1 concurrent (IP blocking)
  │                  │   Green Lake: 3 concurrent
  │                  │   La Crosse: 10 concurrent
  └────────┬─────────┘
           ▼
  ┌──────────────────┐
  │ County Scraper   │   Search → Extract → Build Record
  └────────┬─────────┘
           │
     ┌─────┼─────┐
     ▼     ▼     ▼
  Session  Search  Table
  Manager  Extract Extract
           │
           ▼
  ┌──────────────────┐
  │ County Adapter   │   ONLY file that changes per county
  │                  │   (timeouts, input methods, submit behavior)
  └────────┬─────────┘
           ▼
  ┌──────────────────┐
  │ Playwright       │   Browser lifecycle, element interaction
  └────────┬─────────┘
           ▼
  County Tax Websites → Validation → Output CSV
```

---

## Repo Structure

```
county-tax-scraper-analytics/
├── src/                          # Scraper codebase
│   ├── entry_points/             # Pipeline entry points
│   ├── engines/                  # Playwright browser engine
│   ├── scrapers/
│   │   ├── scraper_parallel/     # Parallel processing layer
│   │   └── scraper_v2/           # Main scraper (modular)
│   │       ├── core/             # Base scraper, session manager
│   │       ├── adapters/         # County-specific logic
│   │       └── extractors/       # Search, table, field extractors
│   ├── utils/                    # Logger, parsers, exporter
│   └── validation/               # Parcel/owner matching
├── config/
│   └── counties/                 # YAML configs per county
│       ├── brown.yaml
│       ├── green_lake.yaml
│       ├── lacrosse.yaml
│       └── sheboygan.yaml
├── config_generator/             # Auto-generate YAML configs
│   ├── core/                     # Browser analyzer
│   ├── collectors/               # Selector collection
│   ├── processors/               # Gemini AI cleaning, YAML gen
│   └── guides/                   # Interactive setup guide
├── analytics/                    # Tax analytics module
│   └── tax_analytics.py          # 5 analytical reports
├── input/                        # Input CSVs (parcel records)
├── outputs/                      # Scraped tax data CSVs
├── docs/
│   └── ARCHITECTURE.md
├── tests/
├── requirements.txt
├── .gitignore
└── README.md
```

---

## Quick Start

### Scraper

```bash
# Setup
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
playwright install chromium

# Run scraper for a county
COUNTY=brown python src/entry_points/main_parallel.py

# Test with specific rows
ROW_SELECTION="1-10" COUNTY=brown python src/entry_points/main_parallel.py
```

### Analytics

```bash
# Run all 5 reports on scraped data
python analytics/tax_analytics.py

# Filter by county, adjust top N
python analytics/tax_analytics.py --county lacrosse --top 20
```

---

## Adding a New County

### Option 1: Config Generator (recommended)

```bash
python config_generator/main.py \
  --county sheboygan \
  --url "https://county-website.com" \
  --vendor gcs \
  --mode paste
```

Follow the prompts to paste CSS selectors from browser DevTools. The tool uses Gemini AI to clean and normalize selectors, then generates a production-ready YAML config.

### Option 2: Manual YAML

Create `config/counties/{county_name}.yaml` following the structure of existing configs. Each YAML defines: URL, search selectors, table selectors, timeouts, and submit behavior.

---

## Output Format

The scraper produces CSVs with these columns:

| Column | Description |
|--------|-------------|
| County, Municipality, Parcel ID | Location identifiers |
| Owner First Name, Owner Last Name | Property owner |
| Property Address | Physical address |
| 2021–2025 Tax Amount | Annual tax bills |
| 2021–2025 Tax Status | Paid, Due, Delinquent, etc. |
| Installment dates and amounts | Payment schedule |
| Total Amount Due, Interest, Penalties | Outstanding balance |

---

## County-Specific Notes

| County | Vendor | Concurrency | Notes |
|--------|--------|-------------|-------|
| Brown | Tyler | 1 (sequential) | Aggressive IP blocking — must run single-threaded |
| Green Lake | Transcendent | 3 | Angular-based frontend, needs longer waits |
| La Crosse | Catalis | 10 | Handles high concurrency well |
| Sheboygan | Tyler | 1 | Config available, similar to Brown |

---

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `COUNTY` | Yes | County name (e.g., `brown`, `green_lake`) |
| `MAX_CONCURRENT` | No | Override concurrent browser instances |
| `BATCH_SIZE` | No | Process parcels in batches |
| `ROW_SELECTION` | No | Specific rows (e.g., `"1-10"`, `"1,5,10"`) |
| `GEMINI_API_KEY` | No | For config generator AI selector cleaning |

---

## Tools

| Tool | Purpose |
|------|---------|
| Playwright | Headless browser automation |
| pandas | CSV handling and analytics |
| PyYAML | County configuration parsing |
| Google Generative AI | Config generator selector cleaning |
| pytest | Test suite |

---

## License

MIT
