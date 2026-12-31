"""Centralized configuration directory and portable credential path resolution.

All credentials and environment configurations resolve relative to CONFIG_DIR,
defaulting to ~/.config expanded to the user's home directory.
"""

from __future__ import annotations

import os
import platform
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, overload


def get_config_dir() -> Path:
    """Return the base user configuration directory.

    Resolves CORE_SERVICES_CONFIG_DIR or CONFIG_DIR environment variables,
    defaulting to '~/.config' expanded to the user's home directory.
    """
    raw_dir: str = os.getenv("CORE_SERVICES_CONFIG_DIR") or os.getenv("CONFIG_DIR") or "~/.config"
    return Path(raw_dir).expanduser().resolve()


def get_credentials_dir() -> Path:
    """Return the base credentials directory (<CONFIG_DIR>/credentials)."""
    return get_config_dir() / "credentials"


def _resolve_credentials_path(raw_path: str) -> Path:
    """Resolve an explicit credentials path relative to CONFIG_DIR.

    Strips any leading '${CONFIG_DIR}/' or '$CONFIG_DIR/' prefix before resolving.
    """
    cleaned: str = raw_path.strip()
    if cleaned.startswith("${CONFIG_DIR}/"):
        cleaned = cleaned[len("${CONFIG_DIR}/") :]
    elif cleaned.startswith("$CONFIG_DIR/"):
        cleaned = cleaned[len("$CONFIG_DIR/") :]
    path: Path = Path(cleaned).expanduser()
    if not path.is_absolute():
        return (get_config_dir() / path).resolve()
    return path.resolve()


def get_discord_env_path() -> Path:
    """Return the resolved Discord environment credentials file path.

    Honors DISCORD_ENV_PATH environment variable if set. If relative, resolves
    relative to CONFIG_DIR; otherwise defaults to <CONFIG_DIR>/credentials/discord/discord.env.
    """
    explicit: str | None = os.getenv("DISCORD_ENV_PATH")
    if explicit and explicit.strip():
        return _resolve_credentials_path(explicit)
    return (get_credentials_dir() / "discord" / "discord.env").resolve()


def get_gemini_env_path() -> Path:
    """Return the resolved Gemini API environment credentials file path.

    Honors GEMINI_ENV_PATH environment variable if set. If relative, resolves
    relative to CONFIG_DIR; otherwise defaults to <CONFIG_DIR>/credentials/api.env.
    """
    explicit: str | None = os.getenv("GEMINI_ENV_PATH")
    if explicit and explicit.strip():
        return _resolve_credentials_path(explicit)
    return (get_credentials_dir() / "api.env").resolve()


def parse_env_file(path: Path) -> dict[str, str]:
    """Parse a key-value .env file without external dependencies.

    Ignores comments, strips surrounding whitespace and matching quotes.
    Raises RuntimeError if the file cannot be read due to permissions or OS errors.
    """
    if not path.is_file():
        return {}
    try:
        content: str = path.read_text(encoding="utf-8")
    except (OSError, PermissionError) as exc:
        raise RuntimeError(f"Failed to read credentials file at '{path}': {exc}") from exc

    results: dict[str, str] = {}
    for line in content.splitlines():
        stripped: str = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if "=" not in stripped:
            continue
        key, raw_val = stripped.split("=", 1)
        clean_key: str = key.strip()
        if not clean_key:
            continue
        clean_val: str = raw_val.strip()
        if len(clean_val) >= 2 and (
            (clean_val.startswith('"') and clean_val.endswith('"'))
            or (clean_val.startswith("'") and clean_val.endswith("'"))
        ):
            clean_val = clean_val[1:-1]
        results[clean_key] = clean_val
    return results


@overload
def load_discord_webhook(required: Literal[True]) -> str: ...


@overload
def load_discord_webhook(required: Literal[False] = False) -> str | None: ...


@overload
def load_discord_webhook(required: bool = False) -> str | None: ...


def load_discord_webhook(required: bool = False) -> str | None:
    """Load Discord webhook URL from environment or resolved discord.env file.

    Checks INFRA_ALERTS_DISCORD_WEBHOOK or DISCORD_WEBHOOK_URL. If unset, inspects
    get_discord_env_path(). If required is True and the variable is missing from both
    the environment and the resolved credentials path, raises ValueError. If DISCORD_ENV_PATH
    was explicitly configured in the environment but the target file is missing,
    raises RuntimeError.

    Args:
        required: When True, raises ValueError if the webhook URL cannot be resolved.

    Returns:
        The resolved Discord webhook URL, or None if optional and not found.

    Raises:
        RuntimeError: If DISCORD_ENV_PATH is explicitly set but the file does not exist.
        ValueError: If required is True and the webhook URL is missing.
    """
    existing: str | None = os.getenv("INFRA_ALERTS_DISCORD_WEBHOOK") or os.getenv(
        "DISCORD_WEBHOOK_URL"
    )
    if existing and existing.strip():
        return existing.strip()

    discord_env_path: Path = get_discord_env_path()
    explicit: str | None = os.getenv("DISCORD_ENV_PATH")
    if explicit and explicit.strip() and not discord_env_path.is_file():
        raise RuntimeError(
            f"Configured DISCORD_ENV_PATH does not exist at resolved path: {discord_env_path} "
            f"(under CONFIG_DIR: {get_config_dir()})"
        )

    if discord_env_path.is_file():
        values: dict[str, str] = parse_env_file(discord_env_path)
        val: str | None = values.get("INFRA_ALERTS_DISCORD_WEBHOOK") or values.get(
            "DISCORD_WEBHOOK_URL"
        )
        if val and val.strip():
            return val.strip()

    if required:
        raise ValueError(
            f"Required environment variable 'INFRA_ALERTS_DISCORD_WEBHOOK' is missing and "
            f"could not be loaded from credentials file '{discord_env_path}' under CONFIG_DIR "
            f"('{get_config_dir()}')."
        )
    return None


