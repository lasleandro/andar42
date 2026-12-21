"""Google Chat as the Andar 42 app: a direct message with a card to one person of the tenant's Workspace.

The app speaks as itself (scope `chat.bot`, no delegation), with the same service account key as the connection.
It can only write to people who have the app installed (the Workspace admin can install it for everyone); for anyone
else `find_direct_message` finds nothing and the alert goes by e-mail. People are named by their Google account id,
the `sub` of their Google sign-in: with app authentication Chat does not accept an e-mail address.

Written against Google's reference for `spaces.findDirectMessage` and `spaces.messages.create`; not yet run against
Google (roadmap FC5, open items).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Protocol

from . import google_client

CHAT_BOT = "https://www.googleapis.com/auth/chat.bot"


@dataclass(frozen=True)
class Card:
    """What a card shows: a title, lines of text and one button that opens a link."""

    title: str
    lines: tuple[str, ...]
    button: str
    link: str


class Chat(Protocol):
    def send_card(self, google_user_id: str, card: Card) -> bool:
        """Send `card` to the person in a direct message; False when the app cannot write to them."""


def card_body(card: Card) -> dict[str, Any]:
    """The `cardsV2` message of a card, with the title as the notification text."""
    widgets = [{"textParagraph": {"text": line}} for line in card.lines]
    widgets.append({"buttonList": {"buttons": [{"text": card.button, "onClick": {"openLink": {"url": card.link}}}]}})
    return {"text": card.title,
            "cardsV2": [{"cardId": "alert", "card": {"header": {"title": card.title}, "sections": [{"widgets": widgets}]}}]}


class GoogleChat:
    def __init__(self, service_account_json: str):
        self._key = service_account_json

    def _client(self) -> Any:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build

        try:
            credentials = service_account.Credentials.from_service_account_info(json.loads(self._key), scopes=[CHAT_BOT])
        except (TypeError, ValueError, KeyError):
            raise google_client.CredentialInvalid("service account key is not valid JSON for a service account") from None
        return build("chat", "v1", credentials=credentials, cache_discovery=False)

    def send_card(self, google_user_id: str, card: Card) -> bool:
        from googleapiclient.errors import HttpError

        client = self._client()
        try:
            space = google_client.execute(client.spaces().findDirectMessage(name=f"users/{google_user_id}"))
        except HttpError as exc:
            if exc.resp.status in (403, 404):
                return False
            raise
        google_client.execute(client.spaces().messages().create(parent=space["name"], body=card_body(card)))
        return True
