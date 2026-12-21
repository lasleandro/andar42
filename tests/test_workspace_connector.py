"""The parts of the Google Workspace connector that do not need Google: reading a document's text and building the
message a send puts on the wire. The calls themselves are not verified against Google yet (FC5, open items)."""

from __future__ import annotations

import base64
import email

from backend.app.connectors.workspace import GoogleWorkspace, OutgoingMail, _text_of


def _paragraph(text: str) -> dict:
    return {"paragraph": {"elements": [{"textRun": {"content": text}}]}}


def test_document_text_includes_tables_so_an_edit_in_a_cell_changes_it():
    cell = lambda text: {"content": [_paragraph(text)]}
    content = [_paragraph("Ao juízo\n"), {"table": {"tableRows": [{"tableCells": [cell("Prazo\n"), cell("10 dias\n")]}]}}]

    assert _text_of(content) == "Ao juízo\nPrazo\n10 dias\n"


class _Request:
    def __init__(self, sent: list, body: dict):
        self.sent, self.body = sent, body

    def execute(self, num_retries: int):
        self.sent.append(self.body)
        return {"id": "gmail-1"}


class _Gmail:
    def __init__(self):
        self.sent: list[dict] = []

    def users(self):
        return self

    def messages(self):
        return self

    def send(self, userId: str, body: dict):
        return _Request(self.sent, body)


def test_send_mail_sets_the_message_id_and_the_thread_and_attaches_the_pdf():
    gmail = _Gmail()
    workspace = GoogleWorkspace("{}", "operator@escritorio.test")
    workspace._gmail = lambda mailbox, scope=None: gmail
    mail = OutgoingMail(to=("vara@tribunal.test",), subject="Re: Ofício", text="Segue.",
                        attachments=(("Resposta.pdf", "application/pdf", b"%PDF-1"),), thread_id="t1",
                        message_id="<t1-r2-send-v1@andar42>")

    assert workspace.send_mail("controladoria@escritorio.test", mail) == "gmail-1"
    [body] = gmail.sent
    message = email.message_from_bytes(base64.urlsafe_b64decode(body["raw"]))
    assert body["threadId"] == "t1" and message["Message-ID"] == "<t1-r2-send-v1@andar42>"
    assert message["To"] == "vara@tribunal.test" and message["From"] == "controladoria@escritorio.test"
    [attachment] = [part for part in message.walk() if part.get_filename()]
    assert attachment.get_filename() == "Resposta.pdf" and attachment.get_payload(decode=True) == b"%PDF-1"
