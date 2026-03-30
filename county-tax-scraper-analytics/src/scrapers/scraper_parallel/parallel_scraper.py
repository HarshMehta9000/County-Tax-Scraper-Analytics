# Parallel scraper for concurrent parcel processing
# Uses asyncio to scrape multiple parcels simultaneously with county-specific limits

import asyncio
import sys
from pathlib import Path
from typing import List, Dict, Optional

parent_dir = Path(__file__).parent.parent.parent
if str(parent_dir) not in sys.path:
    sys.path.insert(0, str(parent_dir))

try:
    from src.scrapers.scraper_v2 import CountyScraper
    from src.utils.logger import get_logger
except ImportError:
    try:
        from scrapers.scraper_v2 import CountyScraper
        from utils.logger import get_logger
    except ImportError:
        src_dir = Path(__file__).parent.parent.parent
        if str(src_dir) not in sys.path:
            sys.path.insert(0, str(src_dir))
        from src.scrapers.scraper_v2 import CountyScraper
        from src.utils.logger import get_logger


# County-specific settings - adjust these to balance speed vs reliability
# Brown County blocks concurrent requests, so it's sequential only
# Green Lake has memory limits, so moderate concurrency
# La Crosse handles high concurrency well
COUNTY_CONFIG = {
    "brown": {
        "max_concurrent": 1,  # Sequential only - concurrent requests trigger blocking
        "batch_delay": 3.0,    # Delay between parcels to avoid rate limiting
        "retry_attempts": 4,   # More retries needed due to network instability
        "retry_delay": 2.0     # Longer delays for network errors
    },
    "green_lake": {
        "max_concurrent": 3,  # Moderate concurrency to avoid memory issues
        "batch_delay": 2.0,   # Delay between batches
        "retry_attempts": 4,  # Retries for timeout errors
        "retry_delay": 1.0    # Standard retry delay
    },
    "greenlake": {  # Handle county name without underscore
        "max_concurrent": 3,
        "batch_delay": 2.0,
        "retry_attempts": 4,
        "retry_delay": 1.0
    },
    "lacrosse": {
        "max_concurrent": 10,  # High concurrency - server handles it well
        "batch_delay": 0.5,    # Minimal delay needed
        "retry_attempts": 2,   # Fewer retries needed - more stable
        "retry_delay": 0.5     # Quick retry for transient issues
    }
}


