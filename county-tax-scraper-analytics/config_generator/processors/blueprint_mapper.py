"""
Blueprint mapper for converting recorded elements to YAML structure.

This module maps discovered elements to the standard YAML blueprint format
used by the scraper, ensuring consistency across all county configurations.
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class BlueprintMapper:
    """
    Maps recorded elements to YAML blueprint structure.
    
    This class takes elements recorded by the interactive guide and maps
    them to the standard YAML configuration format expected by the scraper.
    """
    
    def __init__(self, vendor_patterns_path: Optional[Path] = None):
        """
        Initialize blueprint mapper.
        
        Args:
            vendor_patterns_path: Path to vendor patterns JSON file
        """
        self.vendor_patterns = {}
        if vendor_patterns_path and vendor_patterns_path.exists():
            with open(vendor_patterns_path, 'r') as f:
                self.vendor_patterns = json.load(f)
    
    def map_to_blueprint(
        self,
        county_name: str,
        entry_url: str,
        recorded_elements: List[Dict],
        vendor: Optional[str] = None
    ) -> Dict:
        """
        Map recorded elements to YAML blueprint structure.
        
        Args:
            county_name: Name of the county
            entry_url: Entry URL for the county website
            recorded_elements: List of recorded element dictionaries
            vendor: Vendor name (e.g., 'gcs', 'transcendent') if known
            
        Returns:
            Dictionary matching YAML blueprint structure
        """
        # Start with base blueprint structure
        blueprint = {
            "county": {
                "name": county_name,
                "vendor": vendor or "unknown"
            },
            "entry": {
                "url": entry_url,
                "headless": True
            },
            "session": {
                "reset_per_search": True,
                "pre_navigation": []
            },
            "search": {
                "inputs": {
                    "parcel_id": {
                        "selectors": []
                    }
                },
                "submit": {
                    "selectors": []
                },
                "results": {
                    "row_selector": {
                        "selectors": []
                    },
                    "fields": {}
                }
            },
            "details_page": {
                "extraction_mode": "tabs",
                "tabs": {},
                "tax_history_table": {}
            },
            "timeouts": {
                "input_selector": 8000,
                "submit_selector": 5000,
                "results": 8000,
                "table": 6000
            }
        }
        
        # Map recorded elements to blueprint
        element_map = {elem['name']: elem for elem in recorded_elements}
        
        # Map parcel ID input
        if 'parcel_id_input' in element_map:
            elem = element_map['parcel_id_input']
            selectors = self._get_selectors(elem)
            blueprint['search']['inputs']['parcel_id']['selectors'] = selectors
        
        # Map submit button
        if 'submit_button' in element_map:
            elem = element_map['submit_button']
            selectors = self._get_selectors(elem)
            blueprint['search']['submit']['selectors'] = selectors
        
        # Map results row selector
        if 'results_row' in element_map:
            elem = element_map['results_row']
            selectors = self._get_selectors(elem)
            blueprint['search']['results']['row_selector']['selectors'] = selectors
        
        # Apply vendor-specific defaults if vendor is known
        if vendor and vendor in self.vendor_patterns:
            self._apply_vendor_defaults(blueprint, vendor)
        
        return blueprint
    
    def _get_selectors(self, element_data: Dict, max_selectors: int = 5) -> List[str]:
        """
        Extract selector strings from element data.
        
        Args:
            element_data: Element data dictionary
            max_selectors: Maximum number of selectors to return
            
        Returns:
            List of selector strings, prioritized by reliability
        """
        selectors = []
        
        # Use validated selectors first
        if element_data.get('validated_selectors'):
            selectors = [sel['selector'] for sel in element_data['validated_selectors']]
        # Fall back to all selectors
        elif element_data.get('selectors'):
            selectors = [sel['selector'] for sel in element_data['selectors']]
        
        # Return top N selectors
        return selectors[:max_selectors]
    
    def _apply_vendor_defaults(self, blueprint: Dict, vendor: str):
        """
        Apply vendor-specific defaults to blueprint.
        
        Args:
            blueprint: Blueprint dictionary to modify
            vendor: Vendor name
        """
        vendor_config = self.vendor_patterns.get(vendor, {})
        
        # Apply search defaults if not already set
        if not blueprint['search']['inputs']['parcel_id']['selectors']:
            search_patterns = vendor_config.get('search', {}).get('parcel_input_patterns', [])
            blueprint['search']['inputs']['parcel_id']['selectors'] = search_patterns[:3]
        
        if not blueprint['search']['submit']['selectors']:
            submit_patterns = vendor_config.get('search', {}).get('submit_patterns', [])
            blueprint['search']['submit']['selectors'] = submit_patterns[:3]
        
        logger.info(f"Applied vendor defaults for: {vendor}")

