# Browser automation engine using Playwright
# Handles browser lifecycle, navigation, element interaction, and proxy configuration

import asyncio
import logging
from playwright.async_api import async_playwright

logger = logging.getLogger(__name__)


class PlaywrightEngine:
    # Wrapper around Playwright for browser automation
    # Handles proxy configuration for Apify and local environments
    
    def __init__(self, headless=True, proxy: str = None, user_agent: str = None):
        self.headless = headless
        self.proxy = proxy
        self.user_agent = user_agent
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None

    async def start(self):
        # Start browser with anti-detection flags
        # Configure proxy if provided (handles Apify format and standard URLs)
        self.playwright = await async_playwright().start()

        launch_args = {
            "headless": self.headless,
            "args": [
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-sandbox"
            ]
        }

        self.browser = await self.playwright.chromium.launch(**launch_args)

        context_kwargs = {}
        if self.proxy:
            # Parse proxy URL - handles Apify format: http://groups-NAME:pass@proxy.apify.com:8000
            if isinstance(self.proxy, str) and "@" in self.proxy:
                from urllib.parse import urlparse, unquote
                parsed = urlparse(self.proxy)
                
                proxy_server = f"{parsed.scheme}://{parsed.hostname}:{parsed.port}"
                username = unquote(parsed.username) if parsed.username else None
                password = unquote(parsed.password) if parsed.password else None
                
                context_kwargs["proxy"] = {
                    "server": proxy_server
                }
                if username and password:
                    context_kwargs["proxy"]["username"] = username
                    context_kwargs["proxy"]["password"] = password
            else:
                context_kwargs["proxy"] = {"server": self.proxy}
        
        if self.user_agent:
            context_kwargs["user_agent"] = self.user_agent

        self.context = await self.browser.new_context(**context_kwargs)
        self.page = await self.context.new_page()

        # Log failed requests for debugging
        try:
            self.page.on(
                "requestfailed",
                lambda request: logger.warning(
                    f"Request failed: {request.url} -> {request.failure}"
                )
            )
        except Exception:
            pass
        
        await asyncio.sleep(0.3)

    async def ensure_active(self):
        # Check if browser/page is active, restart if necessary
        try:
            if self.playwright is None or self.browser is None:
                return
            if self.page and self.page.is_closed():
                logger.warning("Page/Context is closed. Restarting browser...")
                await self.close()
                await self.start()
        except Exception as e:
            logger.error(f"Failed to recover browser: {e}")

    async def open(self, url: str, max_retries: int = 5):
        # Navigate to URL with retry and exponential backoff
        # Detects HTTP 403 (IP blocking) and raises exception
        if self.page is None:
            if self.playwright is None:
                await self.start()
            else:
                if self.context is None:
                    self.context = await self.browser.new_context()
                self.page = await self.context.new_page()
        
        last_exc = None
        for attempt in range(1, max_retries + 1):
            try:
                logger.debug(
                    f"Navigating to {url} (attempt {attempt}/{max_retries})"
                )
                response = await self.page.goto(
                    url,
                    wait_until="domcontentloaded",
                    timeout=30000
                )

                try:
                    status = response.status if response else None
                except Exception:
                    status = None

                if status == 403:
                    content = await self.page.content()
                    raise Exception(
                        f"HTTP 403 Forbidden at {url}: {content[:200]}"
                    )

                try:
                    await self.page.wait_for_load_state(
                        "networkidle", timeout=5000
                    )
                except Exception:
                    pass

                return

            except Exception as e:
                last_exc = e
                logger.warning(
                    f"Navigation attempt {attempt} failed: {e}"
                )
                backoff = 1 * (2 ** (attempt - 1))
                try:
                    await asyncio.sleep(backoff)
                except Exception:
                    pass

        raise Exception(
            f"Page.goto failed after {max_retries} attempts: {last_exc}"
        )

    async def close(self):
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

    async def click(self, selector: str, timeout=5000):
        await self.page.locator(selector).first.click(timeout=timeout)

    async def fill(self, selector: str, value: str, timeout=5000):
        await self.page.locator(selector).first.fill(value, timeout=timeout)

    async def type_slowly(self, selector: str, value: str, delay: int = 50, timeout=5000):
        await self.page.locator(selector).first.press_sequentially(value, delay=delay, timeout=timeout)

    async def wait_for_selector(self, selector: str, timeout=5000) -> bool:
        try:
            await self.page.wait_for_selector(selector, timeout=timeout)
            return True
        except Exception:
            return False

    async def get_text(self, selector: str):
        el = self.page.locator(selector).first
        if await el.count() == 0:
            return None
        return (await el.text_content()).strip()

    async def find_elements(self, selector: str):
        return await self.page.locator(selector).all()

    async def find_first_existing_selector(
        self, candidates: list[str], timeout: int = 4000
    ):
        # Return first selector that becomes visible within timeout
        for selector in candidates:
            try:
                await self.page.locator(selector).first.wait_for(
                    state="visible", timeout=timeout
                )
                return selector
            except Exception:
                continue
        return None
