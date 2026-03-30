# Logging utility for consistent log formatting across the scraper

import logging


def get_logger(name: str):
    # Get logger with standardized format (timestamp, level, message)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s"
    )
    return logging.getLogger(name)
