"""Scrapers de hotéis com scraping gratuito de múltiplas fontes."""

from app.scrapers.hoteis.base import BaseHotelScraper, HotelRaw
from app.scrapers.hoteis.manager import HotelScraperManager

__all__ = ["BaseHotelScraper", "HotelRaw", "HotelScraperManager"]
