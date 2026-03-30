# Architecture & Design

## Overview

The scraper is built with modularity and scalability in mind. The core principle: main code should rarely change - new counties are added by editing configuration files and one adapter file.

## Architecture Flow

```
┌─────────────────────────────────────────────────────────┐
│                    Input CSV                            │
│         (Parcel IDs, Owner Names, Addresses)            │
└─────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│                  Entry Point                             │
│         main_parallel.py (local execution)             │
│         .actor/main.py (Apify cloud execution)          │
└─────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│            Parallel Scraper Layer                       │
│    (Manages concurrency, retries, batch processing)     │
│                                                          │
│    County-specific limits:                              │
│    - Brown: 1 concurrent (sequential)                   │
│    - Green Lake: 3 concurrent                           │
│    - La Crosse: 10 concurrent                           │
└─────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│         County Scraper (Orchestrator)                    │
│    Coordinates: Search → Extract → Build Record          │
└─────────────────────────────────────────────────────────┘
                           │
        ┌──────────────────┼──────────────────┐
        ▼                  ▼                  ▼
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│   Session    │  │   Search     │  │    Table     │
│   Manager    │  │   Extractor  │  │   Extractor  │
│              │  │              │  │              │
│ - Navigation │  │ - Form fill  │  │ - Tax history│
│ - Pre-nav    │  │ - Submit     │  │ - Parsing    │
│ - Redirects  │  │ - Results    │  │ - Mapping    │
└──────────────┘  └──────────────┘  └──────────────┘
        │                  │                  │
        └──────────────────┼──────────────────┘
                           ▼
┌─────────────────────────────────────────────────────────┐
│         County Adapter (County-Specific Logic)          │
│              ONLY FILE THAT CHANGES FOR NEW COUNTIES     │
│                                                          │
│    - Timeouts (Green Lake: 20s, La Crosse: 12s)        │
│    - Input methods (slow typing, clear-then-fill)       │
│    - Submit behavior (Enter key, click, both)            │
│    - Result waiting (Angular, DataTables, standard)     │
└─────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│         Playwright Engine (Browser Automation)          │
│                                                          │
│    - Browser lifecycle (start, navigate, close)          │
│    - Element interaction (click, fill, type)             │
│    - Proxy configuration (Apify, local)                   │
│    - Error handling (retries, timeouts)                  │
└─────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│              County Websites                             │
│    (Brown, Green Lake, La Crosse)                        │
└─────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│         Data Validation & Matching                      │
│                                                          │
│    - Parcel ID matching (exact/fuzzy)                   │
│    - Owner name similarity scoring                      │
│    - Address validation                                 │
└─────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│              Output CSV                                  │
│    (Canonical format with all tax information)           │
└─────────────────────────────────────────────────────────┘
```

## Module Breakdown

### 1. Entry Points
- **Purpose**: Initialize scraper, load input, run scraping, export results
- **Files**: `src/entry_points/main_parallel.py`, `.actor/main.py`
- **Changes**: Rarely (only for new features)

### 2. Parallel Scraper
- **Purpose**: Manages concurrent browser instances
- **File**: `src/scrapers/scraper_parallel/parallel_scraper.py`
- **Features**: County-specific concurrency limits, retry logic with exponential backoff, batch processing
- **Changes**: Only for performance tuning

### 3. County Scraper
- **Purpose**: Orchestrates the scraping workflow
- **File**: `src/scrapers/scraper_v2/county_scraper.py`
- **Workflow**: Search → Find Confirmed Parcel → Extract Data → Build Record
- **Changes**: Rarely (only for core logic changes)

### 4. Core Modules
- **`base_scraper.py`**: Core logic (parcel matching, tax data extraction, record building)
- **`session_manager.py`**: Browser session management, navigation, pre-navigation steps
- **Changes**: Rarely - this is the stable core

### 5. Extractors
- **`search_extractor.py`**: Handles search form interaction
- **`table_extractor.py`**: Extracts data from HTML tables
- **`field_extractor.py`**: Extracts individual fields (installments, addresses)
- **Changes**: Rarely (only for new extraction methods)

### 6. County Adapter
- **File**: `src/scrapers/scraper_v2/adapters/county_adapter.py`
- **Purpose**: ONLY FILE THAT CHANGES FOR NEW COUNTIES
- **Contains**: County-specific timeouts, input field selectors, submit button logic, result waiting logic
- **Changes**: Every time a new county is added

### 7. Configuration Files
- **Location**: `config/counties/*.yaml`
- **Purpose**: Define selectors, timeouts, column mappings
- **Changes**: Every time a new county is added

### 8. Engine
- **File**: `src/engines/playwright_engine.py`
- **Purpose**: Low-level browser automation
- **Features**: Navigation, element finding, clicking, waiting
- **Changes**: Rarely (only for browser-specific fixes)

## Data Flow

1. **Input**: CSV file loaded with parcel IDs and owner information
2. **Parallel Processing**: Multiple browser instances created (county-specific limits)
3. **Search**: Navigate to county website, fill search form, submit, wait for results
4. **Extract**: Parse results table, navigate to details page if needed, extract tax history
5. **Validate**: Match scraped data against input data using fuzzy matching
6. **Output**: Generate canonical CSV with standardized format

## Key Design Principles

**Modularity**: Each component has a single responsibility. Changes to one component don't affect others.

**Configuration-Driven**: 90% of county-specific behavior is defined in YAML files, not code. This makes it easy to add new counties without modifying core code.

**Separation of Concerns**: County-specific logic is isolated to the adapter file. Core business logic remains stable.

**Error Handling**: Comprehensive retry logic and logging ensure reliability even when websites have issues.

## Adding a New County

When adding a new county, you only need to:
1. Create YAML config file (`config/counties/{county}.yaml`)
2. Add 20-30 lines to `county_adapter.py`
3. Test with 1-2 parcels

The core scraper code, extractors, and engine remain unchanged. This is the power of the modular design.
