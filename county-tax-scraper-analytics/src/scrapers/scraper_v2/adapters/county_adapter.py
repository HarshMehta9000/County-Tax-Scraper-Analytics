# County-specific adapter - handles all county variations
# When adding new county, most changes go here

import asyncio
import re


class CountyAdapter:
    # County-specific adaptations and behaviors
    # Handles timing, input methods, submit behaviors, result detection
    
    def __init__(self, config: dict, engine, logger):
        self.config = config
        self.engine = engine
        self.logger = logger
        self.county_name = config.get("county", {}).get("name", "")
        
        # Get timeouts from config
        self.timeouts = {
            "input_selector": config.get("timeouts", {}).get("input_selector", 8000),
            "submit_selector": config.get("timeouts", {}).get("submit_selector", 5000),
            "results": config.get("timeouts", {}).get("results", 8000),
            "table": config.get("timeouts", {}).get("table", 6000),
        }
        
        self._apply_county_timeouts()
    
    def _apply_county_timeouts(self):
        # Apply county-specific timeout adjustments
        if self.county_name == "green_lake":
            # Green Lake uses Angular SPA - needs longer waits
            self.timeouts["input_selector"] = 20000
            self.timeouts["results"] = 15000
            self.timeouts["table"] = 8000
        elif self.county_name == "lacrosse":
            # La Crosse uses Kendo UI DataTables - needs time to initialize
            self.timeouts["results"] = 12000
        elif self.county_name == "brown":
            # Brown County tables load quickly
            self.timeouts["table"] = 4000
    
    async def find_input_selector(self, search_cfg: dict):
        # Find input selector with county-specific retry logic
        selectors = search_cfg["inputs"]["parcel_id"]["selectors"]
        
        if self.county_name == "green_lake":
            # Angular SPA - may need retry
            selector = await self.engine.find_first_existing_selector(selectors, timeout=self.timeouts["input_selector"])
            if not selector:
                await asyncio.sleep(1.5)
                selector = await self.engine.find_first_existing_selector(selectors, timeout=self.timeouts["input_selector"])
            return selector
        
        return await self.engine.find_first_existing_selector(selectors, timeout=self.timeouts["input_selector"])
    
    async def fill_parcel_input(self, input_selector: str, parcel_id: str):
        # Fill parcel input - county-specific handling
        input_config = self.config.get("search", {}).get("input_handling", {})
        method = input_config.get("method", "fill")
        
        # County-specific defaults
        if not input_config and self.county_name == "lacrosse":
            method = "clear_then_fill"
        
        if method == "clear_then_fill":
            # La Crosse specific - clear field then type slowly
            await self.engine.page.locator(input_selector).first.click(click_count=3)
            await self.engine.page.keyboard.press("Backspace")
            await asyncio.sleep(0.2)
            clean_id = re.sub(r"[^0-9]", "", str(parcel_id))
            await self.engine.type_slowly(input_selector, clean_id, delay=30)
            await self.engine.page.keyboard.press("Tab")
        elif method == "type_slowly":
            clean_id = re.sub(r"[^0-9]", "", str(parcel_id))
            await self.engine.type_slowly(input_selector, clean_id, delay=input_config.get("type_delay", 30))
        else:
            # Standard fill
            await self.engine.fill(input_selector, str(parcel_id))
    
    async def find_submit_selector(self, search_cfg: dict):
        # Find submit button selector
        return await self.engine.find_first_existing_selector(
            search_cfg["submit"]["selectors"],
            timeout=self.timeouts["submit_selector"]
        )
    
    async def submit_search(self, submit_selector: str):
        # Submit search - county-specific handling
        submit_config = self.config.get("search", {}).get("submit_handling", {})
        method = submit_config.get("method", "both")
        
        if method == "enter_key":
            await self.engine.page.keyboard.press("Enter")
        elif method == "both":
            await self.engine.page.keyboard.press("Enter")
            await asyncio.sleep(0.3)
            try:
                await self.engine.click(submit_selector, timeout=2000)
            except:
                pass
        else:
            await self.engine.click(submit_selector)
    
    async def wait_for_results(self):
        # Wait for results - county-specific timing
        if self.county_name == "lacrosse":
            # La Crosse uses kt-datatable - wait for correct selector
            try:
                await self.engine.page.wait_for_selector("tbody.kt-datatable__body tr.kt-datatable__row", timeout=20000)
            except:
                try:
                    await self.engine.page.wait_for_selector("tbody.kt-datatable__body", timeout=10000)
                except:
                    await asyncio.sleep(5)
        elif self.county_name == "green_lake":
            # Green Lake is Angular - may need longer wait
            await asyncio.sleep(1.5)
    
    async def find_results_selector(self, search_cfg: dict):
        # Find results row selector
        return await self.engine.find_first_existing_selector(
            search_cfg["results"]["row_selector"]["selectors"],
            timeout=self.timeouts["results"]
        )
