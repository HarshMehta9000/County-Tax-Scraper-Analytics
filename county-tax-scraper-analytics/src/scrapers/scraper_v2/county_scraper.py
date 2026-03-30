# Main scraper orchestrator - coordinates all components
# Loads county YAML config and delegates to specialized modules

import yaml
import sys
from pathlib import Path

try:
    from src.engines.playwright_engine import PlaywrightEngine
    from src.validation.match_validator import validate_match
    from src.utils.exceptions import NoResultsFound, MultipleMatchesFound
    from src.utils.logger import get_logger
except ImportError:
    parent_dir = Path(__file__).parent.parent.parent.parent
    if str(parent_dir) not in sys.path:
        sys.path.insert(0, str(parent_dir))
    from src.engines.playwright_engine import PlaywrightEngine
    from src.validation.match_validator import validate_match
    from src.utils.exceptions import NoResultsFound, MultipleMatchesFound
    from src.utils.logger import get_logger

from .core.base_scraper import BaseScraper
from .core.session_manager import SessionManager
from .extractors.search_extractor import SearchExtractor
from .extractors.table_extractor import TableExtractor
from .extractors.field_extractor import FieldExtractor
from .adapters.county_adapter import CountyAdapter


class CountyScraper:
    # Main orchestrator - coordinates all scraper components
    # County-specific logic is delegated to CountyAdapter
    
    def __init__(self, county: str, engine_options: dict = None):
        self.logger = get_logger(self.__class__.__name__)
        
        # Normalize county name for config file lookup
        county_lower = county.lower()
        if county_lower in ["lacrosse", "la_crosse"]:
            county_config = "lacrosse"
        elif county_lower in ["green_lake", "greenlake"]:
            county_config = "green_lake"
        else:
            county_config = county_lower
        
        # Load county YAML config
        import os
        from pathlib import Path
        project_root = Path(__file__).parent.parent.parent.parent
        config_path_abs = project_root / "config" / "counties" / f"{county_config}.yaml"
        
        if config_path_abs.exists():
            config_path = str(config_path_abs)
        else:
            config_path = f"config/counties/{county_config}.yaml"
        
        with open(config_path, "r") as f:
            self.config = yaml.safe_load(f)
        
        # Initialize browser engine
        engine_opts = engine_options or {}
        if "headless" not in engine_opts and "entry" in self.config and "headless" in self.config["entry"]:
            engine_opts["headless"] = self.config["entry"].get("headless")
        
        self.engine = PlaywrightEngine(**engine_opts)
        
        # Initialize all components
        self.session_manager = SessionManager(self.config, self.engine, self.logger)
        self.base_scraper = BaseScraper(self.config, self.engine, self.logger)
        self.county_adapter = CountyAdapter(self.config, self.engine, self.logger)
        self.search_extractor = SearchExtractor(self.config, self.engine, self.logger, self.county_adapter)
        self.search_extractor.set_session_manager(self.session_manager)
        self.table_extractor = TableExtractor(self.config, self.engine, self.logger)
        self.field_extractor = FieldExtractor(self.config, self.engine, self.logger)
    
    async def start(self):
        await self.engine.start()
    
    async def close(self):
        await self.engine.close()
    
    async def build_canonical_record(self, parcel_input: dict):
        # Main workflow: search for parcel, extract tax data, build final record
        # Returns complete record even when no results found
        
        candidates = await self.search_extractor.search_by_parcel_id(parcel_input)
        
        # Handle "No records found" case gracefully
        if not candidates:
            self.logger.info(f"No records found for parcel: {parcel_input.get('parcel_id')}")
            raw_owner = parcel_input.get("owner_name", "") or ""
            if "," in raw_owner:
                parts = raw_owner.split(",", 1)
                last_name = parts[0].strip()
                first_name = parts[1].strip() if len(parts) > 1 else ""
            else:
                last_name = raw_owner.strip()
                first_name = ""
            
            return {
                "County": self.config["county"]["name"],
                "Municipality": "",
                "Parcel ID": parcel_input.get("parcel_id", ""),
                "Owner First Name": first_name,
                "Owner Last Name": last_name,
                "Owner Status": "",
                "Property Address": parcel_input.get("property_address", ""),
                "2025 Tax Amount": 0.0,
                "2025 Tax Status": "No Records Found",
                "2024 Tax Amount": 0.0,
                "2024 Tax Status": "No Records Found",
                "2023 Tax Amount": 0.0,
                "2023 Tax Status": "No Records Found",
                "2022 Tax Amount": 0.0,
                "2022 Tax Status": "No Records Found",
                "2021 Tax Amount": 0.0,
                "2021 Tax Status": "No Records Found",
                "Installment 1 Due Date": "",
                "Installment 1 Amount": 0.0,
                "Installment 2 Due Date": "",
                "Installment 2 Amount": 0.0,
                "Total Amount Due": 0.0,
                "Total Interest": 0.0,
                "Total Penalties": 0.0
            }
        
        confirmed = await self.base_scraper.find_confirmed_parcel(parcel_input, candidates)
        extracted = await self.base_scraper.extract_tax_data(confirmed)
        record = await self.base_scraper.build_canonical_record(parcel_input, confirmed, extracted)
        
        return record
