# Browser automation for YAML generator - handles page navigation and state detection

import asyncio
import logging
from pathlib import Path
from playwright.async_api import async_playwright

logger = logging.getLogger(__name__)


class BrowserAnalyzer:
    # Controls browser instance and detects page types (login, search, etc.)
    # Used in interactive mode where browser window is visible to user
    
    def __init__(self, headless=False):
        self.headless = headless
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None
        self.current_url = None
    
    async def start(self):
        # Launch browser with anti-detection flags to avoid bot detection
        self.playwright = await async_playwright().start()
        
        self.browser = await self.playwright.chromium.launch(
            headless=self.headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-sandbox"
            ]
        )
        
        self.context = await self.browser.new_context()
        self.page = await self.context.new_page()
        logger.info("Browser started successfully")
    
    async def navigate(self, url: str, wait_time: float = 2.0):
        # Navigate to URL and wait for page to fully load
        # Includes retry logic if navigation fails
        logger.info(f"Navigating to: {url}")
        print(f"   Opening browser and navigating...")
        
        try:
            if not self.page:
                logger.error("Page not initialized - cannot navigate")
                raise Exception("Browser page not initialized")
            
            response = await self.page.goto(
                url,
                wait_until="domcontentloaded",
                timeout=60000
            )
            
            if response:
                status = response.status
                logger.info(f"Navigation response status: {status}")
                if status >= 400:
                    print(f"   ⚠️  HTTP {status} - page may have issues")
            
            await asyncio.sleep(wait_time)
            
            # Wait for network idle for SPA pages (Angular, React, etc.)
            try:
                await self.page.wait_for_load_state("networkidle", timeout=5000)
            except Exception:
                pass
            
            self.current_url = self.page.url
            if "about:blank" in self.current_url:
                logger.warning("Still on about:blank - navigation may have failed")
                print(f"   ⚠️  Warning: Still on blank page")
                print(f"   Trying navigation again...")
                await asyncio.sleep(1.0)
                response = await self.page.goto(url, wait_until="domcontentloaded", timeout=60000)
                await asyncio.sleep(wait_time)
                self.current_url = self.page.url
            
            logger.info(f"Navigation complete: {self.current_url}")
            print(f"   ✅ Navigated to: {self.current_url}")
            
        except Exception as e:
            logger.error(f"Navigation error: {e}")
            current = self.page.url if self.page else "unknown"
            print(f"   ❌ Navigation error: {e}")
            print(f"   Current URL: {current}")
            print(f"   Please check the URL and try again")
            raise
    
    async def detect_page_type(self) -> str:
        # Detect what type of page we're on: login, terms, search, or unknown
        # Uses heuristics like password fields, terms text, parcel inputs
        try:
            password_inputs = await self.page.locator("input[type='password']").count()
            if password_inputs > 0:
                username_inputs = await self.page.locator(
                    "input[type='text'], input[name*='user'], input[id*='user']"
                ).count()
                if username_inputs > 0:
                    logger.info("Detected: Login page")
                    return "login"
            
            page_content = await self.page.content()
            page_lower = page_content.lower()
            if any(keyword in page_lower for keyword in [
                "terms and conditions",
                "terms of use",
                "i accept",
                "i do not accept",
                "disclaimer"
            ]):
                accept_buttons = await self.page.locator(
                    "button:has-text('Accept'), button:has-text('I Accept')"
                ).count()
                if accept_buttons > 0:
                    logger.info("Detected: Terms and Conditions page")
                    return "terms_and_conditions"
            
            parcel_inputs = await self.page.locator(
                "input[name*='parcel'], input[id*='parcel'], input[placeholder*='Parcel']"
            ).count()
            if parcel_inputs > 0:
                logger.info("Detected: Search page")
                return "search"
            
            logger.info("Detected: Unknown page type")
            return "unknown"
            
        except Exception as e:
            logger.warning(f"Error detecting page type: {e}")
            return "unknown"
    
    async def wait_for_user_action(self, message: str, timeout: float = 300.0):
        # Wait for user to complete an action in browser (placeholder)
        print(f"\n{message}")
        print("Press Enter in this terminal when you have completed the action in the browser...")
        await asyncio.sleep(0.1)
    
    async def capture_page_snapshot(self, output_dir: Path, filename: str):
        # Save screenshot and HTML of current page for debugging
        output_dir.mkdir(parents=True, exist_ok=True)
        
        screenshot_path = output_dir / f"{filename}.png"
        await self.page.screenshot(path=str(screenshot_path), full_page=True)
        logger.info(f"Screenshot saved: {screenshot_path}")
        
        html_path = output_dir / f"{filename}.html"
        html_content = await self.page.content()
        html_path.write_text(html_content, encoding="utf-8")
        logger.info(f"HTML saved: {html_path}")
    
    async def get_element_at_point(self, x: int, y: int) -> dict:
        # Get element info at specific coordinates (used when user clicks)
        element_info = await self.page.evaluate("""
        (x, y) => {
            const element = document.elementFromPoint(x, y);
            if (!element) return null;
            
            const info = {
                tag: element.tagName.toLowerCase(),
                id: element.id || null,
                name: element.name || null,
                className: element.className || null,
                type: element.type || null,
                text: element.textContent?.trim().substring(0, 50) || null,
                placeholder: element.placeholder || null,
                selectors: []
            };
            
            if (info.id) {
                info.selectors.push(`#${info.id}`);
            }
            if (info.name) {
                info.selectors.push(`[name="${info.name}"]`);
            }
            if (info.className && typeof info.className === 'string') {
                const classes = info.className.split(' ').filter(c => c);
                if (classes.length > 0) {
                    info.selectors.push(`.${classes[0]}`);
                }
            }
            if (info.tag && info.type) {
                info.selectors.push(`${info.tag}[type="${info.type}"]`);
            }
            
            return info;
        }
        """, x, y)
        
        return element_info or {}
    
    async def close(self):
        # Clean up browser resources
        try:
            if self.browser:
                await self.browser.close()
        except Exception:
            pass
        try:
            if self.playwright:
                await self.playwright.stop()
        except Exception:
            pass
        logger.info("Browser closed")
