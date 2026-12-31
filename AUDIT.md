# Codebase Audit Report: `finances-services`

## Executive Summary
This document provides a factual, read-only comprehensive audit of the `finances-data` repository using `core-lib` as the engineering, tooling, and architectural benchmark. It documents missing runtime configurations, environment dependencies, CI/automation drift, bugs, type safety gaps, logging standard violations, and test coverage deficiencies across all modules and scripts.

---

## 1. Missing Local Files & Environment Setup

- [x] **Missing Root `.env.example` Configuration Template**:
  - The repository relies on environment variables across `scripts/` (`notify_discord.py`, `quality_eval_agent.py`, `yahoo_health_check.py`) and GitHub Actions workflows (`just_etf_bot.yml`, `yahoo_bot.yml`), but provides no tracked `.env.example` template.
  - Runtime and automation scripts expect the following environment variables:
    - `INFRA_ALERTS_DISCORD_WEBHOOK`: Discord incoming webhook URL for CI/bot health notifications (used in `scripts/notify_discord.py` and `scripts/yahoo_health_check.py`). Optional locally, mandatory for automated alerts.
    - `TEST_RESULT`: Input result status flag (`"ok"` or `"error"`) parsed in `scripts/notify_discord.py` (defaults to `"error"` if unset).
    - `RUN_URL`: Hyperlink pointing to the workflow execution run URL, injected into Discord alert payloads. Optional.
    - `GITHUB_OUTPUT`: Local/runner path to step outputs in GitHub Actions environments. Used in `scripts/yahoo_health_check.py` to write `result=ok` or `result=error`.
    - `GEMINI_API_KEY`: API key for Google Gemini model evaluation in `scripts/quality_eval_agent.py`. Mandatory when executing the evaluation agent.
    - `GEMINI_MODEL`: Gemini model identifier in `scripts/quality_eval_agent.py` (defaults to `gemini-3.1-pro-preview` in `finances-data`, whereas `core-lib` standardizes on `gemini-2.5-flash`). Optional.
  - Acceptance Criteria: Create and commit `.env.example` documenting all 6 variables with clear usage descriptions and default values.

- [x] **Missing Local Runtime Artifacts & Storage Directories**:
  - Missing local runtime directories expected by scripts and workflows:
    - `logs/`: `yahoo_bot.yml` uploads `logs/yahoo_monitor.log` upon failure, but `scripts/yahoo_health_check.py` does not initialize or configure file logging to `logs/yahoo_monitor.log`. Local executions fail if the directory does not exist or logging is not configured.
    - `reports/`: Created dynamically by `scripts/quality_eval_agent.py` (`reports/validation_gap_report.md`), but untracked in source control.
  - Acceptance Criteria: Add `.gitkeep` or automated `mkdir(exist_ok=True)` guards across logging/reporting utilities.

- [x] **Gaps in `.gitignore` vs Benchmark (`core-lib`)**:
  - Inspecting `finances-data/.gitignore` against `core-lib/.gitignore` reveals critical missing ignore patterns:
    - Missing environment & secret files: `.env`, `.env.*`, `!.env.example`, `secrets/`.
    - Missing local database files: `*.db`, `*.sqlite`, `*.sqlite3`.
    - Missing coverage artifacts: `.coverage`, `htmlcov/`.
    - Missing cache directories: `.ruff_cache/`.
    - Missing IDE paths: `.vscode/`.
    - Missing state directories: `reports/` (present in tree but not ignored in `.gitignore`).
  - Acceptance Criteria: Align `.gitignore` line-by-line with `core-lib`, preventing accidental commits of local `.env` secrets, coverage databases, and cache folders.

