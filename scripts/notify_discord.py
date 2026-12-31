"""Generic Discord notifier script — reads result and message from environment variables."""

from __future__ import annotations

import os
import sys

from core_services.discord import DiscordNotificationError, DiscordNotifier
from core_services.logger import logger

from finances_services.config import get_run_url, load_discord_webhook

_MESSAGES: dict[str, str] = {
    "ok": "✅ **JustETF Tests**: All tests passed.\n🔗 {run_url}",
    "error": "🚨 **JustETF Tests**: Test suite failed.\n🔗 {run_url}",
}


def main() -> None:
    """Read execution result and dispatch Discord notification.

    Raises:
        ValueError: If INFRA_ALERTS_DISCORD_WEBHOOK cannot be resolved from the environment
            or credentials path under CONFIG_DIR.
        SystemExit: 0 on notification success, 1 on notification failure.
    """
    webhook_url: str = load_discord_webhook(required=True)

    result: str = os.environ.get("TEST_RESULT", "error")
    run_url: str = get_run_url(context_name="notify-discord")

    template: str = _MESSAGES.get(result, "⚠️ **JustETF Tests**: Unknown result.\n🔗 {run_url}")
    message: str = template.format(run_url=run_url)

    try:
        with DiscordNotifier(webhook_url=webhook_url) as notifier:
            notifier.send_message(message)
        logger.info(f"Discord notification sent (result={result}).")
    except DiscordNotificationError as e:
        logger.error(f"Discord notification failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
