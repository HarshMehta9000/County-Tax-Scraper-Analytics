# Core scraper business logic - stable logic that works across all counties
# Handles parcel matching, tax data extraction, and canonical record building

import re
import asyncio
from src.validation.match_validator import validate_match
from src.utils.exceptions import NoResultsFound, MultipleMatchesFound
from src.utils.parsers import parse_currency


class BaseScraper:
    # Core business logic - doesn't change between counties
    # Matching priority: parcel ID first, then address, then owner name
    
    def __init__(self, config: dict, engine, logger):
        self.config = config
        self.engine = engine
        self.logger = logger
    
    def _clean_text(self, value: str) -> str:
        # Normalize whitespace in scraped text
        if value is None:
            return ""
        return re.sub(r"\s+", " ", str(value)).strip()
    
    async def find_confirmed_parcel(self, parcel_input: dict, candidates: list):
        # Find best matching parcel from search candidates
        # Priority: parcel ID match > address match > owner name match
        from src.validation.match_validator import similarity_score, normalize_text
        
        if not candidates:
            raise NoResultsFound("No search results found")
        
        # Normalize input data for comparison
        import re
        input_pid = normalize_text(parcel_input.get("parcel_id", ""))
        input_pid_numeric = re.sub(r"[^\d]", "", input_pid)
        input_owner = normalize_text(parcel_input.get("owner_name", ""))
        input_address = normalize_text(parcel_input.get("property_address", ""))
        
        # Priority 1: Parcel ID match (most reliable)
        parcel_id_matches = []
        for candidate in candidates:
            candidate_pid = normalize_text(candidate.get("parcel_id", ""))
            candidate_pid_numeric = re.sub(r"[^\d]", "", candidate_pid)
            
            if input_pid_numeric and candidate_pid_numeric:
                if candidate_pid_numeric == input_pid_numeric or (len(input_pid_numeric) >= 6 and candidate_pid_numeric.startswith(input_pid_numeric)):
                    parcel_id_matches.append(candidate)
        
        # If parcel ID matches, prioritize by owner name similarity
        if parcel_id_matches:
            scored_matches = []
            for candidate in parcel_id_matches:
                scraped_owner = normalize_text(candidate.get("owner_name", ""))
                scraped_address = normalize_text(candidate.get("property_address", ""))
                
                owner_score = similarity_score(input_owner, scraped_owner) if input_owner and scraped_owner else 0.0
                address_score = similarity_score(input_address, scraped_address) if input_address and scraped_address else 0.0
                
                combined_score = (owner_score * 0.7) + (address_score * 0.3)
                scored_matches.append((candidate, owner_score, address_score, combined_score))
            
            scored_matches.sort(key=lambda x: (x[3], x[1], x[2]), reverse=True)
            selected = scored_matches[0][0]
            
            self.logger.info(f"Parcel ID match found: {selected.get('parcel_id')}")
            if len(scored_matches) > 1:
                self.logger.info(f"Selected best match: {selected.get('owner_name')} (owner: {scored_matches[0][1]:.2f}, address: {scored_matches[0][2]:.2f})")
                self.logger.info(f"Input: {parcel_input.get('owner_name')} @ {parcel_input.get('property_address')}")
            return selected
        
        # Priority 2: Address match (when parcel ID doesn't match)
        if input_address:
            address_matches = []
            for candidate in candidates:
                scraped_address = normalize_text(candidate.get("property_address", ""))
                address_score = similarity_score(input_address, scraped_address) if scraped_address else 0.0
                
                if address_score >= 0.7:
                    scraped_owner = normalize_text(candidate.get("owner_name", ""))
                    owner_score = similarity_score(input_owner, scraped_owner) if input_owner and scraped_owner else 0.0
                    address_matches.append((candidate, address_score, owner_score))
            
            if address_matches:
                address_matches.sort(key=lambda x: (x[1], x[2]), reverse=True)
                selected = address_matches[0][0]
                self.logger.info(f"Address match found: {selected.get('property_address')} (score: {address_matches[0][1]:.2f})")
                self.logger.info(f"Input: {parcel_input.get('property_address')}")
                return selected
        
        # Priority 3: Owner name match (fallback)
        if input_owner:
            owner_matches = []
            for candidate in candidates:
                scraped_owner = normalize_text(candidate.get("owner_name", ""))
                owner_score = similarity_score(input_owner, scraped_owner) if scraped_owner else 0.0
                
                if owner_score >= 0.75:
                    scraped_address = normalize_text(candidate.get("property_address", ""))
                    address_score = similarity_score(input_address, scraped_address) if input_address and scraped_address else 0.0
                    owner_matches.append((candidate, owner_score, address_score))
            
            if owner_matches:
                owner_matches.sort(key=lambda x: (x[1], x[2]), reverse=True)
                selected = owner_matches[0][0]
                self.logger.warning(f"Owner name match only: {selected.get('owner_name')} (score: {owner_matches[0][1]:.2f})")
                self.logger.warning(f"Input parcel ID: {parcel_input.get('parcel_id')}, Found: {selected.get('parcel_id')}")
                return selected
        
        # Priority 4: Use first candidate with warning (last resort)
        if candidates:
            self.logger.warning(f"No strong match found, using first candidate")
            self.logger.warning(f"Input: {parcel_input.get('parcel_id')} | {parcel_input.get('owner_name')} | {parcel_input.get('property_address')}")
            self.logger.warning(f"Using: {candidates[0].get('parcel_id')} | {candidates[0].get('owner_name')} | {candidates[0].get('property_address')}")
            return candidates[0]
        
        self.logger.error(f"No candidates found for parcel: {parcel_input.get('parcel_id')}")
        raise NoResultsFound("No confirmed parcel found")
    
    async def extract_tax_data(self, confirmed_parcel: dict):
        # Extract tax data from details page
        from src.utils.parsers import parse_currency, parse_years, parse_bool
        
        details_cfg = self.config["details_page"]
        tax_data = {
            "tax_history": [],
            "escrow_data": {},
            "missing_fields": [],
            "warnings": []
        }

        navigation_cfg = self.config.get("navigation", {})
        nav_type = navigation_cfg.get("type")

        # Navigate to details page if not using row_click
        if nav_type != "row_click":
            if not confirmed_parcel.get("details_link"):
                tax_data["warnings"].append("Missing details link")
                return tax_data
            
            details_link = confirmed_parcel.get("details_link")
            if details_link and details_link.lower().startswith("javascript:"):
                await self.engine.page.evaluate(details_link)
            else:
                await self.engine.open(details_link)
        
        current_url = self.engine.page.url
        self.logger.info(f"Details page loaded: {current_url}")

        extraction_mode = details_cfg.get("extraction_mode", "tabs")

        if extraction_mode == "direct_table":
            # Expand sections if needed
            expand_sections = details_cfg.get("expand_sections", [])
            for section in expand_sections:
                selector = section.get("selector")
                if selector:
                    try:
                        section_el = self.engine.page.locator(selector).first
                        if await section_el.count() > 0:
                            await section_el.click(timeout=2000)
                            await asyncio.sleep(0.1)
                            self.logger.info(f"Expanded section: {selector}")
                    except Exception as e:
                        if not section.get("optional", False):
                            self.logger.warning(f"Could not expand section {selector}: {e}")

            # Extract tax history table
            tax_table_cfg = details_cfg.get("tax_history_table", {})
            if tax_table_cfg:
                from src.scrapers.scraper_v2.extractors.table_extractor import TableExtractor
                table_extractor = TableExtractor(self.config, self.engine, self.logger)
                tax_data["tax_history"] = await table_extractor.extract_tax_history_table(tax_table_cfg)
        else:
            # Tab-based extraction
            tabs_cfg = details_cfg.get("tabs", {})
            tax_tab_selector = tabs_cfg.get("tax_tab", {}).get("selector")
            
            if tax_tab_selector:
                try:
                    await self.engine.click(tax_tab_selector, timeout=5000)
                    await asyncio.sleep(1.0)
                    self.logger.info("Clicked tax tab")
                except Exception as e:
                    self.logger.warning(f"Could not click tax tab: {e}")
            
            # Extract tax history table
            tax_table_cfg = details_cfg.get("tax_history_table", {})
            if tax_table_cfg:
                from src.scrapers.scraper_v2.extractors.table_extractor import TableExtractor
                table_extractor = TableExtractor(self.config, self.engine, self.logger)
                tax_data["tax_history"] = await table_extractor.extract_tax_history_table(tax_table_cfg)

        return tax_data
    
    def build_empty_record(self, parcel_input: dict):
        # Build record for "No Records Found" case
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
    
    async def build_canonical_record(self, parcel_input: dict, confirmed: dict, extracted: dict):
        # Build final canonical record from all extracted data
        # Handles tax status logic, installment calculations, and field formatting
        
        # Parse owner name (Last, First format)
        raw_owner = confirmed.get("owner_name", "") or parcel_input.get("owner_name", "") or ""
        if "," in raw_owner:
            parts = raw_owner.split(",", 1)
            last_name = parts[0].strip()
            first_name = parts[1].strip() if len(parts) > 1 else ""
        else:
            last_name = raw_owner.strip()
            first_name = ""
        
        # Extract municipality (remove from parcel ID if present)
        parcel_id = confirmed.get("parcel_id", parcel_input.get("parcel_id", ""))
        municipality = confirmed.get("municipality", "")
        
        # If municipality is in parcel ID, separate it
        if not municipality and "-" in parcel_id:
            parts = parcel_id.split("-", 1)
            if len(parts) == 2 and parts[0].isdigit():
                municipality = parts[0]
                parcel_id = parts[1]
        
        # Extract tax history
        tax_history = extracted.get("tax_history", [])
        
        # Build tax amounts and statuses for each year
        tax_data = {}
        for year in [2025, 2024, 2023, 2022, 2021]:
            year_data = self._extract_year_tax_data(tax_history, year)
            tax_data[f"{year}_amount"] = year_data["amount"]
            tax_data[f"{year}_status"] = year_data["status"]
        
        # Extract installments
        escrow_data = extracted.get("escrow_data", {})
        installment_1_due = escrow_data.get("installment_1_due_date", "")
        installment_1_amount = parse_currency(escrow_data.get("installment_1_amount", "0"))
        installment_2_due = escrow_data.get("installment_2_due_date", "")
        installment_2_amount = parse_currency(escrow_data.get("installment_2_amount", "0"))
        
        # Calculate totals
        total_due = tax_data.get("2025_amount", 0.0)
        total_interest = sum(parse_currency(row.get("interest", "0")) for row in tax_history)
        total_penalties = sum(parse_currency(row.get("penalty", "0")) for row in tax_history)
        
        # Build final record
        record = {
            "County": self.config["county"]["name"],
            "Municipality": municipality,
            "Parcel ID": parcel_id,
            "Owner First Name": first_name,
            "Owner Last Name": last_name,
            "Owner Status": confirmed.get("owner_status", ""),
            "Property Address": confirmed.get("property_address", parcel_input.get("property_address", "")),
            "2025 Tax Amount": tax_data.get("2025_amount", 0.0),
            "2025 Tax Status": tax_data.get("2025_status", "Unknown"),
            "2024 Tax Amount": tax_data.get("2024_amount", 0.0),
            "2024 Tax Status": tax_data.get("2024_status", "Unknown"),
            "2023 Tax Amount": tax_data.get("2023_amount", 0.0),
            "2023 Tax Status": tax_data.get("2023_status", "Unknown"),
            "2022 Tax Amount": tax_data.get("2022_amount", 0.0),
            "2022 Tax Status": tax_data.get("2022_status", "Unknown"),
            "2021 Tax Amount": tax_data.get("2021_amount", 0.0),
            "2021 Tax Status": tax_data.get("2021_status", "Unknown"),
            "Installment 1 Due Date": installment_1_due,
            "Installment 1 Amount": installment_1_amount,
            "Installment 2 Due Date": installment_2_due,
            "Installment 2 Amount": installment_2_amount,
            "Total Amount Due": total_due,
            "Total Interest": total_interest,
            "Total Penalties": total_penalties
        }
        
        return record
    
    def _extract_year_tax_data(self, tax_history: list, year: int) -> dict:
        # Extract tax amount and status for a specific year
        # Handles different field names and formats across counties
        from src.utils.parsers import parse_currency
        
        for row in tax_history:
            row_year = row.get("tax_year", "")
            if str(year) in str(row_year):
                # Try different field names for amount due
                amount_due = parse_currency(row.get("taxes_due", row.get("amount_due", row.get("total_payoff", "0"))))
                taxes_paid = parse_currency(row.get("taxes_paid", "0"))
                tax_bill = parse_currency(row.get("tax_bill", "0"))
                
                # Determine status
                if amount_due > 0:
                    status = "Due"
                elif taxes_paid > 0 and tax_bill > 0 and taxes_paid >= tax_bill:
                    status = "Paid in Full"
                else:
                    status = "Unknown"
                
                return {"amount": amount_due, "status": status}
        
        return {"amount": 0.0, "status": "Unknown"}