def load_gemini_credentials() -> tuple[str, str]:
    """Load Gemini API credentials strictly from the resolved api.env file.

    Resolves the credentials file via get_gemini_env_path() (under CONFIG_DIR)
    without falling back to local .env files, process environment variables,
    or hardcoded default model names.

    Returns:
        Tuple of (api_key, model_name).

    Raises:
        RuntimeError: If the resolved Gemini credentials file does not exist.
        ValueError: If GEMINI_API_KEY or GEMINI_MODEL is missing or empty.
    """
    gemini_env_path: Path = get_gemini_env_path()
    if not gemini_env_path.is_file():
        raise RuntimeError(
            f"Gemini credentials file does not exist at resolved path: {gemini_env_path} "
            f"(under CONFIG_DIR: {get_config_dir()})"
        )

    values: dict[str, str] = parse_env_file(gemini_env_path)
    api_key: str = values.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise ValueError(
            f"Required credential 'GEMINI_API_KEY' is missing or empty in credentials file "
            f"'{gemini_env_path}' under CONFIG_DIR ('{get_config_dir()}')."
        )

    model_name: str = values.get("GEMINI_MODEL", "").strip()
    if not model_name:
        raise ValueError(
            f"Required credential 'GEMINI_MODEL' is missing or empty in credentials file "
            f"'{gemini_env_path}' under CONFIG_DIR ('{get_config_dir()}')."
        )

    return (api_key, model_name)


def get_run_url(context_name: str = "local") -> str:
    """Return RUN_URL or an autonomous local execution identifier.

    If RUN_URL is present in the environment and non-empty, returns it.
    Otherwise, generates an autonomous local identifier containing the
    execution context, hostname, and UTC timestamp, avoiding dependency
    on GitHub Actions runtime variables.

    Args:
        context_name: Prefix identifying the execution module/runner.

    Returns:
        String URL or autonomous local run identifier.
    """
    explicit: str | None = os.getenv("RUN_URL")
    if explicit and explicit.strip():
        return explicit.strip()

    hostname: str = platform.node() or "localhost"
    timestamp: str = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    return f"{context_name}@{hostname}:{timestamp}"


def get_obsidian_dev_dir() -> Path:
    """Return the resolved Obsidian dev directory for monitor reports.

    Resolves the OBSIDIAN_DEV_DIR environment variable strictly with no silent fallback.
    Raises ValueError if OBSIDIAN_DEV_DIR is unset or contains only whitespace.
    Raises FileNotFoundError if neither the directory nor its parent directory exists.
    Raises NotADirectoryError if the resolved path points to a file.

    Returns:
        Path: Resolved absolute path to the Obsidian dev directory.

    Raises:
        ValueError: If OBSIDIAN_DEV_DIR is unset or empty.
        FileNotFoundError: If the target directory or its parent does not exist.
        NotADirectoryError: If the resolved path exists but is not a directory.
    """
    raw_dir: str | None = os.getenv("OBSIDIAN_DEV_DIR")
    if not raw_dir or not raw_dir.strip():
        raise ValueError(
            "Required environment variable 'OBSIDIAN_DEV_DIR' is not set. "
            "Please configure OBSIDIAN_DEV_DIR pointing to your Obsidian dev vault directory."
        )
    path: Path = Path(raw_dir.strip()).expanduser().resolve()
    if not path.exists() and not path.parent.exists():
        raise FileNotFoundError(
            f"Target parent directory for OBSIDIAN_DEV_DIR does not exist: '{path.parent}' "
            f"(resolved from '{raw_dir}')"
        )
    if path.exists() and not path.is_dir():
        raise NotADirectoryError(f"Resolved OBSIDIAN_DEV_DIR is not a directory: '{path}'")
    return path


def get_obsidian_report_path(
    report_filename: str, project_subdir: str = "finances-services"
) -> Path:
    """Return the resolved path for a monitor report inside OBSIDIAN_DEV_DIR/<project_subdir>.

    Validates that the parent OBSIDIAN_DEV_DIR exists and ensures the project
    subdirectory exists before returning the target report file path.

    Args:
        report_filename: Name of the report markdown file (e.g. 'yahoo-monitor.md').
        project_subdir: Project subfolder name within OBSIDIAN_DEV_DIR
            (defaults to 'finances-services').

    Returns:
        Path: Absolute path to the report file inside OBSIDIAN_DEV_DIR/<project_subdir>.
    """
    dev_dir: Path = get_obsidian_dev_dir()
    target_dir: Path = dev_dir / project_subdir
    target_dir.mkdir(parents=True, exist_ok=True)
    return target_dir / report_filename
