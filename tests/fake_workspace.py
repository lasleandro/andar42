"""An in-memory Google Workspace for the intake tests: what `connectors/workspace.py` asks of Google, kept in dicts.

Every call is recorded in `calls`, so a test can show that something did not reach Google.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from backend.app.connectors.gmail_message import Attachment, MailMessage
from backend.app.connectors.workspace import (DocumentText, FileWatch, HistoryGone, MailboxChanges, MailboxWatch,
                                              OutgoingMail)


class FakeWorkspace:
    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.history_id = 100
        self.watch_days = 7
        self.stopped: list[str] = []
        self.sent: list[tuple[str, OutgoingMail]] = []
        #: mailbox -> [(history id, message)], in arrival order.
        self.inbox: dict[str, list[tuple[int, MailMessage]]] = {}
        #: Gmail keeps history from this id on; reading from before it raises `HistoryGone`.
        self.oldest_history = 0
        #: (spreadsheet id, tab) -> rows, header first.
        self.sheets: dict[tuple[str, str], list[list[str]]] = {}
        #: Drive: id -> {"name", "parent", "properties", "content"}.
        self.drive: dict[str, dict] = {}
        #: (message id, part id) -> bytes of the attachments delivered.
        self.attachments: dict[tuple[str, str], bytes] = {}
        #: Google Docs: id -> [text, revision number].
        self.documents: dict[str, list] = {}
        #: Make the next `send_mail` time out after sending (True) or before ("before").
        self.send_times_out: bool | str = False

    def deliver(self, mailbox: str, subject: str = "Ofício 123/2026", received_at: datetime | None = None,
                attachments: tuple[str, ...] = (), text: str = "Fica a parte intimada.") -> MailMessage:
        """A message arrives in the mailbox's inbox."""
        self.history_id += 1
        message = MailMessage(
            message_id=f"m{self.history_id}", thread_id=f"t{self.history_id}",
            received_at=received_at or datetime.now(timezone.utc), sender="vara@tribunal.test", subject=subject,
            text=text,
            attachments=[Attachment(str(n + 1), name, "application/pdf", 1000) for n, name in enumerate(attachments)])
        for attachment in message.attachments:
            self.attachments[(message.message_id, attachment.part_id)] = f"%PDF {attachment.filename}".encode()
        self.inbox.setdefault(mailbox, []).append((self.history_id, message))
        return message

    def watch_mailbox(self, mailbox: str, topic: str) -> MailboxWatch:
        self.calls.append(("watch_mailbox", mailbox))
        return MailboxWatch(self.history_id, datetime.now(timezone.utc) + timedelta(days=self.watch_days))

    def watch_file(self, file_id: str, channel_key: str, token: str, address: str, expires_at: datetime) -> FileWatch:
        self.calls.append(("watch_file", file_id, channel_key, token))
        return FileWatch(f"resource-{file_id}", expires_at)

    def stop_channel(self, channel_key: str, resource_id: str) -> None:
        self.calls.append(("stop_channel", channel_key))
        self.stopped.append(channel_key)

    def mailbox_changes(self, mailbox: str, since_history_id: int) -> MailboxChanges:
        self.calls.append(("mailbox_changes", mailbox, since_history_id))
        if since_history_id < self.oldest_history:
            raise HistoryGone()
        ids = [m.message_id for h, m in self.inbox.get(mailbox, []) if h > since_history_id]
        return MailboxChanges(ids, self.history_id)

    def mailbox_since(self, mailbox: str, after: datetime) -> MailboxChanges:
        self.calls.append(("mailbox_since", mailbox, after))
        return MailboxChanges([m.message_id for _, m in self.inbox.get(mailbox, []) if m.received_at > after],
                              self.history_id)

    def read_message(self, mailbox: str, message_id: str) -> MailMessage | None:
        self.calls.append(("read_message", mailbox, message_id))
        return next((m for _, m in self.inbox.get(mailbox, []) if m.message_id == message_id), None)

    def read_sheet(self, spreadsheet_id: str, tab: str) -> list[list[str]]:
        self.calls.append(("read_sheet", spreadsheet_id))
        return [list(row) for row in self.sheets.get((spreadsheet_id, tab), [])]

    def write_cells(self, spreadsheet_id: str, tab: str, row_number: int, cells: dict[int, str]) -> None:
        self.calls.append(("write_cells", spreadsheet_id, row_number, dict(cells)))
        row = self.sheets[(spreadsheet_id, tab)][row_number - 1]
        for column, value in cells.items():
            row.extend([""] * (column + 1 - len(row)))
            row[column] = value

    def append_row(self, spreadsheet_id: str, tab: str, row: list[str]) -> None:
        self.calls.append(("append_row", spreadsheet_id))
        self.sheets.setdefault((spreadsheet_id, tab), []).append(list(row))

    def find_child(self, parent_id: str, key: str, value: str) -> str | None:
        self.calls.append(("find_child", parent_id, key, value))
        return next((item_id for item_id, item in self.drive.items()
                     if item["parent"] == parent_id and item["properties"].get(key) == value), None)

    def _create(self, name: str, parent_id: str, properties: dict, content: bytes | None) -> str:
        item_id = f"drive-{len(self.drive) + 1}"
        self.drive[item_id] = {"name": name, "parent": parent_id, "properties": dict(properties), "content": content}
        return item_id

    def create_folder(self, name: str, parent_id: str, properties: dict[str, str]) -> str:
        self.calls.append(("create_folder", name))
        return self._create(name, parent_id, properties, None)

    def upload_file(self, parent_id: str, name: str, mime_type: str, content: bytes, properties: dict[str, str]) -> str:
        self.calls.append(("upload_file", name))
        return self._create(name, parent_id, properties, content)

    def read_attachment(self, mailbox: str, message_id: str, part_id: str) -> bytes | None:
        self.calls.append(("read_attachment", message_id, part_id))
        return self.attachments.get((message_id, part_id))

    def download_file(self, file_id: str) -> bytes | None:
        self.calls.append(("download_file", file_id))
        item = self.drive.get(file_id)
        return item["content"] if item else None

    def send_mail(self, mailbox: str, mail: OutgoingMail) -> str:
        from backend.app.flows.effects import EffectUncertain

        self.calls.append(("send_mail", mailbox, mail.subject))
        timeout, self.send_times_out = self.send_times_out, False
        if timeout == "before":
            raise EffectUncertain()
        self.sent.append((mailbox, mail))
        if timeout:
            raise EffectUncertain()
        return f"sent-{len(self.sent)}"

    def find_sent(self, mailbox: str, message_id: str) -> str | None:
        self.calls.append(("find_sent", mailbox, message_id))
        return next((f"sent-{n + 1}" for n, (box, mail) in enumerate(self.sent)
                     if box == mailbox and mail.message_id == message_id), None)

    def write_document(self, document_id: str, text: str) -> None:
        """A person edits the document in Google Docs."""
        self.documents[document_id] = [text, self.documents[document_id][1] + 1]

    def copy_file(self, file_id: str, name: str, parent_id: str, properties: dict[str, str]) -> str:
        self.calls.append(("copy_file", file_id, name))
        copy = self._create(name, parent_id, properties, None)
        self.documents[copy] = [self.documents[file_id][0], 1]
        return copy

    def fill_document(self, document_id: str, values: dict[str, str]) -> None:
        self.calls.append(("fill_document", document_id))
        text = self.documents[document_id][0]
        for name, value in values.items():
            text = text.replace("{{" + name + "}}", value)
        self.write_document(document_id, text)

    def document_text(self, document_id: str) -> DocumentText | None:
        self.calls.append(("document_text", document_id))
        document = self.documents.get(document_id)
        return DocumentText(f"rev-{document[1]}", document[0]) if document else None

    def export_pdf(self, document_id: str) -> bytes | None:
        document = self.documents.get(document_id)
        return f"%PDF {document[0]}".encode() if document else None