- [x] **Strict Environment Variable Validation, Local Runners, and systemd Scheduling**:
  - Previously, scripts silently fell back or exited with 0 when `INFRA_ALERTS_DISCORD_WEBHOOK` or other credentials were unset. Execution context depended implicitly on GitHub Actions runtime variables (`RUN_URL`).
  - Implemented `finances_data/config.py` resolving all credentials relative to `CONFIG_DIR` (defaulting to `~/.config`), explicit validation raising `ValueError` or `RuntimeError` naming the missing variable or resolved path under `CONFIG_DIR` without silent fallbacks, autonomous local run identifiers, local runners for Yahoo Finance and JustETF with file and console logging, and `systemd` user units (`*.service` and `*.timer`) for weekly Monday 20:00 UTC execution.
  - Acceptance Criteria: Provide centralized path resolution, enforce strict error handling on missing credentials, provide systemd user templates and Makefile targets, and verify test coverage.

- [x] **Migration to Local Runners and Obsidian Health Reports (`OBSIDIAN_DEV_DIR`)**:
  - Centralized weekly canary execution onto local runners and systemd user services, deleting redundant remote GitHub Actions workflows (`just_etf_bot.yml`, `yahoo_bot.yml`) and obsolete step-output code (`GITHUB_OUTPUT`, `_write_github_output()`).
  - Implemented strict `OBSIDIAN_DEV_DIR` resolution in `finances_data/config.py` raising `ValueError` when unset and `FileNotFoundError` when target parent directories do not exist.
  - Updated `scripts/yahoo_health_check.py` and `scripts/just_etf_health_check.py` to append structured Markdown reports (`${OBSIDIAN_DEV_DIR}/finances-data/yahoo-monitor.md` and `${OBSIDIAN_DEV_DIR}/finances-data/just-etf-monitor.md`) containing UTC timestamp, host identifier, target symbol/ISIN, outcome status, error type, clear summary, and full formatted traceback on error.
  - Updated Discord notifications to reference runner hostname and Obsidian report files (`dev/finances-data/yahoo-monitor.md` / `dev/finances-data/just-etf-monitor.md`).
  - Acceptance Criteria: Delete legacy canary workflows, purge `GITHUB_OUTPUT` references from scripts, `.env.example`, and test suites, configure `OBSIDIAN_DEV_DIR` in systemd units, and achieve 100% test coverage for new report behaviors.

---

## 2. Bugs & Code Fragilities

- [x] **Violation of Logging Standard — Ad-hoc `print()` and Unconfigured Logging in `scripts/`**:
  - `finances-data` completely bypasses `core_lib.logger` across its scripts, relying on raw `print()` statements:
    - `scripts/notify_discord.py`: Lines 19, 31, 33 use `print()`.
    - `scripts/yahoo_health_check.py`: Lines 24, 36, 42, 48, 54 use `print()`.
    - `scripts/quality_eval_agent.py`: Lines 21, 54, 61, 87, 94, 111, 114, 117 use `print()`.
  - Furthermore, `yahoo_bot.yml` attempts to upload `logs/yahoo_monitor.log` on failure, but `scripts/yahoo_health_check.py` never writes to a log file or configures a file logger.
  - Acceptance Criteria: Replace operational `print()` calls in `scripts/` with `core_lib.logger` (`get_logger`, `info`, `warning`, `error`, `exception`), configuring an operational file handler writing to `logs/yahoo_monitor.log` where expected by CI artifacts.

- [x] **Deprecated `google-generativeai` SDK in `quality_eval_agent.py` and `pyproject.toml`**:
  - `scripts/quality_eval_agent.py` imports deprecated `google.generativeai as genai` (line 14) and specifies `model_name = os.environ.get("GEMINI_MODEL", "gemini-3.1-pro-preview")`.
  - `pyproject.toml` declares `"google-generativeai>=0.4"` under optional dev dependencies.
  - In `core-lib`, `scripts/quality_eval_agent.py` and `pyproject.toml` were modernized to the official Google GenAI SDK (`from google import genai`) with `"google-genai>=0.1.1"` and default model `"gemini-2.5-flash"`.
  - Acceptance Criteria: Migrate `scripts/quality_eval_agent.py` to `google-genai`, update `pyproject.toml` dependencies, and align default `GEMINI_MODEL` with `core-lib`.

