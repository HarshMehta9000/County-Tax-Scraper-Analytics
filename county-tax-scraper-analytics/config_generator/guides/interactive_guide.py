"""
Interactive guide for step-by-step user prompts.

This module provides a user-friendly interface that guides users through
the YAML generation process with clear prompts and instructions.
"""

import asyncio
import logging
from typing import Optional, Dict

logger = logging.getLogger(__name__)


class InteractiveGuide:
    """
    Interactive guide that prompts user through each step.
    
    This class provides clear instructions, waits for user confirmation,
    and ensures accurate element recording through step-by-step guidance.
    """
    
    def __init__(self, browser_analyzer, element_recorder):
        """
        Initialize interactive guide.
        
        Args:
            browser_analyzer: BrowserAnalyzer instance
            element_recorder: ElementRecorder instance
        """
        self.browser = browser_analyzer
        self.recorder = element_recorder
    
    async def prompt_navigation(self, url: str) -> bool:
        """
        Prompt user to confirm navigation and page is loaded.
        
        Args:
            url: URL that should be loaded
            
        Returns:
            True if user confirms, False if user cancels
        """
        print("\n" + "="*70)
        print("STEP 1: Initial Navigation")
        print("="*70)
        print(f"\n🌐 Browser should be showing:")
        print(f"   URL: {url}")
        print("\n📋 Please check:")
        print("   1. The browser window is visible")
        print("   2. The page has loaded completely")
        print("   3. If page is blank or wrong URL, navigate manually")
        print("   4. Press Enter when the correct page is loaded")
        
        response = input("\nPress Enter to continue (or 'q' to quit): ").strip().lower()
        if response == 'q':
            return False
        
        # Verify current URL
        current_url = self.browser.page.url
        if url not in current_url and current_url != "about:blank":
            print(f"\n⚠️  Current URL: {current_url}")
            print(f"   Expected URL contains: {url}")
            proceed = input("   Continue anyway? (y/n): ").strip().lower()
            if proceed != 'y':
                return False
        
        return True
    
    async def prompt_login(self) -> bool:
        """
        Prompt user to complete login process manually.
        
        Returns:
            True if login completed, False if user cancels
        """
        print("\n" + "="*70)
        print("STEP 2: Login Process")
        print("="*70)
        print("\n🔐 I detect a login page.")
        print("\n📋 Please complete the following in the browser window:")
        print("   1. Enter username in the username field")
        print("   2. Enter password in the password field")
        print("   3. Check 'Remember me' checkbox if present")
        print("   4. Click the login button")
        print("\n⏳ After clicking login, wait for the page to load completely.")
        print("   (You may see a Terms & Conditions page next)")
        
        response = input("\nPress Enter when login is complete (or 'q' to quit): ").strip().lower()
        if response == 'q':
            return False
        
        # Wait a bit for page to load
        await asyncio.sleep(2.0)
        
        # Check if we're still on login page
        page_type = await self.browser.detect_page_type()
        if page_type == "login":
            print("\n⚠️  Warning: Still on login page. Please check:")
            print("   - Did you click the login button?")
            print("   - Are the credentials correct?")
            retry = input("   Try again? (y/n): ").strip().lower()
            if retry == 'y':
                return await self.prompt_login()
            return False
        
        print("✅ Login appears successful - page has changed")
        return True
    
    async def prompt_terms_acceptance(self) -> bool:
        """
        Prompt user to accept terms and conditions.
        
        Returns:
            True if terms accepted, False if user cancels
        """
        print("\n" + "="*70)
        print("STEP 3: Terms & Conditions")
        print("="*70)
        print("\n📜 I detect a Terms & Conditions page.")
        print("\n📋 Please complete the following in the browser window:")
        print("   1. Scroll through the terms if needed")
        print("   2. Click the 'I Accept' button")
        print("   3. Wait for the page to load (usually 2-5 seconds)")
        print("\n⏳ After clicking, wait for the search page to appear.")
        
        response = input("\nPress Enter when Terms are accepted and page loaded (or 'q' to quit): ").strip().lower()
        if response == 'q':
            return False
        
        # Wait for page to load
        await asyncio.sleep(3.0)
        
        # Check if we're on search page now
        page_type = await self.browser.detect_page_type()
        if page_type == "search":
            print("✅ Terms accepted - search page loaded")
            return True
        else:
            print(f"⚠️  Current page type: {page_type}")
            print("   If search page is not visible, please wait a bit longer.")
            retry = input("   Continue anyway? (y/n): ").strip().lower()
            return retry == 'y'
    
    async def prompt_element_selection(self, element_name: str, description: str) -> Optional[Dict]:
        """
        Prompt user to click on a specific element and record it.
        
        Args:
            element_name: Name of element (e.g., "parcel_id_input")
            description: Human-readable description (e.g., "Parcel ID input field")
            
        Returns:
            Element data dictionary if recorded successfully, None if cancelled
        """
        print("\n" + "="*70)
        print(f"STEP: Recording {description}")
        print("="*70)
        print(f"\n📝 Element: {description}")
        
        # Provide specific guidance based on element type
        if "table row" in description.lower() or "results row" in description.lower():
            print(f"\n📋 Instructions for TABLE ROW:")
            print("   ⚠️  IMPORTANT: Click on an actual TABLE ROW (<tr> element), not the table container!")
            print("   1. Look for the results table in the browser")
            print("   2. Click directly on a ROW in the table (not the table header, not the container)")
            print("   3. Click on the actual data row (where parcel/owner information is shown)")
            print("   4. The tool will record the row selector")
        elif "input" in description.lower() or "field" in description.lower():
            print(f"\n📋 Instructions:")
            print("   1. Look at the browser window")
            print(f"   2. Click directly on the {description.lower()}")
            print("   3. The tool will automatically record the element")
        else:
            print(f"\n📋 Instructions:")
            print("   1. Look at the browser window")
            print(f"   2. Click on the {description.lower()}")
            print("   3. The tool will automatically record the element")
        
        print("\n⏳ Click the element now...")
        
        # Start click listener
        await self.recorder.start_click_listener()
        
        # Wait for user click
        element_data = await self.recorder.wait_for_user_click(timeout=60.0)
        
        # Stop click listener
        await self.recorder.stop_click_listener()
        
        if not element_data:
            print("\n⚠️  No click detected within timeout period")
            retry = input("   Try again? (y/n): ").strip().lower()
            if retry == 'y':
                return await self.prompt_element_selection(element_name, description)
            return None
        
        # Show recorded selectors
        print(f"\n✅ Element recorded!")
        print(f"   Tag: {element_data['element'].get('tag', 'unknown')}")
        if element_data['element'].get('id'):
            print(f"   ID: {element_data['element']['id']}")
        if element_data['element'].get('name'):
            print(f"   Name: {element_data['element']['name']}")
        
        print(f"\n📋 Generated {len(element_data['selectors'])} selector options:")
        for i, sel in enumerate(element_data['selectors'][:5], 1):  # Show top 5
            print(f"   {i}. {sel['selector']} ({sel['type']}) - {sel['description']}")
        
        # Validate selectors
        print("\n🔍 Validating selectors...")
        validated = []
        for sel in element_data['selectors']:
            is_valid = await self.recorder.validate_selector(
                sel['selector'],
                'css' if sel['type'].startswith('css') else 'xpath'
            )
            if is_valid:
                validated.append(sel)
                if len(validated) >= 3:  # Get top 3 valid selectors
                    break
        
        if validated:
            print(f"✅ Found {len(validated)} valid selector(s):")
            for sel in validated:
                print(f"   - {sel['selector']}")
            element_data['validated_selectors'] = validated
        else:
            print("⚠️  Warning: No valid selectors found. The element may not be unique.")
            print("   You may need to refine the selector manually later.")
        
        # Show element type warning for table rows
        tag = element_data['element'].get('tag', '')
        if "row" in element_name.lower() and tag != "tr":
            print(f"\n⚠️  Warning: You clicked on a '{tag}' element.")
            print(f"   For table rows, please click directly on a table row (<tr> element).")
            print(f"   The tool will try to use this, but a direct row click is more accurate.")
            proceed = input("   Continue with this element? (y/n/retry): ").strip().lower()
            if proceed == 'retry' or proceed == 'r':
                return await self.prompt_element_selection(element_name, description)
            elif proceed != 'y':
                return None
        
        # Confirm with user
        print(f"\n❓ Is this the correct element?")
        print(f"   Element: {description}")
        print(f"   Tag: {tag}")
        if element_data['element'].get('id'):
            print(f"   ID: {element_data['element']['id']}")
        confirm = input("   Correct? (y/n/retry): ").strip().lower()
        
        if confirm == 'retry' or confirm == 'r':
            return await self.prompt_element_selection(element_name, description)
        elif confirm != 'y':
            print("   Element recording cancelled")
            return None
        
        # Record the element
        self.recorder.record_element(element_data, element_name)
        
        return element_data
    
    async def prompt_test_search(self, parcel_id: str = "12345") -> bool:
        """
        Prompt user to perform a test search.
        
        Args:
            parcel_id: Test parcel ID to use
            
        Returns:
            True if test search successful
        """
        print("\n" + "="*70)
        print("STEP: Test Search")
        print("="*70)
        print(f"\n🧪 Let's perform a test search to verify everything works.")
        print(f"\n📋 Instructions:")
        print(f"   1. In the browser, enter parcel ID: {parcel_id}")
        print("   2. Click the search button")
        print("   3. Wait for results to appear")
        print("   4. Click on the first result (if any)")
        print("   5. Navigate to the tax history/details page")
        
        response = input("\nPress Enter when test search is complete (or 'q' to skip): ").strip().lower()
        if response == 'q':
            return False
        
        print("✅ Test search completed")
        return True
    
    def show_summary(self, recorded_elements: list):
        """
        Show summary of all recorded elements.
        
        Args:
            recorded_elements: List of recorded element dictionaries with 'name' field
        """
        print("\n" + "="*70)
        print("SUMMARY: Recorded Elements")
        print("="*70)
        
        if not recorded_elements:
            print("\n⚠️  No elements recorded yet")
            return
        
        for elem in recorded_elements:
            # Handle both formats: full record dict or element_data dict
            elem_name = elem.get('name', 'unknown')
            if not elem_name or elem_name == 'unknown':
                # Try to infer from element data
                elem_tag = elem.get('element', {}).get('tag', 'unknown')
                elem_id = elem.get('element', {}).get('id', '')
                elem_name = f"{elem_tag} ({elem_id})" if elem_id else elem_tag
            
            print(f"\n📝 {elem_name}:")
            
            # Show validated selectors first (most reliable)
            if elem.get('validated_selectors'):
                print(f"   ✅ Primary selector: {elem['validated_selectors'][0]['selector']}")
                if len(elem['validated_selectors']) > 1:
                    print(f"   📋 Alternative selectors: {len(elem['validated_selectors']) - 1} more")
            elif elem.get('selectors'):
                print(f"   📋 Selectors: {len(elem['selectors'])} options available")
                if elem['selectors']:
                    print(f"   Top selector: {elem['selectors'][0]['selector']}")
            else:
                print(f"   ⚠️  No selectors generated")
            
            # Show element info
            element_info = elem.get('element', {})
            if element_info:
                tag = element_info.get('tag', '')
                if tag:
                    print(f"   Tag: {tag}")
                if element_info.get('id'):
                    print(f"   ID: {element_info['id']}")
        
        print(f"\n✅ Total elements recorded: {len(recorded_elements)}")

