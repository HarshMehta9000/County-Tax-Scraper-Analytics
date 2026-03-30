# Browser session management - handles navigation and pre-navigation steps
# Manages session state to avoid unnecessary navigation

import asyncio


class SessionManager:
    # Manages browser session state and navigation
    # Handles county-specific behaviors like Green Lake login redirects
    
    def __init__(self, config: dict, engine, logger):
        self.config = config
        self.engine = engine
        self.logger = logger
        self.reset_per_search = config.get("session", {}).get("reset_per_search", True)
        self.pre_nav_done = False
        self.county_name = config.get("county", {}).get("name", "")
    
    async def navigate_to_search_page(self, force: bool = False):
        # Navigate to search page and run pre-navigation steps
        entry_url = self.config["entry"]["url"]
        
        # Brown County needs small delay before navigation
        if self.county_name == "brown":
            await asyncio.sleep(0.5)
        
        await self.engine.open(entry_url)
        
        # Check for login redirect (Green Lake issue)
        current_url = self.engine.page.url
        if "Login" in current_url or "/Account/Login" in current_url:
            self.logger.warning(f"Redirected to login page: {current_url}")
            if self.county_name == "green_lake":
                try:
                    prev_link = await self.engine.find_first_existing_selector(
                        ["a#return", "a:has-text('Previous Page')", "a[href*='Search']"],
                        timeout=2000
                    )
                    if prev_link:
                        self.logger.info("Clicking 'Previous Page' to return to search")
                        await self.engine.click(prev_link)
                        await asyncio.sleep(0.5)
                        current_url = self.engine.page.url
                        if "Login" in current_url:
                            self.logger.info("Still on login, navigating directly to search URL")
                            await self.engine.open(entry_url)
                except Exception as e:
                    self.logger.warning(f"Could not click Previous Page: {e}")
                    await self.engine.open(entry_url)
        
        # Green Lake is Angular SPA - wait for initialization
        if self.county_name == "green_lake":
            await asyncio.sleep(0.8)
            try:
                await self.engine.page.wait_for_load_state("networkidle", timeout=2000)
            except:
                pass
        
        await self._run_pre_navigation(force=True)
        
        try:
            await self.engine.page.wait_for_load_state("domcontentloaded", timeout=5000)
        except:
            pass
        
        # La Crosse loads form slowly
        if self.county_name == "lacrosse":
            await asyncio.sleep(1.5)
    
    async def _run_pre_navigation(self, force: bool = False):
        # Execute pre-navigation steps (e.g., accept terms)
        if self.pre_nav_done and not force:
            return
        
        pre_nav = self.config.get("pre_navigation")
        if not pre_nav:
            self.pre_nav_done = True
            return
        
        steps = pre_nav.get("steps") or []
        timeout = self.config.get("timeouts", {}).get("pre_nav", 8000)
        
        for step in steps:
            selectors = step.get("match_any", [])
            action = step.get("action")
            selector = await self.engine.find_first_existing_selector(
                selectors, timeout=timeout
            )

            if not selector:
                if step.get("optional", False):
                    continue
                if not force:
                    continue
                if self.county_name == "brown" and "Accept" in str(selectors):
                    self.logger.debug(f"Pre-navigation step not found (expected for Brown County): {selectors}")
                else:
                    self.logger.warning(f"Pre-navigation step not found: {selectors}")
                continue
            
            try:
                if action == "click":
                    await self.engine.click(selector)
                    wait_for = step.get("wait_for")
                    if wait_for == "domcontentloaded":
                        await self.engine.page.wait_for_load_state("domcontentloaded")
                    elif wait_for == "networkidle":
                        await self.engine.page.wait_for_load_state("networkidle", timeout=3000)
                    self.logger.info(f"Executed pre-navigation: {action} on {selector}")
            except Exception as e:
                if not step.get("optional", False):
                    self.logger.warning(f"Pre-navigation failed: {e}")
        
        self.pre_nav_done = True
