# finances-services

![Python 3.14+](https://img.shields.io/badge/python-3.14+-3776AB?style=flat-square&logo=python&logoColor=white)
![Version](https://img.shields.io/badge/version-0.1.0-58a6ff?style=flat-square)
![CI](https://github.com/jopedro-labs/finances-services/actions/workflows/ci.yml/badge.svg?branch=main)
![License](https://img.shields.io/badge/license-MIT-607D8B?style=flat-square)
<br />
![Linter](https://img.shields.io/badge/linter-Ruff-000000?style=flat-square&logo=ruff&logoColor=white)
![Type Check](https://img.shields.io/badge/types-mypy%20strict-2A6DB2?style=flat-square&logo=python&logoColor=white)
![Tests](https://img.shields.io/badge/tests-pytest-0A9EDC?style=flat-square&logo=pytest&logoColor=white)
![GNU Make](https://img.shields.io/badge/env-GNU%20Make-active?style=flat-square&logo=gnu-make&logoColor=white)
![Gemini AI](https://img.shields.io/badge/Gemini_AI-8E75B2?style=flat-square&logo=googlegemini&logoColor=white)
<br />
![Security](https://img.shields.io/badge/security-Bandit-D97706?style=flat-square&logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/deps-pip--audit-2563EB?style=flat-square&logo=pypi&logoColor=white)
![Secrets](https://img.shields.io/badge/secrets-Gitleaks-DC2626?style=flat-square&logo=git&logoColor=white)

Python client library for financial market data (`finances_services` package). Provides an ETF
scraper for JustETF and a market data client for Yahoo Finance, with immutable domain models,
`core-services` (`core_services`) integration, and autonomous code quality evaluation tools.

---

## Installation

Requires Python 3.14+ and the companion [`core-services`](https://github.com/jopedro-labs/core-services)
package (providing `core_services` logging and Discord utilities).

```bash
# Editable install (after installing core-services)
pip install -e .

# With dev dependencies (pytest, pytest-cov, ruff, mypy, bandit, pip-audit, google-genai)
pip install -e ".[dev]"
```

Or via GNU Make (installs sibling `../core-services[gdrive]` or `./core-services[gdrive]` when
present):

```bash
make install
```

---

## Repository Structure

```text
finances-services/
├── .gemini/
│   └── QUALITY_AGENT.MD              # Quality assurance spec and audit guidelines
├── .github/
│   └── workflows/
│       └── ci.yml                    # Python 3.14 CI: ruff, mypy, pytest, bandit, pip-audit
├── finances_services/
│   ├── common/
│   │   └── constants.py              # Country alias maps and normalization constants
│   ├── models.py                     # Immutable domain models (Quotation, Holding, etc.)
│   ├── config.py                     # Centralized CONFIG_DIR and credential path resolution
│   ├── just_etf/
│   │   ├── just_etf_client.py        # JustETF scraper with 3-tier DOM fallback & backoff
│   │   └── readme.md                 # JustETF module documentation
│   └── yahoo_finance/
│       ├── yahoo_finance_client.py   # Typed wrapper over yfinance for quotes & fundamentals
│       └── readme.md                 # Yahoo Finance module documentation
├── logs/                             # Runtime logs for canary health checks (gitignored)
├── reports/                          # Quality assessment and audit reports (gitignored)
├── scripts/
│   ├── canary_common.py              # Shared logging, Obsidian report, and Discord helpers
│   ├── just_etf_health_check.py      # Live canary health check for JustETF scraper
│   ├── notify_discord.py             # Discord webhook notification helper
│   ├── quality_eval_agent.py         # Autonomous AI code quality and gap analysis auditor
│   ├── validate_audit_sync.py        # Structural validator and sync guard for AUDIT.md
│   └── yahoo_health_check.py         # Live canary health check for Yahoo Finance API
├── systemd/                          # systemd user unit definitions (*.service, *.timer)
├── tests/                            # Pytest test suite
├── .env.example                      # Environment configuration template
├── AUDIT.md                          # Codebase audit, technical debt, and backlog tracker
├── Makefile                          # Development, linting, testing, audit, canary targets
├── pyproject.toml                    # Package metadata, deps, ruff, mypy, pytest config
└── sentinel-baseline.toml            # the-sentinel baseline profile pinned to Python 3.14
```

---

## Modules & Usage

### `finances_services.just_etf`

HTTP scraper for [JustETF](https://www.justetf.com). Fetches ETF profiles by ISIN using
BeautifulSoup with a 3-level DOM fallback strategy per parser. Includes safe `Retry-After`
parsing (integers and HTTP-dates, capped at 10s) and bounded retries on HTTP 429 and transient
5xx errors (`500`, `502`, `503`, `504`).

```python
from finances_services.just_etf import JustETFClient

with JustETFClient() as client:
    etf = client.get_etf_details("IE00B4L5Y983")  # iShares Core MSCI World

print(etf.ter_pct)             # 0.2
print(etf.fund_size_eur_m)     # e.g. 80000.0
print(etf.holdings[0].name)    # e.g. "Apple Inc."
print(etf.holdings[0].weight_pct)
```

Returns `ETFDetails` with:
- `holdings` — top holdings with name, ISIN, weight % (bounded between 0.0 and 100.0)
- `sector_breakdown` — sector weights
- `country_breakdown` — country weights with canonical name mapping
- `ter_pct`, `fund_size_eur_m`, `inception_date`, `replication`, `distribution_policy`,
  `index_name`, `fund_currency`, `volatility_1y_pct`, `holdings_count`

---

### `finances_services.yahoo_finance`

Client over `yfinance` for fetching live quotes, stock fundamentals, and ETF market data,
equipped with typed dictionary schemas (`YahooTickerInfo`, `YahooHistoryRow`), currency
validation, and sanitized float conversions.

```python
from finances_services.yahoo_finance import YahooFinanceClient

client = YahooFinanceClient()

# Live market quote
quote = client.get_quotation("IWDA.AS")
print(quote.price, quote.currency)

# Stock fundamentals (~34 fields)
stock = client.get_stock_details("AAPL")
print(stock.pe_ratio, stock.sector, stock.dividend_yield_pct)

# ETF market data — price, NAV, moving averages, volume
etf = client.get_etf_market_data("IWDA.AS")
print(etf.fifty_two_week_high, etf.two_hundred_day_average)
```

---

### `finances_services.models`

Immutable domain dataclasses (`frozen=True, slots=True`) shared across both clients, enforcing
semantic domain invariants (non-negative finite prices and percentage bounds):

| Class | Purpose | Domain Invariants |
|---|---|---|
| `Quotation` | Price, currency, timestamp for a ticker | `price >= 0.0`, `native_price >= 0.0` |
| `Holding` | ETF holding — name, ISIN, weight % | `0.0 <= weight_pct <= 100.0` |
| `SectorExposure` | Sector name + weight % | `0.0 <= weight_pct <= 100.0` |
| `CountryExposure` | Country name + weight % | `0.0 <= weight_pct <= 100.0` |
| `ETFMarketData` | ETF price, NAV, moving averages, volume | `price >= 0.0`, `nav_price >= 0.0` |
| `StockDetails` | ~34 fundamental metrics and ratios | Type-safe conversions, null/nan guards |
| `ETFDetails` | Full ETF profile: holdings + metadata | Structured container with dict export |

---

## Health-Check Canary Scripts & Local Obsidian Reports

Scheduled canaries detect third-party API drift, JustETF DOM structure shifts, and anti-scraping
challenges. Workflows run on local systemd user services, writing Markdown reports to Obsidian
(`OBSIDIAN_DEV_DIR`).

### GitHub Actions Workflows

- **`ci.yml`**: Runs on Python 3.14 with commit-SHA-pinned actions, verifying `ruff`, `mypy`,
  `pytest`, `bandit`, `pip-audit`, pinned Gitleaks (`v8.30.1` with SHA256 verification), and
  `AUDIT.md` synchronization via `scripts/validate_audit_sync.py --enforce-sync`
  (`fetch-depth: 0`). Checks out and installs public
  [`jopedro-labs/core-services`](https://github.com/jopedro-labs/core-services)
  (`core-services[gdrive]`) in editable mode.

### Running Canaries Locally via Make

```bash
# Execute JustETF live canary runner locally
make just-etf-local-bot

# Execute Yahoo Finance live canary runner locally
make yahoo-local-bot
```

### Obsidian Health Reports

Each execution appends a structured Markdown report entry into your Obsidian vault:
- `${OBSIDIAN_DEV_DIR}/finances-services/yahoo-monitor.md`: Tracks `IWDA.AS` quote retrieval.
- `${OBSIDIAN_DEV_DIR}/finances-services/just-etf-monitor.md`: Tracks `IE00B4L5Y983` scraping.

Each entry records UTC timestamp, host identifier, target identifier, execution status (`OK` or
`ERROR`), concise summary, and a formatted traceback block on failure.

---

## Configuration & Strict Environment Resolution (`CONFIG_DIR` & `OBSIDIAN_DEV_DIR`)

Configuration resolves through `finances_services.config` relative to `CONFIG_DIR` (or
`CORE_SERVICES_CONFIG_DIR`) and strict vault resolution via `OBSIDIAN_DEV_DIR`.

### Base Configuration & Relative Paths

| Variable | Path Relative to `CONFIG_DIR` / Absolute | Notes |
|:---|:---|:---|
| `CONFIG_DIR` | `.` | Base directory (defaults to `~/.config`) |
| `CORE_SERVICES_CONFIG_DIR` | `.` | Optional override taking precedence over `CONFIG_DIR` |
| `DISCORD_ENV_PATH` | `credentials/discord/discord.env` | Loads `INFRA_ALERTS_DISCORD_WEBHOOK` |
| `GEMINI_ENV_PATH` | `credentials/api.env` | Loads `GEMINI_API_KEY` and `GEMINI_MODEL` |
| `OBSIDIAN_DEV_DIR` | Absolute or `~` path | Path to Obsidian dev directory |

### Strict Error Validation (No Silent Fallbacks)

- **Strict Obsidian Dev Directory**: `OBSIDIAN_DEV_DIR` must point to an existing directory or
  a directory whose parent exists. Missing values raise `ValueError`; missing parents raise
  `FileNotFoundError`.
- **Mandatory Webhooks in Notifiers**: `scripts/notify_discord.py` requires
  `INFRA_ALERTS_DISCORD_WEBHOOK`, raising `ValueError` when absent.
- **Explicit Credential Paths**: If `DISCORD_ENV_PATH` or `GEMINI_ENV_PATH` is explicitly set
  but points to a non-existent file, `RuntimeError` is raised.
- **Strict Gemini Credentials**: `finances_services.config.load_gemini_credentials()` loads
  `GEMINI_API_KEY` and `GEMINI_MODEL` strictly from `${CONFIG_DIR}/credentials/api.env` (or
  `GEMINI_ENV_PATH`), with no fallback to process env vars or hardcoded models.
- **Actionable Host & Report Alerting**: Discord alerts reference the runner hostname and
  `dev/finances-services/yahoo-monitor.md` / `dev/finances-services/just-etf-monitor.md`.

---

## Local Runners & `systemd` User Units

Unit definitions in `systemd/` schedule weekly canaries on Mondays at 20:00 UTC
(`OnCalendar=Mon *-*-* 20:00:00 UTC`):

| File | Type | Description |
|---|---|---|
| `systemd/finances-services-yahoo.service` | `oneshot` | Runs `scripts/yahoo_health_check.py` |
| `systemd/finances-services-yahoo.timer` | Timer | Weekly Monday 20:00 UTC schedule |
| `systemd/finances-services-just-etf.service` | `oneshot` | Runs `scripts/just_etf_health_check.py` |
| `systemd/finances-services-just-etf.timer` | Timer | Weekly Monday 20:00 UTC schedule |

Units use `%h` for portability, running from `.venv` with `CONFIG_DIR=%h/.config`, placeholder
`OBSIDIAN_DEV_DIR=%h/Obsidian/vault/dev`, and optional overrides via
`EnvironmentFile=-%h/.config/finances-services/canary.env`.

### Installation & Lifecycle Management

```bash
# 1. Install units to ~/.config/systemd/user/ and reload daemon
make systemd-install

# 2. Enable and start timers immediately
make systemd-enable

# 3. Verify status of active timers and services
make systemd-status

# 4. Disable and stop timers
make systemd-disable
```

### Inspecting Logs & Health Runs

```bash
# Real-time systemd journal logs
journalctl --user -u finances-services-yahoo.service -n 50 -f
journalctl --user -u finances-services-just-etf.service -n 50 -f

# Local fallback file logs
tail -f logs/yahoo_monitor.log
tail -f logs/just_etf_monitor.log
```

---

## Autonomous Quality Assurance & Test Gap Evaluation Agent

`scripts/quality_eval_agent.py` uses Google GenAI (`google-genai` SDK) to inspect the repository
against `.gemini/QUALITY_AGENT.MD` across 5 pillars (Unit Tests, Integration Tests, Static Code
Analysis, Mutation Testing Readiness, Black-Box Verification).

```bash
make quality-eval-agent
```

Configure `GEMINI_API_KEY` and `GEMINI_MODEL` in `${CONFIG_DIR}/credentials/api.env` (or via
`GEMINI_ENV_PATH`). Output is written to `reports/quality_agent_report.md` (gitignored).

---

## AUDIT.md & Governance Conventions

`AUDIT.md` tracks technical debt, bugs, and remediation history and is validated by
`scripts/validate_audit_sync.py`:

- **Structural Integrity**: Enforces header formatting, checkbox syntax, and required sections.
- **Change Synchronization**: Changes to `finances_services/`, `scripts/`, `tests/`,
  `pyproject.toml`, `sentinel-baseline.toml`, or `.github/workflows/` require an `AUDIT.md`
  update (or `BYPASS_AUDIT_SYNC=1`).

### `the-sentinel` Governance Audits

`Makefile` exposes `make audit` and `make audit-with-report` using `sentinel-baseline.toml`
(pinned to Python `3.14`). `SENTINEL` resolves in deterministic order: explicit `SENTINEL=...`
override, `.venv/bin/the-sentinel`, `../the-sentinel/.venv/bin/the-sentinel`, and `PATH`
(failing closed with exit code `2` if missing). `make audit-with-report` writes gitignored
`./audit-report.json` and `./audit-report.md` locally.

---

## Development Commands

| Command | Description |
|---|---|
| `make help` | Show all available Make targets |
| `make venv` | Create local `.venv` virtual environment |
| `make install` | Install companion `core-services` (if present) and `[dev]` extras |
| `make format` | Auto-fix safe Ruff lint issues and format code |
| `make lint` | Check code with Ruff (`check` and `format --check`) |
| `make typecheck` | Type-check codebase with Mypy in strict mode |
| `make security` | Run Bandit (`-ll`) and `pip-audit` security scans |
| `make test` | Run pytest suite with terminal coverage report |
| `make validate-audit` | Verify `AUDIT.md` syntax and synchronization status |
| `make audit` | Run `the-sentinel` audit with `sentinel-baseline.toml` |
| `make audit-with-report` | Run `the-sentinel` audit and write local `audit-report.*` |
| `make check` | Run `lint`, `typecheck`, `test`, and `validate-audit` |
| `make quality-eval-agent` | Run autonomous AI quality auditor |
| `make just-etf-local-bot` | Run live JustETF canary check locally |
| `make yahoo-local-bot` | Run live Yahoo Finance canary check locally |
| `make systemd-install` | Install systemd user unit files to `~/.config/systemd/user/` |
| `make systemd-enable` | Enable and start systemd canary timers |
| `make systemd-disable` | Disable and stop systemd canary timers |
| `make systemd-status` | Inspect status of systemd timers and services |
| `make systemd-check` | Verify existence of all systemd unit definitions |
| `make clean` | Remove caches and build artifacts |
| `make clean-venv` | Remove `.venv` directory |

---

## License & Security

This repository inherits its **MIT License** (`LICENSE`) and security disclosure policy
(`SECURITY.md`) from the [`jopedro-labs`](https://github.com/jopedro-labs) organization defaults
(`jopedro-labs/.github`).

Maintained by **João Pedro** ([@JoPedro15](https://github.com/JoPedro15)).