class ParallelCountyScraper:
    # Manages concurrent scraping of multiple parcels using asyncio
    # Uses semaphore to limit concurrent browser instances
    # Each parcel gets its own browser context for isolation
    
    def __init__(self, county: str, max_concurrent: int = None, engine_options: dict = None):
        self.county = county.lower()
        self.county_config = COUNTY_CONFIG.get(self.county, {
            "max_concurrent": 10,
            "batch_delay": 1.0,
            "retry_attempts": 2,
            "retry_delay": 0.5
        })
        
        # Use provided max_concurrent or county-specific default
        self.max_concurrent = max_concurrent or self.county_config["max_concurrent"]
        self.batch_delay = self.county_config["batch_delay"]
        self.retry_attempts = self.county_config["retry_attempts"]
        self.retry_delay = self.county_config["retry_delay"]
        
        self.engine_options = engine_options or {}
        self.logger = get_logger(__name__)
        self.semaphore = asyncio.Semaphore(self.max_concurrent)
        self.results = []
        self.errors = []
        
        self.logger.info(f"County: {county} | Max concurrent: {self.max_concurrent} | Batch delay: {self.batch_delay}s")
    
    async def _scrape_single_parcel(self, parcel: Dict, retry_count: int = 0) -> Optional[Dict]:
        # Scrape a single parcel with its own browser context
        # Uses semaphore to limit concurrent instances
        # Includes retry logic with exponential backoff for transient errors
        async with self.semaphore:
            scraper = None
            try:
                scraper = CountyScraper(county=self.county, engine_options=self.engine_options)
                await scraper.start()
                
                record = await scraper.build_canonical_record(parcel)
                
                self.logger.info(f"Scraped {parcel.get('parcel_id', 'unknown')}")
                return record
                
            except Exception as e:
                parcel_id = parcel.get("parcel_id", "unknown")
                error_msg = str(e)
                
                # Check if error is retryable (connection errors, timeouts, etc.)
                is_timeout = "timeout" in error_msg.lower()
                is_retryable = any(keyword in error_msg.lower() for keyword in [
                    "socket_not_connected",
                    "connection",
                    "timeout",
                    "network",
                    "empty_response",
                    "403 forbidden",
                    "page crashed"
                ])
                
                # Timeout errors get extra retry attempt
                max_retries = self.retry_attempts + 1 if is_timeout else self.retry_attempts
                
                # Retry with exponential backoff if error is retryable
                if is_retryable and retry_count < max_retries:
                    wait_time = self.retry_delay * (2 ** retry_count)
                    if is_timeout:
                        wait_time = max(wait_time, 2.0)
                    
                    self.logger.warning(
                        f"Retry {retry_count + 1}/{max_retries} for {parcel_id} "
                        f"after {wait_time:.1f}s (error: {error_msg[:50]}...)"
                    )
                    await asyncio.sleep(wait_time)
                    return await self._scrape_single_parcel(parcel, retry_count + 1)
                
                # Max retries reached or non-retryable error
                self.logger.error(f"Error scraping {parcel_id}: {error_msg}")
                
                return {
                    "parcel_id": parcel_id,
                    "county": parcel.get("county", self.county),
                    "error": error_msg
                }
            finally:
                if scraper:
                    await scraper.close()
    
    async def scrape_batch(self, parcels: List[Dict], batch_size: Optional[int] = None) -> List[Dict]:
        # Process parcels in batches or all at once
        # Batching adds delays between groups to avoid overwhelming servers
        if batch_size:
            all_results = []
            total_batches = (len(parcels) + batch_size - 1) // batch_size
            
            for i in range(0, len(parcels), batch_size):
                batch = parcels[i:i + batch_size]
                batch_num = (i // batch_size) + 1
                
                self.logger.info(f"Processing batch {batch_num}/{total_batches} ({len(batch)} parcels)")
                
                tasks = [self._scrape_single_parcel(parcel) for parcel in batch]
                batch_results = await asyncio.gather(*tasks, return_exceptions=True)
                
                valid_results = [
                    r for r in batch_results 
                    if r is not None and not isinstance(r, Exception)
                ]
                all_results.extend(valid_results)
                
                self.logger.info(f"Batch {batch_num} complete: {len(valid_results)}/{len(batch)} successful")
                
                if i + batch_size < len(parcels):
                    self.logger.info(f"Waiting {self.batch_delay}s before next batch...")
                    await asyncio.sleep(self.batch_delay)
            
            return all_results
        else:
            # Process all parcels concurrently up to max_concurrent limit
            self.logger.info(f"Processing {len(parcels)} parcels concurrently (max {self.max_concurrent} at a time)")
            
            tasks = [self._scrape_single_parcel(parcel) for parcel in parcels]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            valid_results = [
                r for r in results 
                if r is not None and not isinstance(r, Exception)
            ]
            
            return valid_results
    
    async def scrape_all(self, parcels: List[Dict], batch_size: Optional[int] = None) -> List[Dict]:
        # Scrape all parcels with progress tracking
        self.logger.info(f"Starting parallel scrape for {len(parcels)} parcels")
        self.logger.info(f"Max concurrent: {self.max_concurrent}, Batch size: {batch_size or 'all'}")
        
        start_time = asyncio.get_event_loop().time()
        
        results = await self.scrape_batch(parcels, batch_size)
        
        elapsed = asyncio.get_event_loop().time() - start_time
        self.logger.info(f"Scraping complete: {len(results)}/{len(parcels)} successful in {elapsed:.2f}s")
        self.logger.info(f"Average time per parcel: {elapsed/len(parcels):.2f}s")
        
        return results
