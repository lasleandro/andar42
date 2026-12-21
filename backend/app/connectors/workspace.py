"""What the platform asks of a tenant's Google Workspace, and the implementation on Google's APIs.

The services and the worker call `Workspace` only; tests pass an in-memory one. `GoogleWorkspace` acts as the
connection's operator account for Drive, Sheets and Docs, and as each mailbox for Gmail, through the delegated clients
of `google_client.py`, one scope set per service.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Protocol

from . import google_client
from .gmail_message import MailMessage, parse_message
from .google_client import DOCS, DRIVE, DRIVE_READ, GMAIL_READ, GMAIL_SEND, SHEETS


@dataclass(frozen=True)
class MailboxWatch:
    history_id: int
    expires_at: datetime


@dataclass(frozen=True)
class FileWatch:
    resource_id: str
    expires_at: datetime


@dataclass(frozen=True)
class MailboxChanges:
    """Messages added to the inbox, and the history id to read from next time."""

    message_ids: list[str]
    history_id: int


@dataclass(frozen=True)
class OutgoingMail:
    """A message to send from a project mailbox. Attachments are (file name, MIME type, bytes)."""

    to: tuple[str, ...]
    subject: str
    text: str
    attachments: tuple[tuple[str, str, bytes], ...] = ()
    thread_id: str | None = None
    #: The RFC 822 Message-ID, set by Andar 42 so the message can be found in the mailbox when the send timed out.
    message_id: str | None = None


@dataclass(frozen=True)
class DocumentText:
    """A Google Docs document's plain text and the revision it was read at."""

    revision_id: str
    text: str


class HistoryGone(Exception):
    """Gmail no longer has the mailbox's history from that point: read again from a date."""


class Workspace(Protocol):
    def watch_mailbox(self, mailbox: str, topic: str) -> MailboxWatch:
        """Start or renew Gmail's push for the mailbox's inbox on the Pub/Sub topic."""

    def watch_file(self, file_id: str, channel_key: str, token: str, address: str, expires_at: datetime) -> FileWatch:
        """Open a Drive channel on a file, delivering to `address` with `token`."""

    def stop_channel(self, channel_key: str, resource_id: str) -> None:
        """Close a Drive channel."""

    def mailbox_changes(self, mailbox: str, since_history_id: int) -> MailboxChanges:
        """Messages added to the inbox since a history id. Raises `HistoryGone`."""

    def mailbox_since(self, mailbox: str, after: datetime) -> MailboxChanges:
        """Every inbox message received after `after`, and the mailbox's history id now (a full resync)."""

    def read_message(self, mailbox: str, message_id: str) -> MailMessage | None:
        """One message; None when it no longer exists."""

    def read_sheet(self, spreadsheet_id: str, tab: str) -> list[list[str]]:
        """Every row of a tab, as displayed, header first."""

    def write_cells(self, spreadsheet_id: str, tab: str, row_number: int, cells: dict[int, str]) -> None:
        """Write cells of one row (1-based row number, 0-based column), as raw text: never read as a formula."""

    def append_row(self, spreadsheet_id: str, tab: str, row: list[str]) -> None:
        """Add a row after the last one, as raw text."""

    def find_child(self, parent_id: str, key: str, value: str) -> str | None:
        """The id of the item in the folder whose app property `key` is `value` (not trashed); None if none."""

    def create_folder(self, name: str, parent_id: str, properties: dict[str, str]) -> str:
        """A new folder, tagged with app properties so a retry finds it."""

    def upload_file(self, parent_id: str, name: str, mime_type: str, content: bytes, properties: dict[str, str]) -> str:
        """A new file, tagged with app properties."""

    def read_attachment(self, mailbox: str, message_id: str, part_id: str) -> bytes | None:
        """The bytes of a message part; None when the message or the part is gone."""

    def download_file(self, file_id: str) -> bytes | None:
        """The bytes of a Drive file; None when it is gone or no longer shared with the operator."""

    def send_mail(self, mailbox: str, mail: OutgoingMail) -> str:
        """Send from a project mailbox; Gmail's id of the message sent."""

    def find_sent(self, mailbox: str, message_id: str) -> str | None:
        """Gmail's id of the message with this RFC 822 Message-ID in the mailbox; None when there is none."""

    def copy_file(self, file_id: str, name: str, parent_id: str, properties: dict[str, str]) -> str:
        """A copy of a Drive file in a folder, tagged with app properties so a retry finds it."""

    def fill_document(self, document_id: str, values: dict[str, str]) -> None:
        """Replace every `{{name}}` of a Google Docs document with its value."""

    def document_text(self, document_id: str) -> DocumentText | None:
        """The document's text now; None when it is gone or not shared with the operator."""

    def export_pdf(self, document_id: str) -> bytes | None:
        """The document as PDF; None when it is gone or not shared with the operator."""


