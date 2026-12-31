"""finances_services package — financial market data and ETF infrastructure clients."""

from __future__ import annotations

from finances_services.config import (
    get_config_dir,
    get_credentials_dir,
    get_discord_env_path,
    get_gemini_env_path,
    get_obsidian_dev_dir,
    get_obsidian_report_path,
    get_run_url,
    load_discord_webhook,
    load_gemini_credentials,
    parse_env_file,
)
from finances_services.just_etf.just_etf_client import JustETFClient, JustETFScrapeError
from finances_services.models import (
    CountryExposure,
    ETFDetails,
    ETFMarketData,
    Holding,
    Quotation,
    SectorExposure,
    StockDetails,
)
from finances_services.yahoo_finance.yahoo_finance_client import (
    YahooFinanceClient,
    YahooFinanceError,
)

__version__: str = "0.1.0"

__all__: list[str] = [
    "CountryExposure",
    "ETFDetails",
    "ETFMarketData",
    "Holding",
    "JustETFClient",
    "JustETFScrapeError",
    "Quotation",
    "SectorExposure",
    "StockDetails",
    "YahooFinanceClient",
    "YahooFinanceError",
    "get_config_dir",
    "get_credentials_dir",
    "get_discord_env_path",
    "get_gemini_env_path",
    "get_obsidian_dev_dir",
    "get_obsidian_report_path",
    "get_run_url",
    "load_discord_webhook",
    "load_gemini_credentials",
    "parse_env_file",
]
