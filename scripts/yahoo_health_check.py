"""Yahoo Finance API health check and monitoring runner script."""

from __future__ import annotations

import os
import platform
import sys
from pathlib import Path

from core_services.logger import logger
from dotenv import load_dotenv

from finances_services.config import get_obsidian_dev_dir, load_discord_webhook
from finances_services.yahoo_finance import YahooFinanceClient, YahooFinanceError
from scripts.canary_common import (
    log_canary_exception,
    notify_discord,
    write_log,
    write_obsidian_report,
)

TARGET_SYMBOL: str = "IWDA.AS"
LOG_FILE_PATH: Path = Path("logs/yahoo_monitor.log")
REPORT_FILENAME: str = "yahoo-monitor.md"
REPORT_TITLE: str = "Yahoo Finance Monitor Reports"
REPORT_RELATIVE_REF: str = "dev/finances-services/yahoo-monitor.md"


def _write_obsidian_report(
    status: str,
    summary: str,
    exc: BaseException | None = None,
    runner_host: str | None = None,
) -> Path:
    """Append a Markdown report to ``${OBSIDIAN_DEV_DIR}/finances-services/yahoo-monitor.md``."""
    return write_obsidian_report(
        report_filename=REPORT_FILENAME,
        title=REPORT_TITLE,
        target=TARGET_SYMBOL,
        status=status,
        summary=summary,
        exc=exc,
        runner_host=runner_host,
    )


def _write_log(level: str, message: str, exc: BaseException | None = None) -> None:
    """Write a timestamped diagnostic entry to ``LOG_FILE_PATH``."""
    write_log(LOG_FILE_PATH, level, message, exc=exc)


def _notify(webhook_url: str, message: str) -> None:
    """Safely dispatch a notification to Discord, logging warnings on failure."""
    notify_discord(webhook_url, message)


def main() -> None:
    """Run the Yahoo Finance health check and record results to Obsidian and logger.

    Validates ``OBSIDIAN_DEV_DIR`` strictly, loads credentials relative to ``CONFIG_DIR``,
    records status to the Obsidian Markdown report and logger/journald, and terminates
    with exit code 0 on success or 1 on failure.

    Raises:
        ValueError: If ``OBSIDIAN_DEV_DIR`` is unset or required Discord webhook is missing.
        FileNotFoundError: If the ``OBSIDIAN_DEV_DIR`` parent directory does not exist.
        SystemExit: 0 on success, 1 on any check failure.
    """
    load_dotenv()
    get_obsidian_dev_dir()

    require_webhook: bool = (
        os.getenv("REQUIRE_DISCORD_WEBHOOK") == "1" or "--require-webhook" in sys.argv
    )
    webhook_url: str | None = load_discord_webhook(required=require_webhook)
    host: str = platform.node() or "localhost"

    logger.info("🔍 Checking Yahoo Finance API status...")
    _write_log("INFO", "Starting Yahoo Finance health check canary run.")
    try:
        client: YahooFinanceClient = YahooFinanceClient()
        quote = client.get_quotation(TARGET_SYMBOL)
        if not quote or quote.price <= 0.0 or not quote.currency:
            raise YahooFinanceError(f"Health check received invalid quotation payload: {quote}")
        msg: str = (
            f"Yahoo Finance API is UP ({TARGET_SYMBOL} quote: {quote.price} {quote.currency})."
        )
        logger.info(f"✅ {msg}")
        _write_log("INFO", msg)
        _write_obsidian_report(status="OK", summary=msg, runner_host=host)
        if webhook_url:
            _notify(
                webhook_url,
                f"✅ **Yahoo Finance Monitor**: API is operational.\n"
                f"🖥️ Host: {host} | 📄 Report: {REPORT_RELATIVE_REF}",
            )
        sys.exit(0)
    except YahooFinanceError as e:
        error_msg: str = f"Yahoo Finance API check failed: {e}"
        log_canary_exception(host, TARGET_SYMBOL, error_msg, e)
        _write_log("ERROR", error_msg, exc=e)
        _write_obsidian_report(status="ERROR", summary=error_msg, exc=e, runner_host=host)
        if webhook_url:
            _notify(
                webhook_url,
                f"🚨 **Yahoo Finance Monitor**: Check failed.\n"
                f"🖥️ Host: {host} | 📄 Report: {REPORT_RELATIVE_REF}",
            )
        sys.exit(1)
    except Exception as e:
        error_msg = f"Unexpected error while checking Yahoo Finance API: {e}"
        log_canary_exception(host, TARGET_SYMBOL, error_msg, e)
        _write_log("ERROR", error_msg, exc=e)
        _write_obsidian_report(status="ERROR", summary=error_msg, exc=e, runner_host=host)
        if webhook_url:
            _notify(
                webhook_url,
                f"🚨 **Yahoo Finance Monitor**: Unexpected error.\n"
                f"🖥️ Host: {host} | 📄 Report: {REPORT_RELATIVE_REF}",
            )
        sys.exit(1)


if __name__ == "__main__":
    main()
