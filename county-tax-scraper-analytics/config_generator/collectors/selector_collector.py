"""
Selector Collector for manual selector input.

This module handles collecting selectors from the user in an organized,
section-by-section manner. The user pastes selectors they've found using
browser dev tools, and the tool organizes them into logical groups.
"""

import logging
from typing import Dict, List, Optional
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class SelectorSection:
    """Represents a section of selectors (e.g., login, search, tax info)."""
    name: str
    description: str
    selectors: Dict[str, str] = field(default_factory=dict)
    notes: str = ""


class SelectorCollector:
    """
    Collects selectors from user input in organized sections.
    
    This class guides the user through pasting selectors for different
    parts of the website (login, search, owner details, tax info, etc.)
    and organizes them for processing by Gemini and YAML generation.
    """
    
    def __init__(self):
        """Initialize selector collector."""
        self.sections: Dict[str, SelectorSection] = {}
        self.collection_order = [
            "login",
            "pre_nav",
            "search",
            "owner_details",
            "tax_tab",
            "tax_info"
        ]
    
    def collect_selectors(self) -> Dict[str, SelectorSection]:
        """
        Main method to collect all selectors from user.
        
        Returns:
            Dictionary of section names to SelectorSection objects
        """
        print("\n" + "="*70)
        print("SELECTOR COLLECTION MODE")
        print("="*70)
        print("\n📋 Instructions:")
        print("   ⚠️  IMPORTANT: Open the website in YOUR OWN browser (Chrome, Firefox, etc.)")
        print("   This tool does NOT open a browser - you navigate manually!")
        print()
        print("   Steps:")
        print("   1. Open the county website in your browser")
        print("   2. Navigate through the site (login, search, details pages, etc.)")
        print("   3. Use browser DevTools (F12) to find selectors")
        print("   4. Copy and paste selectors when prompted below")
        print("   5. You can paste multiple selectors at once (one per line)")
        print("   6. Type 'skip' to skip a section, 'done' when finished")
        print()
        input("Press Enter when you have the website open in your browser...")
        
        # Step 1: Login page (if exists)
        if self._ask_yes_no("Does this website have a login page?"):
            self._collect_login_selectors()
        
        # Step 2: Pre-navigation (terms, redirects, etc.)
        if self._ask_yes_no("Are there any pre-navigation steps (Terms & Conditions, redirects, etc.)?"):
            self._collect_pre_nav_selectors()
        
        # Step 3: Search page
        print("\n" + "="*70)
        print("STEP 3: Search Page Selectors")
        print("="*70)
        self._collect_search_selectors()
        
        # Step 4: Owner/Details page (after clicking search result)
        print("\n" + "="*70)
        print("STEP 4: Owner & Property Details Selectors")
        print("="*70)
        print("These are the selectors for the page that shows after clicking a search result.")
        print("Include selectors for: Parcel ID, Municipality, Address, Owner Name, etc.")
        self._collect_owner_details_selectors()
        
        # Step 5: Tax tab/navigation
        if self._ask_yes_no("Is there a separate 'Taxes' tab or section to navigate to?"):
            self._collect_tax_tab_selectors()
        
        # Step 6: Tax information (installments, history, etc.)
        print("\n" + "="*70)
        print("STEP 5: Tax Information Selectors")
        print("="*70)
        print("Include selectors for: Tax History table, Installments table, Tax Amount, Status, etc.")
        self._collect_tax_info_selectors()
        
        # Final confirmation
        print("\n" + "="*70)
        print("COLLECTION SUMMARY")
        print("="*70)
        self._show_summary()
        
        if self._ask_yes_no("\n✅ Is this complete? Ready to process with Gemini?"):
            return self.sections
        else:
            print("\nYou can add more selectors or modify existing ones.")
            return self.collect_selectors()  # Recursive for corrections
    
    def _collect_login_selectors(self):
        """Collect login page selectors."""
        section = SelectorSection(
            name="login",
            description="Login page elements"
        )
        
        print("\n" + "="*70)
        print("STEP 1: Login Page Selectors")
        print("="*70)
        print("Paste selectors for login elements (one per line, format: field_name=selector)")
        print("Example:")
        print("  username=#username")
        print("  password=#password")
        print("  submit=button[type='submit']")
        print("  remember_me=#rememberMe")
        print()
        
        selectors = self._parse_selector_input()
        section.selectors = selectors
        self.sections["login"] = section
    
    def _collect_pre_nav_selectors(self):
        """Collect pre-navigation selectors (T&C, redirects, etc.)."""
        section = SelectorSection(
            name="pre_nav",
            description="Pre-navigation elements (Terms & Conditions, redirects)"
        )
        
        print("\n" + "="*70)
        print("STEP 2: Pre-Navigation Selectors")
        print("="*70)
        print("Paste selectors for pre-navigation elements:")
        print("  - Terms & Conditions accept button")
        print("  - Redirect links")
        print("  - Any popups to dismiss")
        print("Format: field_name=selector (one per line)")
        print()
        
        selectors = self._parse_selector_input()
        section.selectors = selectors
        self.sections["pre_nav"] = section
    
    def _collect_search_selectors(self):
        """Collect search page selectors."""
        section = SelectorSection(
            name="search",
            description="Search page elements"
        )
        
        print("Paste selectors for search elements:")
        print("  - Parcel ID input field")
        print("  - Owner name input field (if exists)")
        print("  - Search/Submit button")
        print("  - Results table/container")
        print("  - Results row selector")
        print("Format: field_name=selector (one per line)")
        print()
        
        selectors = self._parse_selector_input()
        section.selectors = selectors
        self.sections["search"] = section
    
    def _collect_owner_details_selectors(self):
        """Collect owner and property details selectors."""
        section = SelectorSection(
            name="owner_details",
            description="Owner and property details page elements"
        )
        
        print("Paste selectors for owner/property details:")
        print("  - Parcel ID")
        print("  - Municipality")
        print("  - Property Address")
        print("  - Owner Name (First Name, Last Name)")
        print("  - Any other property details")
        print("Format: field_name=selector (one per line)")
        print()
        
        selectors = self._parse_selector_input()
        section.selectors = selectors
        self.sections["owner_details"] = section
    
    def _collect_tax_tab_selectors(self):
        """Collect tax tab/navigation selectors."""
        section = SelectorSection(
            name="tax_tab",
            description="Tax section navigation"
        )
        
        print("\n" + "="*70)
        print("STEP 4: Tax Tab/Navigation Selectors")
        print("="*70)
        print("Paste selector for the 'Taxes' tab or button to navigate to tax section:")
        print("Format: field_name=selector (usually just one: tax_tab=#taxesTab)")
        print()
        
        selectors = self._parse_selector_input()
        section.selectors = selectors
        self.sections["tax_tab"] = section
    
    def _collect_tax_info_selectors(self):
        """Collect tax information selectors."""
        section = SelectorSection(
            name="tax_info",
            description="Tax information elements"
        )
        
        print("Paste selectors for tax information:")
        print("  - Tax History table")
        print("  - Installments table")
        print("  - Tax Amount (2025, 2024, etc.)")
        print("  - Tax Status")
        print("  - Amount Due")
        print("  - Total Payoff")
        print("  - Any other tax-related fields")
        print("Format: field_name=selector (one per line)")
        print()
        
        selectors = self._parse_selector_input()
        section.selectors = selectors
        self.sections["tax_info"] = section
    
    def _parse_selector_input(self) -> Dict[str, str]:
        """
        Parse user input for selectors.
        
        Accepts format: field_name=selector (one per line)
        Or just selectors (will auto-name them)
        
        Returns:
            Dictionary of field_name -> selector
        """
        print("Paste selectors (press Enter twice when done, or 'skip' to skip):")
        lines = []
        empty_count = 0
        
        while True:
            line = input().strip()
            if line.lower() == 'skip':
                return {}
            if line.lower() == 'done':
                break
            if not line:
                empty_count += 1
                if empty_count >= 2:
                    break
                continue
            empty_count = 0
            lines.append(line)
        
        selectors = {}
        for line in lines:
            if '=' in line:
                # Format: field_name=selector
                parts = line.split('=', 1)
                field_name = parts[0].strip()
                selector = parts[1].strip()
                selectors[field_name] = selector
            else:
                # Just a selector, auto-name it
                selector = line.strip()
                field_name = f"field_{len(selectors) + 1}"
                selectors[field_name] = selector
                print(f"   Auto-named: {field_name} = {selector}")
        
        return selectors
    
    def _ask_yes_no(self, question: str) -> bool:
        """Ask a yes/no question."""
        response = input(f"{question} (y/n): ").strip().lower()
        return response == 'y' or response == 'yes'
    
    def _show_summary(self):
        """Show summary of collected selectors."""
        for section_name in self.collection_order:
            if section_name in self.sections:
                section = self.sections[section_name]
                print(f"\n📝 {section.description.upper()}:")
                if section.selectors:
                    for field, selector in section.selectors.items():
                        print(f"   {field}: {selector}")
                else:
                    print("   (No selectors collected)")
        
        total = sum(len(s.selectors) for s in self.sections.values())
        print(f"\n✅ Total selectors collected: {total}")

