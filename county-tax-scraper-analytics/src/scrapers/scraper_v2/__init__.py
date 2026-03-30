"""
Modular scraper v2 - Clean, organized structure for scalability.
Core code separated from county-specific adaptations.
"""

from .county_scraper import CountyScraper

__all__ = ["CountyScraper"]