- [x] **Hardcoded Rate-Limit Sleep & Timeout Fragility in `JustETFClient`**:
  - In `finances_data/just_etf/just_etf_client.py` (lines 75-78):
    ```python
    if response.status_code == 429:
        retry_after: int = int(response.headers.get("Retry-After", 60))
        time.sleep(retry_after)
        response = self.session.get(url, timeout=self.timeout)
    ```
    If JustETF returns a 429 without a `Retry-After` header or with an excessively high duration (e.g., 3600), the thread blocks synchronously for 60+ seconds.
    If the subsequent retry also returns 429, no further retry occurs, and `response.status_code != 200` raises `JustETFScrapeError`.
    Furthermore, non-numeric `Retry-After` headers (e.g., HTTP date format `Wed, 21 Oct 2026 07:28:00 GMT`) will trigger an unhandled `ValueError` when calling `int(...)`.
  - Acceptance Criteria: Add safe parsing for `Retry-After` (handling non-numeric/date formats and capping maximum sleep backoff to e.g. 10s) and incorporate retry attempts within a bounded loop.

- [x] **Unhandled Exceptions & Missing Validation in Metadata Conversion**:
  - In `finances_data/just_etf/just_etf_client.py` (lines 144-159):
    `_parse_fund_metadata()` relies on `with contextlib.suppress(ValueError):` for `fund_size_eur_m`, `holdings_count`, and `volatility_1y_pct`.
    If parsing fails due to unexpected formatting, fields silently default to `None` with zero diagnostic logging, masking upstream DOM structure changes.
  - In `finances_data/yahoo_finance/yahoo_finance_client.py` (lines 40-45):
    `latest_row: Any = history.iloc[-1]` assumes history is non-empty after checking `if history.empty:`. However, if history returns columns with `NaN` or unaligned dates, `price` is returned as `None` or raises `YahooFinanceError("Invalid or missing close price...")` without capturing underlying ticker currency context.
  - Acceptance Criteria: Add explicit debug/warning logs via `core_lib.logger` when fallback suppressions occur, and enrich exception messages with ticker metadata.

- [x] **Broad `Any` Typing and Pandas Type Erasure in Yahoo Finance Client**:
  - In `finances_data/yahoo_finance/yahoo_finance_client.py`:
    `t.info` and `t.history(period="1d")` return untyped `Any` structures (`history: Any`, `latest_row: Any`, `info: dict[str, Any]`).
    `info.get(...)` accesses are repeated without typed dictionary contracts or data schema wrappers.
  - In `pyproject.toml`, `[[tool.mypy.overrides]]` disables type checking for `yfinance.*` and `bs4.*` with `ignore_missing_imports = true`, leaving data transformations weakly checked.
  - Acceptance Criteria: Introduce structural typing protocols or `TypedDict` representations for `yfinance` response payloads, eliminating untyped attribute access.

- [x] **Missing Domain Range Bounds on Financial Data Models**:
  - In `data/models.py`:
    `Holding`, `SectorExposure`, and `CountryExposure` accept negative weights or weights exceeding 100% (e.g., `Holding(weight_pct=-15.0)` or `SectorExposure(weight_pct=150.0)`).
    `Quotation` and `ETFMarketData` accept negative prices or volume figures without validation.
  - Acceptance Criteria: Add invariant validation in model factories (`from_dict` and `__post_init__` checks) asserting `0.0 <= weight_pct <= 100.0` and `price >= 0.0`.

- [x] **Migration from `TODO.md` — Workflow Scheduling Alignment**:
  - `TODO.md` specified:
    - `workflows should run on Thursdays`
    - `**Item 3:** Analyze quality report from AI Agent`
    - `Create development guide and quality gates for automation agents`
  - In `finances-data/.github/workflows/yahoo_bot.yml`, the cron is currently set to Mondays (`cron: '0 8 * * 1'`).
  - `.github/workflows/just_etf_bot.yml` has no `schedule` trigger configured at all (only `push` on paths and `workflow_dispatch`).
  - Acceptance Criteria: Update `yahoo_bot.yml` and add scheduled execution to `just_etf_bot.yml` on Thursdays (`0 8 * * 4`). Consolidate the findings from `reports/validation_gap_report.md` into backlog tasks, and document guidelines for automation agent execution.

