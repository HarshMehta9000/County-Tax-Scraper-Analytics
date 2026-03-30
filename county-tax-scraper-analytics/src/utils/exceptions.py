# Custom exception classes for scraper error handling


class ScraperError(Exception):
    # Base exception for all scraper errors
    pass


class NoResultsFound(ScraperError):
    # Raised when no search results found for a parcel
    pass


class MultipleMatchesFound(ScraperError):
    # Raised when multiple matching results found (usually handled by selecting best match)
    pass


class SearchTimeout(ScraperError):
    # Raised when search results fail to appear within timeout
    pass
