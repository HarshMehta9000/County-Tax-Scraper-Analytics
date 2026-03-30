
import asyncio
import os
import sys
from pathlib import Path

# Add parent directory to path for local execution
parent_dir = Path(__file__).parent.parent
if str(parent_dir) not in sys.path:
    sys.path.insert(0, str(parent_dir))

# Try local imports first (when running from src/)
try:
    from src.scrapers.scraper_parallel import ParallelCountyScraper
    from src.utils.exporter import export_to_csv
    from src.utils.input_loader import load_parcels_from_csv
except ImportError:
    # Fallback for different execution contexts
    try:
        from scrapers.scraper_parallel import ParallelCountyScraper
        from utils.exporter import export_to_csv
        from utils.input_loader import load_parcels_from_csv
    except ImportError:
        # Last resort: add parent to path
        parent_dir = Path(__file__).parent.parent.parent
        if str(parent_dir) not in sys.path:
            sys.path.insert(0, str(parent_dir))
        from src.scrapers.scraper_parallel import ParallelCountyScraper
        from src.utils.exporter import export_to_csv
        from src.utils.input_loader import load_parcels_from_csv

from dotenv import load_dotenv
import re


def parse_row_selection(selection: str, total_rows: int) -> list:
    """
    Parse row selection string into list of row indices.
    
    This function allows flexible row selection for testing specific parcels
    without modifying the input CSV file. Useful for debugging and incremental testing.
    
    Changing the parsing logic here will affect how row selections are interpreted.
    The function converts 1-based row numbers to 0-based indices for Python list access.
    
    Examples:
        "1-10" -> rows 1-10 (indices 0-9)
        "1,5,10" -> rows 1, 5, 10 (indices 0, 4, 9)
        "1-" -> rows 1 to end (indices 0 to total_rows-1)
        "10-20,25,30-" -> rows 10-20, 25, 30 to end
    """
    if not selection:
        return list(range(total_rows))
    
    selected = []
    parts = selection.split(',')
    
    for part in parts:
        part = part.strip()
        if '-' in part:
            start, end = part.split('-', 1)
            start = int(start.strip()) - 1 if start.strip() else 0
            end = int(end.strip()) - 1 if end.strip() else total_rows - 1
            selected.extend(range(start, end + 1))
        else:
            selected.append(int(part.strip()) - 1)
    
    return sorted(set(selected))


