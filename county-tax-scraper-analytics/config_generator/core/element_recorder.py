"""
Element recorder for capturing user-selected elements and generating selectors.

This module handles recording elements that users click on, generating
multiple selector options, and validating selectors for accuracy.
"""

import asyncio
import logging
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)


class ElementRecorder:
    """
    Records elements clicked by user and generates accurate selectors.
    
    This class listens for user interactions, identifies clicked elements,
    and generates multiple selector options (CSS, XPath, attributes) with
    validation to ensure accuracy.
    """
    
    def __init__(self, page):
        """
        Initialize element recorder.
        
        Args:
            page: Playwright page object for element interaction
        """
        self.page = page
        self.recorded_elements = []
        self.click_listener_active = False
    
    async def start_click_listener(self):
        """
        Start listening for clicks on the page.
        
        When user clicks an element, this captures the element information
        and generates selector options.
        """
        self.click_listener_active = True
        
        # Set up click event listener
        await self.page.evaluate("""
        () => {
            document.addEventListener('click', function(event) {
                window._lastClickedElement = event.target;
            }, true);
        }
        """)
        logger.info("Click listener activated")
    
    async def stop_click_listener(self):
        """Stop listening for clicks."""
        self.click_listener_active = False
        logger.info("Click listener deactivated")
    
    async def wait_for_user_click(self, timeout: float = 60.0) -> Optional[Dict]:
        """
        Wait for user to click an element and return element information.
        
        This method waits for a click event, then extracts the clicked
        element. For table rows, it tries to find the parent <tr> element
        if user clicks on a cell (<td>).
        
        Args:
            timeout: Maximum time to wait for click (seconds)
            
        Returns:
            Dictionary with element info and selector options, or None if timeout
        """
        print("\n👆 Click on the element in the browser window...")
        print("(Waiting for click, timeout: 60 seconds)")
        
        start_time = asyncio.get_event_loop().time()
        
        while (asyncio.get_event_loop().time() - start_time) < timeout:
            # Check if element was clicked
            clicked_element = await self.page.evaluate("""
            () => {
                if (window._lastClickedElement) {
                    let el = window._lastClickedElement;
                    window._lastClickedElement = null; // Reset
                    
                    // If user clicked on a table cell (td), find the parent row (tr)
                    // This is important for table row selection
                    if (el.tagName.toLowerCase() === 'td' || el.tagName.toLowerCase() === 'th') {
                        let parent = el.parentElement;
                        while (parent && parent.tagName.toLowerCase() !== 'tr' && parent.tagName.toLowerCase() !== 'table') {
                            parent = parent.parentElement;
                        }
                        if (parent && parent.tagName.toLowerCase() === 'tr') {
                            el = parent; // Use the row element instead of cell
                        }
                    }
                    // If user clicked on a div/span inside a table, try to find the row
                    else if (el.tagName.toLowerCase() !== 'tr') {
                        let current = el;
                        for (let i = 0; i < 5 && current; i++) {
                            if (current.tagName.toLowerCase() === 'tr') {
                                el = current;
                                break;
                            }
                            current = current.parentElement;
                        }
                    }
                    
                    return {
                        tag: el.tagName.toLowerCase(),
                        id: el.id || '',
                        name: el.name || '',
                        className: el.className || '',
                        type: el.type || '',
                        text: el.textContent?.trim().substring(0, 100) || '',
                        placeholder: el.placeholder || '',
                        href: el.href || '',
                        value: el.value || '',
                        isTableRow: el.tagName.toLowerCase() === 'tr'
                    };
                }
                return null;
            }
            """)
            
            if clicked_element:
                # Generate selectors for this element
                selectors = await self._generate_selectors(clicked_element)
                element_data = {
                    "element": clicked_element,
                    "selectors": selectors,
                    "timestamp": asyncio.get_event_loop().time()
                }
                
                tag = clicked_element.get('tag', 'unknown')
                elem_id = clicked_element.get('id') or clicked_element.get('name') or 'no-id'
                logger.info(f"Element clicked: {tag} - {elem_id}")
                
                return element_data
            
            await asyncio.sleep(0.1)  # Check every 100ms
        
        logger.warning("Timeout waiting for user click")
        return None
    
    async def _generate_selectors(self, element_info: Dict) -> List[Dict]:
        """
        Generate multiple selector options for an element.
        
        This creates various selector types (ID, name, class, XPath) with
        priority ordering. More specific selectors are preferred.
        
        Args:
            element_info: Element information dictionary
            
        Returns:
            List of selector dictionaries with type, selector string, and priority
        """
        selectors = []
        tag = element_info.get("tag", "")
        element_id = element_info.get("id", "")
        name = element_info.get("name", "")
        class_name = element_info.get("className", "")
        element_type = element_info.get("type", "")
        text = element_info.get("text", "")
        placeholder = element_info.get("placeholder", "")
        
        # Priority 1: ID selector (most reliable)
        if element_id:
            selectors.append({
                "type": "css_id",
                "selector": f"#{element_id}",
                "priority": 1,
                "description": f"Element ID: {element_id}"
            })
        
        # Priority 2: Name attribute (very reliable for forms)
        if name:
            selectors.append({
                "type": "css_attribute",
                "selector": f"[name='{name}']",
                "priority": 2,
                "description": f"Name attribute: {name}"
            })
            # Combined with tag
            if tag:
                selectors.append({
                    "type": "css_tag_attribute",
                    "selector": f"{tag}[name='{name}']",
                    "priority": 2,
                    "description": f"Tag + name: {tag}[name='{name}']"
                })
        
        # Priority 3: Type attribute (for inputs)
        if element_type and tag in ["input", "button"]:
            selectors.append({
                "type": "css_type",
                "selector": f"{tag}[type='{element_type}']",
                "priority": 3,
                "description": f"Input type: {element_type}"
            })
        
        # Priority 4: Class selector (if specific enough)
        if class_name:
            classes = str(class_name).split()
            if classes:
                # Use first class
                first_class = classes[0]
                if first_class and len(first_class) > 3:  # Avoid generic classes
                    selectors.append({
                        "type": "css_class",
                        "selector": f".{first_class}",
                        "priority": 4,
                        "description": f"Class: {first_class}"
                    })
                    # Combined with tag
                    if tag:
                        selectors.append({
                            "type": "css_tag_class",
                            "selector": f"{tag}.{first_class}",
                            "priority": 4,
                            "description": f"Tag + class: {tag}.{first_class}"
                        })
        
        # Priority 5: Placeholder (for inputs)
        if placeholder:
            selectors.append({
                "type": "css_placeholder",
                "selector": f"[placeholder*='{placeholder[:20]}']",
                "priority": 5,
                "description": f"Placeholder contains: {placeholder[:20]}"
            })
        
        # Priority 6: Text content (for buttons, links)
        if text and len(text.strip()) > 0 and tag in ["button", "a", "span", "div"]:
            clean_text = text.strip()[:30]
            selectors.append({
                "type": "css_text",
                "selector": f"{tag}:has-text('{clean_text}')",
                "priority": 6,
                "description": f"Text content: {clean_text}"
            })
        
        # Priority 7: XPath fallback (always available)
        if tag:
            xpath = f"//{tag}"
            if element_id:
                xpath = f"//{tag}[@id='{element_id}']"
            elif name:
                xpath = f"//{tag}[@name='{name}']"
            elif class_name:
                first_class = str(class_name).split()[0] if class_name else ""
                if first_class:
                    xpath = f"//{tag}[@class='{first_class}']"
            
            selectors.append({
                "type": "xpath",
                "selector": xpath,
                "priority": 7,
                "description": "XPath fallback"
            })
        
        # Sort by priority
        selectors.sort(key=lambda x: x["priority"])
        
        return selectors
    
    async def validate_selector(self, selector: str, selector_type: str = "css") -> bool:
        """
        Validate that a selector actually finds the element on the page.
        
        Args:
            selector: Selector string to validate
            selector_type: Type of selector ('css' or 'xpath')
            
        Returns:
            True if selector finds exactly one element, False otherwise
        """
        try:
            if selector_type == "css":
                count = await self.page.locator(selector).count()
            else:  # xpath
                count = await self.page.locator(f"xpath={selector}").count()
            
            # Selector is valid if it finds exactly one element
            is_valid = count == 1
            logger.info(f"Selector validation: {selector} -> {count} elements found (valid: {is_valid})")
            return is_valid
            
        except Exception as e:
            logger.warning(f"Selector validation error: {selector} -> {e}")
            return False
    
    def record_element(self, element_data: Dict, element_name: str):
        """
        Record an element with its name and selectors.
        
        Args:
            element_data: Element data from wait_for_user_click
            element_name: Human-readable name for this element (e.g., "parcel_id_input")
        """
        recorded = {
            "name": element_name,
            "element": element_data["element"],
            "selectors": element_data["selectors"],
            "validated_selectors": []
        }
        
        self.recorded_elements.append(recorded)
        logger.info(f"Recorded element: {element_name}")
    
    def get_recorded_elements(self) -> List[Dict]:
        """Get all recorded elements."""
        return self.recorded_elements