def column_letters(index: int) -> str:
    """A1 letters of a 0-based column: 0 is A, 26 is AA."""
    letters = ""
    index += 1
    while index:
        index, remainder = divmod(index - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters


def a1(tab: str, cell: str = "") -> str:
    quoted = "'" + tab.replace("'", "''") + "'"
    return f"{quoted}!{cell}" if cell else quoted


def _quoted(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


FOLDER = "application/vnd.google-apps.folder"


def _text_of(content: list[dict]) -> str:
    """The text of Docs structural elements: paragraphs, and the cells of tables and tables of contents, in order."""
    text = []
    for block in content:
        text += [element.get("textRun", {}).get("content", "") for element in block.get("paragraph", {}).get("elements", [])]
        for row in block.get("table", {}).get("tableRows", []):
            text += [_text_of(cell.get("content", [])) for cell in row.get("tableCells", [])]
        text.append(_text_of(block.get("tableOfContents", {}).get("content", [])))
    return "".join(text)


def _from_millis(value: Any) -> datetime:
    return datetime.fromtimestamp(int(value) / 1000, tz=timezone.utc)


class GoogleWorkspace:
    def __init__(self, service_account_json: str, operator_subject: str):
        self._key = service_account_json
        self._operator = operator_subject
        self._services: dict[tuple, Any] = {}

    def _service(self, api: str, version: str, subject: str, scopes: tuple[str, ...]) -> Any:
        wanted = (api, version, subject, scopes)
        if wanted not in self._services:
            self._services[wanted] = google_client.build_service(api, version, self._key, subject, scopes)
        return self._services[wanted]

    def _gmail(self, mailbox: str, scope: str = GMAIL_READ) -> Any:
        return self._service("gmail", "v1", mailbox, (scope,))

    def _drive(self, scope: str = DRIVE_READ) -> Any:
        return self._service("drive", "v3", self._operator, (scope,))

    def watch_mailbox(self, mailbox: str, topic: str) -> MailboxWatch:
        body = {"topicName": topic, "labelIds": ["INBOX"], "labelFilterBehavior": "include"}
        answer = google_client.execute(self._gmail(mailbox).users().watch(userId="me", body=body))
        return MailboxWatch(int(answer["historyId"]), _from_millis(answer["expiration"]))

    def watch_file(self, file_id: str, channel_key: str, token: str, address: str, expires_at: datetime) -> FileWatch:
        body = {"id": channel_key, "type": "web_hook", "address": address, "token": token,
                "expiration": int(expires_at.timestamp() * 1000)}
        answer = google_client.execute(self._drive().files().watch(fileId=file_id, supportsAllDrives=True, body=body))
        return FileWatch(answer["resourceId"], _from_millis(answer["expiration"]))

    def stop_channel(self, channel_key: str, resource_id: str) -> None:
        google_client.execute(self._drive().channels().stop(body={"id": channel_key, "resourceId": resource_id}))

    def mailbox_changes(self, mailbox: str, since_history_id: int) -> MailboxChanges:
        from googleapiclient.errors import HttpError

        history = self._gmail(mailbox).users().history()
        ids: list[str] = []
        token = None
        while True:
            try:
                answer = google_client.execute(history.list(userId="me", startHistoryId=since_history_id,
                                                            historyTypes=["messageAdded"], labelId="INBOX", pageToken=token))
            except HttpError as error:
                if error.resp.status == 404:
                    raise HistoryGone() from None
                raise
            ids += [added["message"]["id"] for record in answer.get("history", [])
                    for added in record.get("messagesAdded", [])]
            token = answer.get("nextPageToken")
            if not token:
                return MailboxChanges(list(dict.fromkeys(ids)), int(answer.get("historyId", since_history_id)))

    def mailbox_since(self, mailbox: str, after: datetime) -> MailboxChanges:
        users = self._gmail(mailbox).users()
        history_id = int(google_client.execute(users.getProfile(userId="me"))["historyId"])
        ids: list[str] = []
        token = None
        while True:
            answer = google_client.execute(users.messages().list(userId="me", q=f"in:inbox after:{int(after.timestamp())}",
                                                                 pageToken=token))
            ids += [message["id"] for message in answer.get("messages", [])]
            token = answer.get("nextPageToken")
            if not token:
                return MailboxChanges(ids, history_id)

    def read_message(self, mailbox: str, message_id: str) -> MailMessage | None:
        from googleapiclient.errors import HttpError

        try:
            raw = google_client.execute(self._gmail(mailbox).users().messages().get(userId="me", id=message_id,
                                                                                   format="full"))
        except HttpError as error:
            if error.resp.status == 404:
                return None
            raise
        return parse_message(raw)

    def _sheets(self, scope: str) -> Any:
        return self._service("sheets", "v4", self._operator, (scope,)).spreadsheets().values()

    def read_sheet(self, spreadsheet_id: str, tab: str) -> list[list[str]]:
        answer = google_client.execute(self._sheets(DRIVE_READ).get(spreadsheetId=spreadsheet_id, range=a1(tab),
                                                                    valueRenderOption="FORMATTED_VALUE"))
        return [[str(cell) for cell in row] for row in answer.get("values", [])]

    def write_cells(self, spreadsheet_id: str, tab: str, row_number: int, cells: dict[int, str]) -> None:
        data = [{"range": a1(tab, f"{column_letters(column)}{row_number}"), "values": [[value]]}
                for column, value in sorted(cells.items())]
        google_client.execute(self._sheets(SHEETS).batchUpdate(spreadsheetId=spreadsheet_id,
                                                               body={"valueInputOption": "RAW", "data": data}))

    def append_row(self, spreadsheet_id: str, tab: str, row: list[str]) -> None:
        google_client.execute(self._sheets(SHEETS).append(spreadsheetId=spreadsheet_id, range=a1(tab),
                                                          valueInputOption="RAW", insertDataOption="INSERT_ROWS",
                                                          body={"values": [row]}))

    def _files(self) -> Any:
        return self._service("drive", "v3", self._operator, (DRIVE,)).files()

    def find_child(self, parent_id: str, key: str, value: str) -> str | None:
        query = (f"{_quoted(parent_id)} in parents and trashed = false and "
                 f"appProperties has {{ key={_quoted(key)} and value={_quoted(value)} }}")
        answer = google_client.execute(self._files().list(q=query, fields="files(id)", pageSize=2, supportsAllDrives=True,
                                                          includeItemsFromAllDrives=True))
        found = answer.get("files", [])
        return found[0]["id"] if found else None

    def create_folder(self, name: str, parent_id: str, properties: dict[str, str]) -> str:
        body = {"name": name, "mimeType": FOLDER, "parents": [parent_id], "appProperties": properties}
        return google_client.execute(self._files().create(body=body, fields="id", supportsAllDrives=True))["id"]

    def upload_file(self, parent_id: str, name: str, mime_type: str, content: bytes, properties: dict[str, str]) -> str:
        import io

        from googleapiclient.http import MediaIoBaseUpload

        body = {"name": name, "parents": [parent_id], "appProperties": properties}
        media = MediaIoBaseUpload(io.BytesIO(content), mimetype=mime_type, resumable=False)
        return google_client.execute(self._files().create(body=body, media_body=media, fields="id",
                                                          supportsAllDrives=True))["id"]

    def read_attachment(self, mailbox: str, message_id: str, part_id: str) -> bytes | None:
        """Gmail's attachment id can change between reads, so the message is read for the part's current id."""
        import base64

        from googleapiclient.errors import HttpError

        messages = self._gmail(mailbox).users().messages()
        try:
            raw = google_client.execute(messages.get(userId="me", id=message_id, format="full"))
        except HttpError as error:
            if error.resp.status == 404:
                return None
            raise
        stack, attachment_id = [raw.get("payload") or {}], None
        while stack and attachment_id is None:
            part = stack.pop()
            if str(part.get("partId")) == part_id:
                attachment_id = (part.get("body") or {}).get("attachmentId")
            stack.extend(part.get("parts") or [])
        if attachment_id is None:
            return None
        data = google_client.execute(messages.attachments().get(userId="me", messageId=message_id, id=attachment_id))["data"]
        return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))

    def download_file(self, file_id: str) -> bytes | None:
        from googleapiclient.errors import HttpError

        try:
            return google_client.execute(self._files().get_media(fileId=file_id, supportsAllDrives=True))
        except HttpError as error:
            if error.resp.status in (403, 404):
                return None
            raise

    def send_mail(self, mailbox: str, mail: OutgoingMail) -> str:
        import base64
        from email.message import EmailMessage

        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = mailbox, ", ".join(mail.to), mail.subject
        message.set_content(mail.text)
        for name, mime_type, content in mail.attachments:
            main, _, sub = mime_type.partition("/")
            message.add_attachment(content, maintype=main, subtype=sub or "octet-stream", filename=name)
        if mail.message_id:
            message["Message-ID"] = mail.message_id
        body: dict = {"raw": base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")}
        if mail.thread_id:
            body["threadId"] = mail.thread_id
        sent = google_client.execute(self._gmail(mailbox, GMAIL_SEND).users().messages().send(userId="me", body=body))
        return sent["id"]

    def find_sent(self, mailbox: str, message_id: str) -> str | None:
        query = f"rfc822msgid:{message_id} in:anywhere"
        answer = google_client.execute(self._gmail(mailbox).users().messages().list(userId="me", q=query, maxResults=1))
        found = answer.get("messages") or []
        return found[0]["id"] if found else None

    def copy_file(self, file_id: str, name: str, parent_id: str, properties: dict[str, str]) -> str:
        body = {"name": name, "parents": [parent_id], "appProperties": properties}
        return google_client.execute(self._files().copy(fileId=file_id, body=body, fields="id", supportsAllDrives=True))["id"]

    def _docs(self) -> Any:
        return self._service("docs", "v1", self._operator, (DOCS,)).documents()

    def fill_document(self, document_id: str, values: dict[str, str]) -> None:
        requests = [{"replaceAllText": {"containsText": {"text": "{{" + name + "}}", "matchCase": True}, "replaceText": value}}
                    for name, value in sorted(values.items())]
        if requests:
            google_client.execute(self._docs().batchUpdate(documentId=document_id, body={"requests": requests}))

    def document_text(self, document_id: str) -> DocumentText | None:
        from googleapiclient.errors import HttpError

        try:
            document = google_client.execute(self._docs().get(documentId=document_id))
        except HttpError as error:
            if error.resp.status in (403, 404):
                return None
            raise
        parts = [document.get("body", {})] + list(document.get("headers", {}).values()) + \
            list(document.get("footers", {}).values())
        return DocumentText(document["revisionId"], "".join(_text_of(part.get("content", [])) for part in parts))

    def export_pdf(self, document_id: str) -> bytes | None:
        from googleapiclient.errors import HttpError

        try:
            return google_client.execute(self._files().export(fileId=document_id, mimeType="application/pdf"))
        except HttpError as error:
            if error.resp.status in (403, 404):
                return None
            raise