async def main():
    """
    Main execution function for parallel scraper.
    
    This function orchestrates the entire scraping process from loading input data
    to exporting results. Changing the flow here affects how all parcels are processed.
    """
    
    # Load environment variables from .env file if present
    # This allows configuration without modifying code
    load_dotenv()
    
    # County name normalization and file mapping
    # Different counties use different naming conventions in files vs configs
    # Changing this mapping will affect which input file and config are loaded
    county = os.environ.get("COUNTY", "brown")
    county_lower = county.lower().replace("_", "")
    
    if county_lower == "lacrosse" or county_lower == "la_crosse":
        county_file = "lacrosse"
        county_config = "lacrosse"
    elif county_lower == "greenlake" or county_lower == "green_lake":
        county_file = "greenlake"  # Input CSV uses "greenlake"
        county_config = "green_lake"  # YAML config uses "green_lake"
    else:
        county_file = county.lower()
        county_config = county.lower()
    
    input_file = f"input/{county_file}_records.csv"
    
    print(f"Parallel Scraper")
    print(f"County: {county}")
    print(f"Input file: {input_file}")
    
    # Load all parcels from CSV file
    # The input file must have columns: County, Parcel Number, Owner Name, Property Address
    all_parcels = load_parcels_from_csv(input_file)
    
    # Row selection for testing specific parcels
    # This allows testing a subset of parcels without modifying the input file
    # Set ROW_SELECTION environment variable or uncomment and modify the line below
    row_selection = os.environ.get("ROW_SELECTION")
    row_selection = "135"  # Uncomment to test specific rows
    
    if row_selection:
        selected_indices = parse_row_selection(row_selection, len(all_parcels))
        parcels = [all_parcels[i] for i in selected_indices if 0 <= i < len(all_parcels)]
        print(f"Row selection: {row_selection} -> {len(parcels)} parcels")
    else:
        parcels = all_parcels
    
    print(f"Total parcels to scrape: {len(parcels)}")
    
    # Parallel processing configuration
    # These settings control how many browser instances run simultaneously
    # Higher concurrency is faster but uses more memory and may trigger rate limiting
    max_concurrent_env = os.environ.get("MAX_CONCURRENT")
    max_concurrent = int(max_concurrent_env) if max_concurrent_env else None
    
    # Batch processing configuration
    # Processing in batches adds delays between batches to avoid overwhelming servers
    # Set to None to process all parcels at once up to max_concurrent limit
    batch_size = os.environ.get("BATCH_SIZE")
    batch_size = int(batch_size) if batch_size else None
    
    # County-specific default settings
    # These defaults are optimized based on each county's blocking behavior and server capacity
    # Brown County requires sequential processing due to aggressive blocking
    # Green Lake uses moderate concurrency to avoid memory issues
    # La Crosse can handle high concurrency
    # Changing these defaults will affect performance and success rates
    county_defaults = {
        "brown": {"max": 1, "batch": 10},  # Sequential only, small batches
        "green_lake": {"max": 3, "batch": 10},  # Moderate concurrency, batched
        "greenlake": {"max": 3, "batch": 10},  # Handle without underscore
        "lacrosse": {"max": 15, "batch": None}  # High concurrency, no batching needed
    }
    
    county_default = county_defaults.get(county_config, county_defaults.get(county.lower(), {"max": 10, "batch": None}))
    
    if max_concurrent is None:
        max_concurrent = county_default["max"]
        print(f"Using county-specific default: {max_concurrent} concurrent")
    else:
        print(f"Max concurrent: {max_concurrent} (from environment)")
    
    if batch_size is None and county_default["batch"]:
        batch_size = county_default["batch"]
        print(f"Using county-specific default batch size: {batch_size}")
    elif batch_size:
        print(f"Batch size: {batch_size} (from environment)")
    else:
        print(f"Batch size: all at once")
    print()
    
    # Browser engine configuration
    # These options are passed to Playwright for browser setup
    # Proxy is useful for Brown County to avoid IP blocking
    # User agent can help avoid detection
    engine_opts = {}
    proxy = os.environ.get("PLAYWRIGHT_PROXY")
    ua = os.environ.get("PLAYWRIGHT_USER_AGENT")
    headless_env = os.environ.get("PLAYWRIGHT_HEADLESS", "true")
    
    if proxy:
        engine_opts["proxy"] = proxy
    if ua:
        engine_opts["user_agent"] = ua
    if headless_env is not None:
        engine_opts["headless"] = headless_env.lower() in ("1", "true", "yes")
    
    # Initialize parallel scraper with county configuration
    # The county_config name must match the YAML file name in config/counties/
    # Changing the county name here will load a different configuration file
    parallel_scraper = ParallelCountyScraper(
        county=county_config,
        max_concurrent=max_concurrent,
        engine_options=engine_opts
    )
    
    # Execute scraping for all parcels
    # This is where the actual parallel processing happens
    # Results include both successful extractions and error records
    results = await parallel_scraper.scrape_all(parcels, batch_size=batch_size)
    
    # Export results to CSV file
    # Output file naming can be customized here
    # Changing the filename format will affect where results are saved
    output_file = f"outputs/output_{county}.csv"
    export_to_csv(results, output_file)
    
    print()
    print(f"Results exported to: {output_file}")
    print(f"Successfully scraped: {len(results)}/{len(parcels)} parcels")
    
    # Display error summary if any failures occurred
    # This helps identify problematic parcels that need attention
    errors = [r for r in results if "error" in r]
    if errors:
        print(f"Errors: {len(errors)}")
        for err in errors[:5]:
            print(f"   - {err.get('parcel_id', 'unknown')}: {err.get('error', 'unknown error')}")


if __name__ == "__main__":
    asyncio.run(main())

