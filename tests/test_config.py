"""Unit tests for finances_services.config portable path and credential resolution."""

from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

import pytest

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


def test_get_config_dir_default(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify default fallback to ~/.config when environment variables are unset."""
    monkeypatch.delenv("CORE_SERVICES_CONFIG_DIR", raising=False)
    monkeypatch.delenv("CONFIG_DIR", raising=False)
    expected: Path = (Path.home() / ".config").resolve()
    assert get_config_dir() == expected


def test_get_config_dir_override(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Verify CONFIG_DIR environment variable override."""
    custom_dir: Path = tmp_path / "custom_config"
    custom_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("CONFIG_DIR", str(custom_dir))
    monkeypatch.delenv("CORE_SERVICES_CONFIG_DIR", raising=False)
    assert get_config_dir() == custom_dir.resolve()


def test_core_services_config_dir_precedence(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Verify CORE_SERVICES_CONFIG_DIR takes precedence over CONFIG_DIR."""
    primary_dir: Path = tmp_path / "primary"
    secondary_dir: Path = tmp_path / "secondary"
    primary_dir.mkdir(parents=True, exist_ok=True)
    secondary_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("CORE_SERVICES_CONFIG_DIR", str(primary_dir))
    monkeypatch.setenv("CONFIG_DIR", str(secondary_dir))
    assert get_config_dir() == primary_dir.resolve()


def test_get_credentials_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Verify credentials dir resolves to <CONFIG_DIR>/credentials."""
    custom_dir: Path = tmp_path / "base_cfg"
    monkeypatch.delenv("CORE_SERVICES_CONFIG_DIR", raising=False)
    monkeypatch.setenv("CONFIG_DIR", str(custom_dir))
    assert get_credentials_dir() == custom_dir.resolve() / "credentials"


def test_get_discord_env_path_default_and_overrides(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Verify default and overridden paths for Discord credentials."""
    custom_dir: Path = tmp_path / "my_cfg"
    monkeypatch.delenv("CORE_SERVICES_CONFIG_DIR", raising=False)
    monkeypatch.setenv("CONFIG_DIR", str(custom_dir))
    monkeypatch.delenv("DISCORD_ENV_PATH", raising=False)

    expected_default: Path = (custom_dir / "credentials" / "discord" / "discord.env").resolve()
    assert get_discord_env_path() == expected_default

    # Relative override
    monkeypatch.setenv("DISCORD_ENV_PATH", "custom/discord.env")
    expected_relative: Path = (custom_dir / "custom" / "discord.env").resolve()
    assert get_discord_env_path() == expected_relative

    # Absolute override
    absolute_file: Path = tmp_path / "absolute_discord.env"
    monkeypatch.setenv("DISCORD_ENV_PATH", str(absolute_file))
    assert get_discord_env_path() == absolute_file.resolve()

    # Prefixed with ${CONFIG_DIR}/
    monkeypatch.setenv("DISCORD_ENV_PATH", "${CONFIG_DIR}/credentials/discord/discord.env")
    assert get_discord_env_path() == expected_default

    # Prefixed with $CONFIG_DIR/
    monkeypatch.setenv("DISCORD_ENV_PATH", "$CONFIG_DIR/credentials/discord/discord.env")
    assert get_discord_env_path() == expected_default


def test_get_gemini_env_path_default_and_overrides(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Verify default and overridden paths for Gemini credentials."""
    custom_dir: Path = tmp_path / "my_cfg"
    monkeypatch.delenv("CORE_SERVICES_CONFIG_DIR", raising=False)
    monkeypatch.setenv("CONFIG_DIR", str(custom_dir))
    monkeypatch.delenv("GEMINI_ENV_PATH", raising=False)

    expected_default: Path = (custom_dir / "credentials" / "api.env").resolve()
    assert get_gemini_env_path() == expected_default

    # Relative override
    monkeypatch.setenv("GEMINI_ENV_PATH", "custom/api.env")
    expected_relative: Path = (custom_dir / "custom" / "api.env").resolve()
    assert get_gemini_env_path() == expected_relative

    # Absolute override
    absolute_file: Path = tmp_path / "absolute_gemini.env"
    monkeypatch.setenv("GEMINI_ENV_PATH", str(absolute_file))
    assert get_gemini_env_path() == absolute_file.resolve()

    # Prefixed with ${CONFIG_DIR}/
    monkeypatch.setenv("GEMINI_ENV_PATH", "${CONFIG_DIR}/credentials/api.env")
    assert get_gemini_env_path() == expected_default

    # Prefixed with $CONFIG_DIR/
    monkeypatch.setenv("GEMINI_ENV_PATH", "$CONFIG_DIR/credentials/api.env")
    assert get_gemini_env_path() == expected_default


def test_parse_env_file(tmp_path: Path) -> None:
    """Verify parsing key-value pairs, ignoring comments and whitespace, and handling quotes."""
    env_file: Path = tmp_path / "test.env"
    env_file.write_text(
        "# Comment line\n"
        "\n"
        "KEY1=value1\n"
        'KEY2="double quoted value"\n'
        "KEY3='single quoted value'\n"
        "KEY4 = spaced_value \n"
        "INVALID_LINE\n"
        "=empty_key_ignored\n"
        'SINGLE_QUOTE="\n',
        encoding="utf-8",
    )
    parsed: dict[str, str] = parse_env_file(env_file)
    assert parsed == {
        "KEY1": "value1",
        "KEY2": "double quoted value",
        "KEY3": "single quoted value",
        "KEY4": "spaced_value",
        "SINGLE_QUOTE": '"',
    }

    # Non-existent file returns empty dict
    assert parse_env_file(tmp_path / "does_not_exist.env") == {}


def test_parse_env_file_read_error(tmp_path: Path) -> None:
    """Verify RuntimeError is raised when file cannot be read."""
    env_file: Path = tmp_path / "unreadable.env"
    env_file.write_text("KEY=val", encoding="utf-8")

    with (
        patch.object(Path, "read_text", side_effect=PermissionError("Permission denied")),
        pytest.raises(RuntimeError, match="Failed to read credentials file"),
    ):
        parse_env_file(env_file)


def test_load_discord_webhook_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify loading Discord webhook from environment variable."""
    monkeypatch.setenv("INFRA_ALERTS_DISCORD_WEBHOOK", "https://discord.com/api/webhooks/mock1")
    assert load_discord_webhook() == "https://discord.com/api/webhooks/mock1"

    monkeypatch.delenv("INFRA_ALERTS_DISCORD_WEBHOOK", raising=False)
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://discord.com/api/webhooks/mock2")
    assert load_discord_webhook() == "https://discord.com/api/webhooks/mock2"


def test_load_discord_webhook_from_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Verify loading Discord webhook from resolved file under CONFIG_DIR."""
    monkeypatch.delenv("INFRA_ALERTS_DISCORD_WEBHOOK", raising=False)
    monkeypatch.delenv("DISCORD_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("DISCORD_ENV_PATH", raising=False)
    monkeypatch.delenv("CORE_SERVICES_CONFIG_DIR", raising=False)

    config_dir: Path = tmp_path / "config"
    cred_file: Path = config_dir / "credentials" / "discord" / "discord.env"
    cred_file.parent.mkdir(parents=True, exist_ok=True)
    cred_file.write_text(
        "INFRA_ALERTS_DISCORD_WEBHOOK=https://discord.com/api/webhooks/file\n", encoding="utf-8"
    )

    monkeypatch.setenv("CONFIG_DIR", str(config_dir))
    webhook: str | None = load_discord_webhook(required=True)
    assert webhook == "https://discord.com/api/webhooks/file"
    assert "INFRA_ALERTS_DISCORD_WEBHOOK" not in os.environ


def test_load_discord_webhook_explicit_path_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Verify RuntimeError when explicit DISCORD_ENV_PATH does not exist."""
    monkeypatch.delenv("INFRA_ALERTS_DISCORD_WEBHOOK", raising=False)
    monkeypatch.delenv("DISCORD_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("CORE_SERVICES_CONFIG_DIR", raising=False)
    monkeypatch.setenv("DISCORD_ENV_PATH", str(tmp_path / "missing.env"))

    with pytest.raises(RuntimeError, match="Configured DISCORD_ENV_PATH does not exist"):
        load_discord_webhook()


def test_load_discord_webhook_whitespace_env_path_ignored(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Verify whitespace-only DISCORD_ENV_PATH behaves as unset rather than raising RuntimeError."""
    monkeypatch.delenv("INFRA_ALERTS_DISCORD_WEBHOOK", raising=False)
    monkeypatch.delenv("DISCORD_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("CORE_SERVICES_CONFIG_DIR", raising=False)
    monkeypatch.setenv("CONFIG_DIR", str(tmp_path))
    monkeypatch.setenv("DISCORD_ENV_PATH", "   ")

    assert load_discord_webhook(required=False) is None


def test_load_discord_webhook_required_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Verify ValueError when required webhook is missing from env and default file."""
    monkeypatch.delenv("INFRA_ALERTS_DISCORD_WEBHOOK", raising=False)
    monkeypatch.delenv("DISCORD_WEBHOOK_URL", raising=False)
    monkeypatch.delenv("DISCORD_ENV_PATH", raising=False)
    monkeypatch.delenv("CORE_SERVICES_CONFIG_DIR", raising=False)
    monkeypatch.setenv("CONFIG_DIR", str(tmp_path))

    # Optional mode returns None
    assert load_discord_webhook(required=False) is None

    # Required mode raises ValueError
    with pytest.raises(
        ValueError, match="Required environment variable 'INFRA_ALERTS_DISCORD_WEBHOOK' is missing"
    ):
        load_discord_webhook(required=True)


def test_load_gemini_credentials_ignores_env_fallback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Verify process env vars for GEMINI_API_KEY/GEMINI_MODEL are never used as fallback."""
    monkeypatch.setenv("GEMINI_API_KEY", "env-api-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")
    monkeypatch.delenv("GEMINI_ENV_PATH", raising=False)
    monkeypatch.delenv("CORE_SERVICES_CONFIG_DIR", raising=False)
    monkeypatch.setenv("CONFIG_DIR", str(tmp_path))

    with pytest.raises(RuntimeError, match="Gemini credentials file does not exist"):
        load_gemini_credentials()


def test_load_gemini_credentials_from_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Verify loading Gemini credentials strictly from file under CONFIG_DIR."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.delenv("GEMINI_ENV_PATH", raising=False)
    monkeypatch.delenv("CORE_SERVICES_CONFIG_DIR", raising=False)

    config_dir: Path = tmp_path / "config"
    cred_file: Path = config_dir / "credentials" / "api.env"
    cred_file.parent.mkdir(parents=True, exist_ok=True)
    cred_file.write_text(
        "GEMINI_API_KEY=file-gemini-key\nGEMINI_MODEL=gemini-custom\n", encoding="utf-8"
    )

    monkeypatch.setenv("CONFIG_DIR", str(config_dir))
    api_key, model = load_gemini_credentials()
    assert api_key == "file-gemini-key"
    assert model == "gemini-custom"


def test_load_gemini_credentials_explicit_path_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Verify RuntimeError when explicit GEMINI_ENV_PATH does not exist."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("CORE_SERVICES_CONFIG_DIR", raising=False)
    monkeypatch.setenv("GEMINI_ENV_PATH", str(tmp_path / "missing_gemini.env"))

    with pytest.raises(RuntimeError, match="Gemini credentials file does not exist"):
        load_gemini_credentials()


def test_load_gemini_credentials_missing_or_empty_values(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Verify ValueError when GEMINI_API_KEY or GEMINI_MODEL is missing or empty in api.env."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.delenv("GEMINI_ENV_PATH", raising=False)
    monkeypatch.delenv("CORE_SERVICES_CONFIG_DIR", raising=False)

    config_dir: Path = tmp_path / "config"
    cred_file: Path = config_dir / "credentials" / "api.env"
    cred_file.parent.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("CONFIG_DIR", str(config_dir))

    # Missing/empty GEMINI_API_KEY
    cred_file.write_text("GEMINI_API_KEY=   \nGEMINI_MODEL=gemini-2.5-flash\n", encoding="utf-8")
    with pytest.raises(
        ValueError, match="Required credential 'GEMINI_API_KEY' is missing or empty"
    ):
        load_gemini_credentials()

    # Missing/empty GEMINI_MODEL (no hardcoded fallback)
    cred_file.write_text("GEMINI_API_KEY=file-gemini-key\nGEMINI_MODEL=\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Required credential 'GEMINI_MODEL' is missing or empty"):
        load_gemini_credentials()


def test_get_run_url(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify explicit RUN_URL resolution and autonomous local identifier fallback."""
    # Explicit URL
    monkeypatch.setenv("RUN_URL", "https://github.com/org/repo/actions/runs/999")
    assert get_run_url() == "https://github.com/org/repo/actions/runs/999"

    # Autonomous local fallback
    monkeypatch.delenv("RUN_URL", raising=False)
    local_id: str = get_run_url("test-runner")
    assert local_id.startswith("test-runner@")
    assert ":" in local_id


def test_get_obsidian_dev_dir_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify ValueError when OBSIDIAN_DEV_DIR is unset or contains only whitespace."""
    monkeypatch.delenv("OBSIDIAN_DEV_DIR", raising=False)
    with pytest.raises(
        ValueError, match="Required environment variable 'OBSIDIAN_DEV_DIR' is not set"
    ):
        get_obsidian_dev_dir()

    monkeypatch.setenv("OBSIDIAN_DEV_DIR", "   ")
    with pytest.raises(
        ValueError, match="Required environment variable 'OBSIDIAN_DEV_DIR' is not set"
    ):
        get_obsidian_dev_dir()


def test_get_obsidian_dev_dir_parent_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Verify FileNotFoundError when OBSIDIAN_DEV_DIR parent directory does not exist."""
    non_existent_dir: Path = tmp_path / "missing_parent" / "nested" / "dev"
    monkeypatch.setenv("OBSIDIAN_DEV_DIR", str(non_existent_dir))
    with pytest.raises(
        FileNotFoundError, match="Target parent directory for OBSIDIAN_DEV_DIR does not exist"
    ):
        get_obsidian_dev_dir()


def test_get_obsidian_dev_dir_not_a_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Verify NotADirectoryError when OBSIDIAN_DEV_DIR points to an existing file."""
    file_path: Path = tmp_path / "not_a_dir.txt"
    file_path.write_text("sample", encoding="utf-8")
    monkeypatch.setenv("OBSIDIAN_DEV_DIR", str(file_path))
    with pytest.raises(NotADirectoryError, match="Resolved OBSIDIAN_DEV_DIR is not a directory"):
        get_obsidian_dev_dir()


def test_get_obsidian_dev_dir_success(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Verify successful resolution when directory or parent exists."""
    valid_dir: Path = tmp_path / "dev"
    valid_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("OBSIDIAN_DEV_DIR", str(valid_dir))
    resolved: Path = get_obsidian_dev_dir()
    assert resolved == valid_dir.resolve()


def test_get_obsidian_report_path(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Verify report path resolution and automatic directory creation."""
    target_dev: Path = tmp_path / "obsidian_vault" / "dev"
    (tmp_path / "obsidian_vault").mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("OBSIDIAN_DEV_DIR", str(target_dev))

    report_path: Path = get_obsidian_report_path("yahoo-monitor.md")
    assert report_path == target_dev / "finances-services" / "yahoo-monitor.md"
    assert (target_dev / "finances-services").is_dir()