---

## 3. Test Coverage Gaps

- [x] **Absence of Real / Recorded Integration Tests (0% Integration Coverage)**:
  - Both `test_just_etf.py` and `test_yahoo_finance.py` rely entirely on `unittest.mock` (`unittest.mock.patch` of `requests.Session.get` and `yfinance.Ticker`).
  - There are zero tests running against live endpoints, recorded VCR cassettes (`pytest-recording` / `vcrpy`), or real HTTP DOM pages.
  - Changes in JustETF DOM markup or Yahoo Finance API field definitions pass the entire unit test suite undetected.
  - Acceptance Criteria: Introduce integration test fixtures with recorded cassettes or loopback HTTP servers validating real transport serialization, headers, and response formats.

- [x] **Missing Functional Live Canary for JustETF**:
  - `scripts/yahoo_health_check.py` acts as a live canary for Yahoo Finance in CI (`yahoo_bot.yml`), but no equivalent live check exists for JustETF.
  - `.github/workflows/just_etf_bot.yml` merely runs mocked unit tests on push.
  - Acceptance Criteria: Create `scripts/just_etf_health_check.py` fetching a benchmark ETF (e.g., `IE00B4L5Y983`) against the live website, validating holdings, sectors, and TER parsing, and integrate it into `just_etf_bot.yml`.

- [x] **Decoy DOM Heuristic Vulnerabilities in Scraper Tests**:
  - `tests/test_just_etf.py` tests fallback table selectors using isolated, single-table HTML snippets.
  - If a live JustETF page includes disclaimer tables, advertisement banners, or other non-holding tables containing the word "Holdings" prior to the actual table, heuristic parsing could bind to the wrong element.
  - Acceptance Criteria: Add integration/unit test fixtures featuring complex multi-table HTML structures with decoy tables to verify robust parser disambiguation.

- [x] **Test Coverage for Canary and Automation Scripts (`scripts/`)**:
  - Automation scripts (`notify_discord.py`, `quality_eval_agent.py`, `yahoo_health_check.py`, `just_etf_health_check.py`) lack isolated unit tests verifying status codes, environment fallbacks, Discord error handling, and artifact generation.
  - Acceptance Criteria: Add `tests/test_scripts.py` exercising canary scripts with mocked HTTP responses, environment variable matrices, and failure branches.

---

## 4. Tooling, CI/CD & Repository Alignment with core-services

- [x] **`Makefile` Discrepancies and Missing Targets**:
  - Compared to `core-lib/Makefile`:
    - `finances-data/Makefile` uses naked `python3 -m pip install` and system `python3` instead of a contained virtual environment (`.venv/bin/python3`, `.venv/.installed` stamp).
    - Missing `validate-audit` target: `core-lib` enforces AUDIT.md integrity and sync checks via `make validate-audit` and `scripts/validate_audit_sync.py`.
    - Inconsistent workflow run targets: `Makefile` in `finances-data` targets `.github/just_etf_bot.yml` and `.github/yahoo_bot.yml` (missing `workflows/` directory in path, which breaks `act` execution).
    - Missing `clean-venv` target.
  - Acceptance Criteria: Modernize `Makefile` with `.venv` isolation, `.installed` stamp, `validate-audit`, and corrected `act` paths matching `core-lib`.

- [x] **CI Workflow Configuration Drift (`.github/workflows/ci.yml`)**:
  - In `finances-data/.github/workflows/ci.yml`:
    - Missing `permissions: contents: read` block.
    - Lint and type check steps run only against `finances_data` (`ruff check finances_data`, `mypy finances_data`), ignoring `data/`, `scripts/`, and `tests/`.
    - Missing AUDIT.md validation step (`python scripts/validate_audit_sync.py --enforce-sync`).
  - Acceptance Criteria: Update `ci.yml` to specify explicit permissions, inspect `finances_data data scripts test`, and run AUDIT synchronization checks.

