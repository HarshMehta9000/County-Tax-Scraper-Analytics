# Search form interaction and result extraction
# Handles search workflow: navigate, fill form, submit, extract candidates

import re
import time
import asyncio
from pathlib import Path
from src.utils.exceptions import NoResultsFound, SearchTimeout


class SearchExtractor:
    # Handles search form interaction and result extraction
    # Delegates county-specific behaviors to CountyAdapter
    
    def __init__(self, config: dict, engine, logger, county_adapter):
        self.config = config
        self.engine = engine
        self.logger = logger
        self.county_adapter = county_adapter
        self.session_manager = None
    
    def set_session_manager(self, session_manager):
        self.session_manager = session_manager
    
    async def search_by_parcel_id(self, parcel_input: dict):
        # Search for parcel by ID - unified flow for all counties
        search_cfg = self.config["search"]
        start_time = time.time()
        self.logger.info(f"Starting search for parcel_id={parcel_input.get('parcel_id')}")
        
        county_name = self.config.get("county", {}).get("name", "")
        
        await self.session_manager.navigate_to_search_page()
        
        input_selector = await self.county_adapter.find_input_selector(search_cfg)
        
        # Check for login redirect
        current_url = self.engine.page.url
        if "Login" in current_url or "/Account/Login" in current_url:
            self.logger.warning(f"Still on login page: {current_url}, retrying...")
            await self.session_manager.navigate_to_search_page()
            input_selector = await self.county_adapter.find_input_selector(search_cfg)
        
        if not input_selector:
            self.logger.info("Input not found, retrying navigation...")
            await asyncio.sleep(0.5)
            await self.session_manager.navigate_to_search_page()
            input_selector = await self.county_adapter.find_input_selector(search_cfg)
        
        if not input_selector:
            try:
                Path("screenshots").mkdir(parents=True, exist_ok=True)
                screenshot_path = f"screenshots/{parcel_input.get('parcel_id')}_no_input.png"
                await self.engine.page.screenshot(path=screenshot_path)
                html = await self.engine.page.content()
                Path(f"screenshots/{parcel_input.get('parcel_id')}_no_input.html").write_text(html)
                self.logger.warning(f"Parcel input not found; saved screenshot {screenshot_path}")
            except Exception as e:
                self.logger.warning(f"Could not save debug artifacts: {e}")
            raise NoResultsFound("Parcel ID input not found on page")

        self.logger.info(f"Using parcel input selector: {input_selector}")
        
        submit_selector = await self.county_adapter.find_submit_selector(search_cfg)
        if not submit_selector:
            raise NoResultsFound("Submit button not found")

        self.logger.info(f"Found submit selector: {submit_selector}")

        await self.county_adapter.fill_parcel_input(input_selector, parcel_input["parcel_id"])
        await self.county_adapter.submit_search(submit_selector)
        self.logger.info("Submitted search form")

        await self.county_adapter.wait_for_results()
        
        row_selector = await self.county_adapter.find_results_selector(search_cfg)
        
        # Check for "No records found" message
        if county_name == "lacrosse":
            if not row_selector:
                no_results_selector = await self.engine.find_first_existing_selector(
                    ["span.kt-datatable--error:has-text('No records found')",
                     "tbody.kt-datatable__body span.kt-datatable--error",
                     "td.dataTables_empty", 
                     "div:has-text('No records found')", 
                     "span:has-text('No records found')", 
                     "div:has-text('No results')",
                     "div:has-text('No data')", 
                     "td:has-text('No data')"],
                    timeout=2000
                )
                if no_results_selector:
                    self.logger.info("Detected 'No records found' message")
                    return []
        else:
            try:
                await self.engine.page.wait_for_response(
                    lambda r: r.status == 200, timeout=3000
                )
            except:
                pass
        
        if not row_selector:
            no_results_selector = await self.engine.find_first_existing_selector(
                ["span.kt-datatable--error:has-text('No records found')",
                 "tbody.kt-datatable__body span.kt-datatable--error",
                 "td.dataTables_empty", 
                 "div:has-text('No records found')", 
                 "span:has-text('No records found')", 
                 "div:has-text('No results')",
                 "div:has-text('No data')", 
                 "td:has-text('No data')"],
                timeout=2000
            )
            if no_results_selector:
                self.logger.info("Detected 'No records found' message")
                return []
        
        if not row_selector:
            try:
                Path("screenshots").mkdir(parents=True, exist_ok=True)
                screenshot_path = f"screenshots/{parcel_input.get('parcel_id')}_no_results.png"
                await self.engine.page.screenshot(path=screenshot_path)
                html = await self.engine.page.content()
                Path(f"screenshots/{parcel_input.get('parcel_id')}_no_results.html").write_text(html)
                self.logger.warning(f"Results not found; saved screenshot {screenshot_path}")
            except Exception as e:
                self.logger.warning(f"Could not save debug artifacts: {e}")
            raise SearchTimeout("Results did not appear")
        
        self.logger.info(f"Using results row selector: {row_selector}")
        rows = await self.engine.find_elements(row_selector)
        if not rows:
            raise NoResultsFound("No results returned")

        self.logger.info(f"Search completed in {round(time.time() - start_time, 2)} seconds")
        
        # Extract candidate records
        candidates = []
        fields = search_cfg["results"]["fields"]

        for row in rows:
            record = {}
            for field, cfg in fields.items():
                sel = await self.engine.find_first_existing_selector(cfg["selectors"], timeout=2000)
                if not sel:
                    record[field] = None
                    continue

                if field == "details_link":
                    href = await row.locator(sel).first.get_attribute(
                        cfg.get("attribute", "href")
                    )
                    if href and href.startswith("/"):
                        base_url = self.config["entry"]["url"].split("/LandRecords")[0]
                        if not base_url:
                            base_url = "/".join(self.config["entry"]["url"].split("/")[:3])
                        record[field] = f"{base_url}{href}"
                    else:
                        record[field] = href
                else:
                    raw = await row.locator(sel).first.text_content()
                    record[field] = self._clean_text(raw)
            
            if "property_address_num" in record:
                num = record.get("property_address_num") or ""
                street = record.get("property_address") or ""
                record["property_address"] = f"{num} {street}".strip()
            candidates.append(record)

        self.logger.info(f"Extracted {len(candidates)} candidates from search results")
        for i, cand in enumerate(candidates):
            self.logger.info(f"Candidate {i}: {cand}")
        
        # Handle row_click navigation
        navigation_cfg = self.config.get("navigation", {})
        if navigation_cfg.get("type") == "row_click" and candidates:
            click_selectors = navigation_cfg.get("click_target", {}).get("selectors", [])
            selector = await self.engine.find_first_existing_selector(click_selectors, timeout=4000)
            if selector:
                self.logger.info(f"Clicking result row: {selector}")
                await self.engine.click(selector)
                await self.engine.page.wait_for_load_state("domcontentloaded")
                return [candidates[0]]

        return candidates
    
    def _clean_text(self, value: str) -> str:
        # Normalize whitespace
        if value is None:
            return ""
        return re.sub(r"\s+", " ", str(value)).strip()
