"""Google API clients acting as one person of the tenant's Workspace, through domain-wide delegation.

Ported from Kirya Core (`google_drive_module/drive_client.py`, revision e0b3e487). Added: the Gmail, Sheets-write,
Drive-write and Docs-write scopes, the per-scope check of a connection test, and retries (Core had none; the client
library's own `num_retries` backs off on 429 and 5xx).

Scopes are requested one service at a time, never together: Google refuses a delegated token when any one of the
requested scopes is not authorized in the admin console, so a missing write scope must not break reading.

The service account key comes from the tenant's secret store; it is never read from `.env` and never logged.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any, Literal

GMAIL_READ = "https://www.googleapis.com/auth/gmail.readonly"
GMAIL_SEND = "https://www.googleapis.com/auth/gmail.send"
DRIVE_READ = "https://www.googleapis.com/auth/drive.readonly"
DRIVE = "https://www.googleapis.com/auth/drive"
SHEETS = "https://www.googleapis.com/auth/spreadsheets"
DOCS = "https://www.googleapis.com/auth/documents"

#: What a connection test asks for, per kind of subject. A mailbox is read and sent from; the operator account
#: (the Workspace user the office set aside for Andar 42) owns the folders, the spreadsheet rows and the drafts.
MAILBOX_SCOPES = {"read": (GMAIL_READ,), "write": (GMAIL_SEND,)}
OPERATOR_SCOPES = {"read": (DRIVE_READ,), "write": (DRIVE, SHEETS, DOCS)}

#: Attempts of one request on 429 and 5xx answers, with the library's exponential backoff.
RETRIES = 4

ScopeResult = Literal["granted", "denied", "unreachable"]


class CredentialInvalid(ValueError):
    """The service account key is not a usable service account JSON key."""


def delegated_credentials(service_account_json: str, subject: str, scopes: Sequence[str]) -> Any:
    """Service account credentials acting as `subject`, limited to `scopes`."""
    from google.oauth2 import service_account

    try:
        info = json.loads(service_account_json)
        credentials = service_account.Credentials.from_service_account_info(info, scopes=list(scopes))
    except (TypeError, ValueError, KeyError):
        # The parser's message can quote the key; it is not chained into anything a caller logs.
        raise CredentialInvalid("service account key is not valid JSON for a service account") from None
    return credentials.with_subject(subject)


def build_service(api: str, version: str, service_account_json: str, subject: str, scopes: Sequence[str]) -> Any:
    """A client of `api` acting as `subject`, with `scopes` only."""
    from googleapiclient.discovery import build

    credentials = delegated_credentials(service_account_json, subject, scopes)
    return build(api, version, credentials=credentials, cache_discovery=False)


def execute(request: Any) -> Any:
    """Run a prepared request, retrying 429 and 5xx answers."""
    return request.execute(num_retries=RETRIES)


def check_scope(service_account_json: str, subject: str, scope: str) -> ScopeResult:
    """Whether the delegation lets the key act as `subject` with `scope`: a token is asked for and nothing is read
    or written. `denied` is Google's refusal (scope not authorized, subject unknown or suspended)."""
    from google.auth.exceptions import RefreshError, TransportError
    from google.auth.transport.requests import Request

    credentials = delegated_credentials(service_account_json, subject, (scope,))
    try:
        credentials.refresh(Request())
    except RefreshError:
        return "denied"
    except TransportError:
        return "unreachable"
    return "granted"
