"""Shared logging, Obsidian reporting, and Discord alerting helpers for canary scripts."""

from __future__ import annotations

import platform
import traceback
from datetime import UTC, datetime
from pathlib import Path

from core_services.discord import DiscordNotificationError, DiscordNotifier
from core_services.logger import logger

from finances_services.config import get_obsidian_report_path


def write_obsidian_report(
    report_filename: str,
    title: str,
    target: str,
    status: str,
    summary: str,
    exc: BaseException | None = None,
    runner_host: str | None = None,
) -> Path:
    """Append a Markdown report entry to ``${OBSIDIAN_DEV_DIR}/finances-services/<file>``.

    Args:
        report_filename: Report Markdown filename (e.g. ``"yahoo-monitor.md"``).
        title: Top-level Markdown heading used when initializing a new report file.
        target: Monitored symbol or ISIN identifier.
        status: Run status label (``"OK"`` or ``"ERROR"``).
        summary: Concise summary message describing the run result.
        exc: Optional exception to include with error type and formatted traceback.
        runner_host: Optional host identifier; defaults to system hostname.

    Returns:
        Absolute path to the updated Obsidian report file.
    """
    report_path: Path = get_obsidian_report_path(report_filename)
    timestamp: str = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    host: str = runner_host or platform.node() or "localhost"

    if not report_path.is_file():
        report_path.write_text(f"# {title}\n\n", encoding="utf-8")

    entry_lines: list[str] = [
        f"### [{timestamp}] Status: {status}",
        f"- **Host**: `{host}`",
        f"- **Target**: `{target}`",
    ]
    if exc is not None:
        error_type: str = type(exc).__name__
        tb: str = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
        entry_lines.append(f"- **Error Type**: `{error_type}`")
        entry_lines.append(f"- **Summary**: {summary}")
        entry_lines.append(f"- **Traceback**:\n```text\n{tb}```\n")
    else:
        entry_lines.append(f"- **Summary**: {summary}\n")

    report_content: str = "\n".join(entry_lines) + "\n"
    with open(report_path, "a", encoding="utf-8") as f:
        f.write(report_content)
    return report_path


def write_log(
    log_file_path: Path,
    level: str,
    message: str,
    exc: BaseException | None = None,
) -> None:
    """Write a timestamped diagnostic entry to ``log_file_path``.

    Args:
        log_file_path: Target local log file path.
        level: Log level label (``INFO``, ``ERROR``, ``WARNING``).
        message: Descriptive log message.
        exc: Optional exception to include with formatted traceback.
    """
    log_file_path.parent.mkdir(parents=True, exist_ok=True)
    timestamp: str = datetime.now(UTC).isoformat()
    log_entry: str = f"[{timestamp}] {level}: {message}\n"
    if exc is not None:
        tb: str = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
        log_entry += f"Traceback:\n{tb}\n"
    with open(log_file_path, "a", encoding="utf-8") as f:
        f.write(log_entry)


def notify_discord(webhook_url: str, message: str) -> None:
    """Safely dispatch a notification to Discord, logging warnings on failure."""
    try:
        with DiscordNotifier(webhook_url=webhook_url) as notifier:
            notifier.send_message(message)
        logger.info("Discord notification sent successfully.")
    except DiscordNotificationError as e:
        logger.warning(f"⚠️ Discord notification failed: {e}")


def log_canary_exception(host: str, target: str, error_msg: str, exc: BaseException) -> None:
    """Emit a structured error log entry with UTC timestamp, host, target, and traceback."""
    timestamp: str = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    error_type: str = type(exc).__name__
    tb: str = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    logger.error(
        f"❌ [{timestamp}] [{host}] Target={target} | "
        f"ErrorType={error_type} | {error_msg}\n"
        f"Traceback:\n{tb}"
    )