- [x] **Missing AUDIT Integrity & Sync Script (`scripts/validate_audit_sync.py`)**:
  - `core-lib` includes `scripts/validate_audit_sync.py` to ensure that `AUDIT.md` maintains required section headers, valid checkbox syntax, and is updated whenever monitored paths are changed.
  - `finances-data` currently lacks this validation script and its accompanying test suite (`tests/test_validate_audit_sync.py`).
  - Acceptance Criteria: Introduce `scripts/validate_audit_sync.py` and unit tests in `finances-data`, configured to monitor `finances_data/`, `data/`, `scripts/`, `pyproject.toml`, and `.github/workflows/`.

- [x] **`pyproject.toml` Tooling Alignment & Dependency Tightening**:
  - In `finances-data/pyproject.toml`:
    - `name = "finances-data"` (uses hyphen), but `core_lib` is declared as `jopedro-core-lib>=0.2.0`.
    - `[tool.mypy]` specifies `files = ["finances_data", "data"]`, omitting `scripts` and `test`.
    - `[tool.ruff.lint]` select only `["E", "F", "I", "UP"]`, whereas enforcing print rules (`"T20"`) or bug detection (`"B"`) would safeguard logger standards.
    - Test directory naming convention: `tests/` is used instead of standard `tests/` used in `core-lib`.
  - Acceptance Criteria: Align `pyproject.toml` tool configuration, expand mypy/ruff inspection coverage, and evaluate standardizing directory naming to `tests/`.

- [x] **Strict Type Checking on `scripts.quality_eval_agent` and Python 3.11 Version Alignment in `pyproject.toml`**:
  - In `pyproject.toml`, `[[tool.mypy.overrides]]` currently sets `ignore_errors = true` for `scripts.quality_eval_agent`, masking type issues in that module.
  - `requires-python` (`>=3.10`), `[tool.ruff] target-version` (`py310`), and `[tool.mypy] python_version` (`3.10`) remain at `3.10` while CI workflows run on Python `3.11`.
  - Acceptance Criteria: Remove `ignore_errors = true` on `scripts.quality_eval_agent` once type annotations are verified, and align Python target versions in `pyproject.toml` with the `3.11` runtime environment.

- [x] **Packaging Namespace Isolation, Public Registry Removal, and Systemd Path Portability**:
  - Refactored top-level `data/` package into `finances_data/models.py` and `finances_data/common/constants.py`, removing `data*` from `pyproject.toml` to prevent global namespace pollution and shadowing in consumer projects.
  - Cleanly exported domain models and clients in `finances_data/__init__.py`.
  - Removed `.github/workflows/publish.yml` to prevent accidental public PyPI releases, ensuring private distribution boundaries.
  - Hardened `.gitignore` with `*.db` and `*.sqlite*` patterns, and added `pip-audit` vulnerability scanning to `.github/workflows/ci.yml`.
  - Upgraded build requirements and CI setup to `setuptools>=84.1.0` to eliminate CVEs `GHSA-xmj3-9gf7-h52w` and `PYSEC-2026-3447`.
  - Fixed hardcoded user home path in `systemd/finances-services-just-etf.service` to `%h`, ensuring full unit portability across user environments.

- [x] **Dependency Modernization, CI Core-Lib Isolation, and Test Environment Hermeticity**:
  - Aligned `pyproject.toml` to depend directly on `core-lib` without obsolete `jopedro-core-lib` package pins.
  - Hardened `.github/workflows/ci.yml` by checking out `jopedro-labs/core-lib` and installing it in editable mode prior to project dependencies, preventing unintended package resolution from public PyPI.
  - Secured test suite isolation in `tests/test_config.py` and `tests/test_scripts.py` by purging host environment variables (`CORE_LIB_CONFIG_DIR`, `DISCORD_ENV_PATH`, `GEMINI_ENV_PATH`) and binding `CONFIG_DIR` to temporary paths across all credential-loading test cases.
  - Updated `pip-audit` execution with `--local` flag to isolate checks to project virtual environments.

