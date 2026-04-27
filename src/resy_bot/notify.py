from __future__ import annotations

import sys
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from resy_bot.config import TwilioConfig


def send_sms(config: TwilioConfig, message: str) -> None:
    if not config.account_sid or not config.auth_token:
        print("SMS not configured — skipping notification.", file=sys.stderr)
        return
    try:
        from twilio.rest import Client

        client = Client(config.account_sid, config.auth_token)
        client.messages.create(
            body=message,
            from_=config.from_number,
            to=config.to_number,
        )
    except Exception as e:
        print(f"SMS failed: {e}", file=sys.stderr)
