"""Gemini, through its REST API (`generativelanguage.googleapis.com`), with the tenant's own key (roadmap FC5 step 1).

The key travels in the `x-goog-api-key` header, never in the URL, so no access log or trace holds it. There is no SDK:
the two calls used (`generateContent` and `models.get`) are plain JSON over `httpx`, which the API already depends on.
"""

from __future__ import annotations

import base64

import httpx

from .model import Completion, ModelError, ModelErrorCategory, Request

_AUTH_STATUSES = {"UNAUTHENTICATED", "PERMISSION_DENIED"}
_BLOCKED_FINISH = {"SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII"}


def _category(response: httpx.Response) -> ModelErrorCategory:
    """The category of an error answer, from its status and Google's error status and reasons (not its message)."""
    try:
        error = response.json().get("error", {})
    except ValueError:
        error = {}
    reasons = {detail.get("reason") for detail in error.get("details", []) if isinstance(detail, dict)}
    if response.status_code in (401, 403) or error.get("status") in _AUTH_STATUSES or "API_KEY_INVALID" in reasons:
        return "authentication_failed"
    if response.status_code == 429 or error.get("status") == "RESOURCE_EXHAUSTED":
        return "quota_exhausted"
    if response.status_code == 413:
        return "output_limit"
    if response.status_code >= 500:
        return "provider_unavailable"
    return "unknown_provider_error"


class GeminiProvider:
    def __init__(self, api_key: str, model: str, base_url: str, timeout_seconds: float,
                 transport: httpx.BaseTransport | None = None):
        self._model = model
        self._client = httpx.Client(base_url=base_url.rstrip("/") + "/", timeout=timeout_seconds, transport=transport,
                                    headers={"x-goog-api-key": api_key})

    @property
    def model_id(self) -> str:
        return self._model

    def _send(self, method: str, path: str, body: dict | None = None) -> dict:
        try:
            response = self._client.request(method, path, json=body)
        except httpx.HTTPError:
            raise ModelError("provider_unavailable") from None
        if response.status_code >= 400:
            raise ModelError(_category(response), response.status_code)
        return response.json()

    def check(self) -> None:
        self._send("GET", f"models/{self._model}")

    def complete(self, request: Request) -> Completion:
        parts: list[dict] = [{"text": request.prompt}]
        parts += [{"inlineData": {"mimeType": a.mime_type, "data": base64.b64encode(a.data).decode("ascii")}}
                  for a in request.attachments]
        config: dict = {"temperature": request.temperature, "maxOutputTokens": request.max_tokens}
        if request.json_schema is not None:
            config |= {"responseMimeType": "application/json", "responseSchema": request.json_schema}
        body: dict = {"contents": [{"role": "user", "parts": parts}], "generationConfig": config}
        if request.system:
            body["systemInstruction"] = {"parts": [{"text": request.system}]}
        answer = self._send("POST", f"models/{self._model}:generateContent", body)
        if answer.get("promptFeedback", {}).get("blockReason"):
            raise ModelError("content_blocked")
        candidates = answer.get("candidates") or []
        if not candidates:
            raise ModelError("output_invalid")
        finish = candidates[0].get("finishReason")
        if finish in _BLOCKED_FINISH:
            raise ModelError("content_blocked")
        if finish == "MAX_TOKENS":
            raise ModelError("output_limit")
        text = "".join(part.get("text", "") for part in candidates[0].get("content", {}).get("parts", []))
        usage = answer.get("usageMetadata", {})
        return Completion(text, answer.get("modelVersion") or self._model, int(usage.get("promptTokenCount", 0)),
                          int(usage.get("candidatesTokenCount", 0)))
