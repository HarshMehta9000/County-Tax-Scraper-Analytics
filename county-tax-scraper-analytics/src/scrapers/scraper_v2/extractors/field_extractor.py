"""
Individual field extraction module.

This module handles extraction of individual fields from detail pages using
CSS selectors. It's used for fields that aren't part of tables, such as
municipality names, property addresses, and installment information.

The extractor tries multiple selectors in order until one is found, providing
flexibility for pages with varying structures.
"""


class FieldExtractor:
    """
    Extracts individual fields from detail pages.
    
    This class handles extraction of non-tabular fields from property detail
    pages. It uses a selector fallback system to handle pages with varying
    structures. The extractor is county-agnostic and works with any selector
    configuration.
    
    Modifying the extraction timeout or selector fallback logic will affect
    how fields are extracted from all counties.
    """
    
    def __init__(self, config: dict, engine, logger):
        self.config = config
        self.engine = engine
        self.logger = logger
    
    async def extract_fields(self, field_configs: dict):
        """Extract fields based on configuration."""
        extracted = {}
        for field_name, selectors in field_configs.items():
            selector = await self.engine.find_first_existing_selector(selectors, timeout=5000)
            if selector:
                text = await self.engine.page.locator(selector).first.text_content()
                extracted[field_name] = text.strip() if text else ""
        return extracted

