"""A Gmail API message (`format=full`) read into what an entry keeps: sender, subject, date, plain text, attachments.

Attachments are listed, not downloaded: the part id is stable within a message, Gmail's attachment id is not (it can
change between two reads), so the part id is the attachment's key.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any

MAX_TEXT = 100_000


@dataclass(frozen=True)
class Attachment:
    part_id: str
    filename: str
    mime_type: str
    size: int


@dataclass(frozen=True)
class MailMessage:
    message_id: str
    thread_id: str
    received_at: datetime
    sender: str
    subject: str
    text: str
    attachments: list[Attachment] = field(default_factory=list)


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.chunks: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1
        elif tag in ("br", "p", "div", "tr", "li"):
            self.chunks.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.chunks.append(data)


def html_text(html: str) -> str:
    parser = _Text()
    parser.feed(html)
    return "".join(parser.chunks).strip()


def _decode(data: str | None) -> str:
    if not data:
        return ""
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", errors="replace")


def _parts(part: dict[str, Any]):
    yield part
    for child in part.get("parts") or []:
        yield from _parts(child)


def parse_message(raw: dict[str, Any]) -> MailMessage:
    payload = raw.get("payload") or {}
    headers = {h.get("name", "").lower(): h.get("value", "") for h in payload.get("headers") or []}
    plain, html, attachments = [], [], []
    for part in _parts(payload):
        body = part.get("body") or {}
        if part.get("filename") and body.get("attachmentId"):
            attachments.append(Attachment(str(part.get("partId", "")), part["filename"][:255],
                                          (part.get("mimeType") or "application/octet-stream")[:127], int(body.get("size", 0))))
        elif part.get("mimeType") == "text/plain":
            plain.append(_decode(body.get("data")))
        elif part.get("mimeType") == "text/html":
            html.append(_decode(body.get("data")))
    text = "\n".join(plain).strip() or html_text("\n".join(html))
    return MailMessage(
        message_id=raw["id"], thread_id=raw.get("threadId", ""),
        received_at=datetime.fromtimestamp(int(raw.get("internalDate", 0)) / 1000, tz=timezone.utc),
        sender=headers.get("from", "")[:320], subject=headers.get("subject", "")[:998], text=text[:MAX_TEXT],
        attachments=attachments)