- [x] **Private Core-Lib Authentication in CI (`CORE_LIB_READ_TOKEN`)**:
  - In `.github/workflows/ci.yml`, the checkout step for `jopedro-labs/core-lib` previously attempted fallback to `secrets.CORE_LIB_TOKEN || secrets.GITHUB_TOKEN`, causing HTTP 404 errors when cloning the private dependency repository in CI runners.
  - Updated the checkout step to use `token: ${{ secrets.CORE_LIB_READ_TOKEN }}` and ensured the installation step installs `./core-lib` with required `[gdrive]` extras in editable mode prior to installing `finances-data[dev]`.
  - Documented the `CORE_LIB_READ_TOKEN` repository secret (fine-grained PAT with `Contents: Read` access to `jopedro-labs/core-lib`) in `README.md`.
  - Acceptance Criteria: Configure `CORE_LIB_READ_TOKEN` in CI workflow checkout, install `core-lib[gdrive]` in editable mode, document repository secret in `README.md`, and pass `validate_audit_sync.py --enforce-sync`.

- [x] **Audit Remediation Pass (Reliability, Serialization, CI Sync, Privacy & Docs)**:
  - Fixed 100x scaling bug on `fiftyTwoWeekChangePercent` and `dividendYield`, guarded non-dict `t.info`, and wrapped model `ValueError` in `YahooFinanceError`.
  - Fixed `ETFMarketData.from_dict()` round-trip (`native_currency` / `currency`), added `math.isfinite()` and non-blank string validation, guarded `ETFDetails.from_dict()` collections, and added `from_dict()` to `Quotation` and `StockDetails`.
  - Eliminated double HTTP 429 retry loop in `JustETFClient`, validated/stripped ISIN via `params={"isin": ...}`, and added `close()` / context manager support.
  - Hardened `scripts/validate_audit_sync.py` to retry `origin/<base_ref>` and fail closed on git errors, with `fetch-depth: 0` in `.github/workflows/ci.yml`.
  - Aligned Gemini credentials default path (`credentials/api.env`), fixed whitespace `DISCORD_ENV_PATH` and empty-key `parse_env_file()` edge cases, deduplicated canary runners via `scripts/canary_common.py`, replaced hardcoded personal vault names in `systemd/*.service` and `README.md`, and reconciled documentation.

- [x] **`the-sentinel` Audit Integration & Root-Level Reports**:
  - Added `sentinel-baseline.toml` pinned to Python `3.14` to match `pyproject.toml` and
    `.github/workflows/ci.yml`, aligned under `[tool.the_sentinel]`.
  - Added `make audit` and `make audit-with-report` targets to `Makefile` with deterministic
    `SENTINEL` resolution (override -> `.venv/bin/the-sentinel` ->
    `../the-sentinel/.venv/bin/the-sentinel` -> `PATH`), fail-closed exit `2` on missing binary or
    empty reports, and root-level `./audit-report.json` / `./audit-report.md` output.
  - Added offline tests in `tests/test_makefile_audit.py`, aligned `pyproject.toml` package
    metadata (`license`, `authors`, `classifiers`), and updated `README.md` and
    `scripts/validate_audit_sync.py`.

- [x] **Public Export Preparation (`finances-services`, `core-services`, Python 3.14 & CI Pinning)**:
  - Untracked local-path audit reports (`audit-report.json`, `audit-report.md`, and stale
    `reports/validation_gap_report.md`), added `audit-report.*` to `.gitignore`, and scrubbed
    hardcoded user paths from `AUDIT.md`.
  - Standardized repository, packaging, Makefile, systemd unit, script, test, and documentation
    references to `finances-services` and `core-services` on Python `3.14`, migrating Python
    imports from `core_lib` to `core_services`.
  - Hardened `.github/workflows/ci.yml` with 40-char commit SHA pins for GitHub Actions, pinned
    Gitleaks `v8.30.1` with SHA256 verification, and `jopedro-labs/core-services` checkout.
  - Updated `README.md` and module documentation to reflect Python `3.14`, `finances-services`,
    `core-services` / `core_services`, and organization-level `LICENSE`/`SECURITY.md` inheritance.
  - Renamed the importable Python package from `finances_data/` to `finances_services/` and
    updated all internal imports, mocks/patches, packaging, CI, `Makefile`, scripts, tests, and
    documentation accordingly.