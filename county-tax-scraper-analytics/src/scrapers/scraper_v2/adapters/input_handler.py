# Input handling methods for different county requirements
# Provides various methods for filling input fields

import re
import asyncio


class InputHandler:
    # Static methods for different input filling strategies
    # Standard fill, slow typing, clear-then-type
    
    @staticmethod
    async def fill_standard(engine, selector: str, value: str):
        # Standard fill - fastest method
        await engine.fill(selector, value)
    
    @staticmethod
    async def fill_slowly(engine, selector: str, value: str, delay: int = 30):
        # Slow typing for masked inputs
        clean_value = re.sub(r"[^0-9]", "", str(value))
        await engine.type_slowly(selector, clean_value, delay=delay)
    
    @staticmethod
    async def fill_clear_then_type(engine, selector: str, value: str, delay: int = 30):
        # Clear field then type slowly (La Crosse method)
        await engine.page.locator(selector).first.click(click_count=3)
        await engine.page.keyboard.press("Backspace")
        await asyncio.sleep(0.2)
        clean_value = re.sub(r"[^0-9]", "", str(value))
        await engine.type_slowly(selector, clean_value, delay=delay)
        await engine.page.keyboard.press("Tab")
