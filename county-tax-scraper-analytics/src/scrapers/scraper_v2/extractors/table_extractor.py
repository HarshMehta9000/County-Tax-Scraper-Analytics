"""
Table extraction module for tax history tables.

This module is currently a placeholder as table extraction is handled by
BaseScraper. It's kept for future extensibility if table-specific extraction
logic needs to be separated from core business logic.

The actual table extraction logic in BaseScraper handles different table
structures, hidden columns, and county-specific column mappings.
"""


class TableExtractor:
    """
    Placeholder for table extraction logic.
    
    Currently, table extraction is implemented in BaseScraper._extract_from_table
    which includes county-specific logic for handling different table structures.
    This class is kept for future use if table extraction needs to be modularized.
    
    If table extraction is moved here, it would handle parsing HTML tables
    and extracting tax history data based on configuration.
    """
    
    def __init__(self, config: dict, engine, logger):
        self.config = config
        self.engine = engine
        self.logger = logger
    
    async def extract_from_table(self, table_cfg: dict, parcel_id: str = "unknown"):
        """
        Extract tax data from a table.
        
        Note: This method is not currently used. Table extraction is handled
        by BaseScraper._extract_from_table which includes Total Payoff logic.
        """
        # This is a placeholder - actual extraction is in BaseScraper
        return {
            "tax_history": [],
            "escrow_data": {},
            "missing_fields": [],
            "warnings": []
        }

