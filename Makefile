SHELL := /bin/bash
.SHELLFLAGS := -eu -o pipefail -c

VENV := .venv
PYTHON := $(VENV)/bin/python
PIP := $(VENV)/bin/pip
RUFF := $(VENV)/bin/ruff
MYPY := $(VENV)/bin/mypy
PYTEST := $(VENV)/bin/pytest
BANDIT := $(PYTHON) -m bandit
SENTINEL ?= $(firstword \
	$(wildcard $(VENV)/bin/the-sentinel) \
	$(wildcard ../the-sentinel/.venv/bin/the-sentinel) \
	$(shell command -v the-sentinel 2>/dev/null))
SENTINEL_BASELINE ?= sentinel-baseline.toml
AUDIT_REPORT_DIR ?= .
AUDIT_REPORT_JSON := $(AUDIT_REPORT_DIR)/audit-report.json
AUDIT_REPORT_MD := $(AUDIT_REPORT_DIR)/audit-report.md
SYSTEMD_USER_DIR := $(HOME)/.config/systemd/user

.PHONY: help venv install format lint typecheck security test validate-audit check \
	audit audit-with-report \
	quality-eval-agent just-etf-local-bot yahoo-local-bot \
	systemd-install systemd-enable systemd-disable systemd-status systemd-check \
	clean clean-venv

help:
	@echo "finances-services -- Available commands:"
	@echo "  make venv               Create local .venv virtual environment"
	@echo "  make install            Install package in editable mode with [dev] extras"
	@echo "  make format             Format code and fix safe Ruff lint rules"
	@echo "  make lint               Run Ruff linter and format check"
	@echo "  make typecheck          Run Mypy static type checks"
	@echo "  make security           Run Bandit and pip-audit security scans"
	@echo "  make test               Run Pytest test suite"
	@echo "  make validate-audit     Validate AUDIT.md sync and structure"
	@echo "  make audit              Run the-sentinel audit against current repository"
	@echo "  make audit-with-report  Run the-sentinel audit and write root JSON/Markdown reports"
	@echo "  make check              Run lint, typecheck, test, and validate-audit"
	@echo "  make quality-eval-agent Run quality evaluation agent script"
	@echo "  make just-etf-local-bot Run JustETF health check bot locally"
	@echo "  make yahoo-local-bot    Run Yahoo Finance health check bot locally"
	@echo "  make systemd-install    Install systemd user service and timer units"
	@echo "  make systemd-enable     Enable and start canary timers"
	@echo "  make systemd-disable    Disable and stop canary timers"
	@echo "  make systemd-status     Check systemd timer and service status"
	@echo "  make systemd-check      Verify local systemd unit files exist"
	@echo "  make clean              Remove caches and build artifacts"
	@echo "  make clean-venv         Remove .venv directory"

venv:
	python3 -m venv $(VENV)

install:
	$(PIP) install --upgrade pip
	@if [ -d "core-services" ]; then \
		$(PIP) install -e "./core-services[gdrive]"; \
	elif [ -d "../core-services" ]; then \
		$(PIP) install -e "../core-services[gdrive]"; \
	fi
	$(PIP) install -e ".[dev]"

format:
	$(RUFF) check --fix finances_services scripts tests
	$(RUFF) format finances_services scripts tests

lint:
	$(RUFF) check finances_services scripts tests
	$(RUFF) format --check finances_services scripts tests

typecheck:
	$(MYPY) finances_services scripts tests

security:
	$(BANDIT) -r finances_services scripts -ll
	PIPAPI_PYTHON_LOCATION=$(abspath $(PYTHON)) $(PYTHON) -m pip_audit --desc --local --skip-editable

test:
	$(PYTEST)

validate-audit:
	$(PYTHON) scripts/validate_audit_sync.py

audit:
	@test -n "$(SENTINEL)" && test -x "$(SENTINEL)" || ( \
		echo "Error: the-sentinel binary not found (checked $(VENV)/bin/the-sentinel, \
../the-sentinel/.venv/bin/the-sentinel, PATH)." >&2; exit 2)
	$(SENTINEL) audit . --mode audit --baseline "$(SENTINEL_BASELINE)"

audit-with-report:
	@test -n "$(SENTINEL)" && test -x "$(SENTINEL)" || ( \
		echo "Error: the-sentinel binary not found (checked $(VENV)/bin/the-sentinel, \
../the-sentinel/.venv/bin/the-sentinel, PATH)." >&2; exit 2)
	$(SENTINEL) audit . --mode audit --baseline "$(SENTINEL_BASELINE)" \
		--output "$(AUDIT_REPORT_JSON)" --output-md "$(AUDIT_REPORT_MD)"
	@test -s "$(AUDIT_REPORT_JSON)" || ( \
		echo "Error: $(AUDIT_REPORT_JSON) is missing or empty." >&2; exit 2)
	@test -s "$(AUDIT_REPORT_MD)" || ( \
		echo "Error: $(AUDIT_REPORT_MD) is missing or empty." >&2; exit 2)

check: lint typecheck test validate-audit

quality-eval-agent:
	$(PYTHON) scripts/quality_eval_agent.py

just-etf-local-bot:
	$(PYTHON) scripts/just_etf_health_check.py

yahoo-local-bot:
	$(PYTHON) scripts/yahoo_health_check.py

systemd-install:
	mkdir -p $(SYSTEMD_USER_DIR)
	cp systemd/*.service systemd/*.timer $(SYSTEMD_USER_DIR)/
	@command -v systemctl >/dev/null 2>&1 && systemctl --user daemon-reload || echo "systemctl unavailable or in container; skipped daemon-reload"
	@echo "Successfully installed systemd user units to $(SYSTEMD_USER_DIR)"

systemd-enable:
	@command -v systemctl >/dev/null 2>&1 && systemctl --user enable --now finances-services-yahoo.timer finances-services-just-etf.timer || echo "systemctl unavailable; enable timers manually on host"
	@echo "Enabled and started finances-services canary timers."

systemd-disable:
	@command -v systemctl >/dev/null 2>&1 && systemctl --user disable --now finances-services-yahoo.timer finances-services-just-etf.timer || echo "systemctl unavailable; disable timers manually on host"
	@echo "Disabled finances-services canary timers."

systemd-status:
	@command -v systemctl >/dev/null 2>&1 && (systemctl --user list-timers finances-services-* && systemctl --user status finances-services-yahoo.timer finances-services-just-etf.timer) || echo "systemctl unavailable; run status command on host"

systemd-check:
	@test -f systemd/finances-services-yahoo.service || (echo "Missing finances-services-yahoo.service" >&2; exit 1)
	@test -f systemd/finances-services-yahoo.timer || (echo "Missing finances-services-yahoo.timer" >&2; exit 1)
	@test -f systemd/finances-services-just-etf.service || (echo "Missing finances-services-just-etf.service" >&2; exit 1)
	@test -f systemd/finances-services-just-etf.timer || (echo "Missing finances-services-just-etf.timer" >&2; exit 1)
	@echo "All systemd unit files are present and verified."

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache build dist *.egg-info
	@echo "[make clean] Caches and build artifacts cleaned."

clean-venv:
	rm -rf $(VENV)
	@echo "[make clean-venv] Virtual environment removed."
