"""Messages left in the office room (roadmap EN1): who reads which, refusals, one message per idempotency key, and a
trail without the text."""

from __future__ import annotations

import uuid

import pytest

pytestmark = pytest.mark.postgres


def _once() -> dict:
    return {"Idempotency-Key": uuid.uuid4().hex}


@pytest.fixture
def room(api_client, make_member):
    """A project with a clerk (Controladoria) and a lawyer (Conflitos)."""
    tenant, _, admin = make_member(("tenant_admin",))
    _, clerk_id, clerk = make_member((), tenant_id=tenant)
    _, lawyer_id, lawyer = make_member((), tenant_id=tenant)
    project = api_client.post("/api/v1/projects", json={"template_key": "oficios", "project_key": "oficios", "name": "Ofícios"},
                              headers=admin | _once()).json()["data"]["id"]
    members = {m["user_id"]: m["id"] for m in api_client.get("/api/v1/members", headers=admin).json()["data"]}
    for user, function in ((clerk_id, "controladoria"), (lawyer_id, "conflitos")):
        assert api_client.post(f"/api/v1/members/{members[user]}/grants", headers=admin | _once(),
                               json={"role": "operator", "function_key": function, "project_id": project}).status_code == 201
    return {"tenant": tenant, "admin": admin, "project": project, "clerk_id": clerk_id, "clerk": clerk,
            "lawyer_id": lawyer_id, "lawyer": lawyer}


def _send(api_client, room, sender: str, to: dict, body: str = "Pode revisar o ofício de hoje?", headers: dict | None = None):
    return api_client.post(f"/api/v1/office/{room['project']}/messages", json={"to": to, "body": body},
                           headers=room[sender] | (headers or _once()))


def _inbox(api_client, headers: dict) -> dict:
    answer = api_client.get("/api/v1/messages", headers=headers)
    assert answer.status_code == 200, answer.text
    return answer.json()


def test_messages_person_message_is_read_by_its_recipient_only_and_trailed_without_its_text(api_client, room):
    sent = _send(api_client, room, "clerk", {"user_id": room["lawyer_id"]})
    assert sent.status_code == 201, sent.text
    message = sent.json()["data"]
    assert message["to"]["kind"] == "person" and message["to"]["user_id"] == room["lawyer_id"]
    assert message["sender"]["user_id"] == room["clerk_id"] and message["project"]["name"] == "Ofícios"

    inbox = _inbox(api_client, room["lawyer"])
    assert [m["body"] for m in inbox["data"]] == ["Pode revisar o ofício de hoje?"] and inbox["unread"] == 1
    assert _inbox(api_client, room["clerk"])["data"] == []  # the sender does not read it back
    assert _inbox(api_client, room["admin"])["data"] == []  # nor the office's administrator (D-EN4)

    assert api_client.post(f"/api/v1/messages/{message['id']}/read", headers=room["clerk"]).status_code == 404
    assert api_client.post(f"/api/v1/messages/{message['id']}/read", headers=room["lawyer"]).status_code == 204
    assert api_client.post(f"/api/v1/messages/{message['id']}/read", headers=room["lawyer"]).status_code == 204
    inbox = _inbox(api_client, room["lawyer"])
    assert inbox["unread"] == 0 and inbox["data"][0]["read_at"]

    trail = api_client.get("/api/v1/audit/events", params={"action": "message"}, headers=room["admin"]).json()["data"]
    assert sorted(event["action"] for event in trail) == ["message.read", "message.sent"]
    assert "Pode revisar" not in str(trail)
    assert next(e for e in trail if e["action"] == "message.sent")["details"]["length"] == len("Pode revisar o ofício de hoje?")


def test_messages_desk_message_reaches_the_agents_station_and_the_administrator(api_client, room):
    """The Triador (desk `recepcao`) sits at Controladoria: the clerk reads its messages, the lawyer does not (D-EN2)."""
    sent = _send(api_client, room, "lawyer", {"desk": "recepcao"}, body="O Triador marcou o caso errado.")
    assert sent.status_code == 201, sent.text
    assert sent.json()["data"]["to"] == {"kind": "desk", "desk": "recepcao", "agent_name": "Triador"}
    assert [m["body"] for m in _inbox(api_client, room["clerk"])["data"]] == ["O Triador marcou o caso errado."]
    assert len(_inbox(api_client, room["admin"])["data"]) == 1
    assert _inbox(api_client, room["lawyer"])["data"] == []

    assert api_client.post(f"/api/v1/messages/{sent.json()['data']['id']}/read", headers=room["clerk"]).status_code == 204
    assert _inbox(api_client, room["admin"])["unread"] == 0  # read by one of its readers, for all of them


@pytest.mark.parametrize("sender, to, expected", [
    ("clerk", "self", 400),
    ("clerk", "outsider", 400),
    ("clerk", {"desk": "nowhere"}, 400),
    ("clerk", {"user_id": 1, "desk": "recepcao"}, 422),
    ("outsider", "lawyer", 404),
])
def test_messages_refused_recipients_and_senders(api_client, room, make_member, sender, to, expected):
    _, outsider_id, room["outsider"] = make_member((), tenant_id=room["tenant"])
    targets = {"self": {"user_id": room["clerk_id"]}, "outsider": {"user_id": outsider_id}, "lawyer": {"user_id": room["lawyer_id"]}}
    assert _send(api_client, room, sender, targets.get(to, to) if isinstance(to, str) else to).status_code == expected


def test_messages_empty_body_is_refused(api_client, room):
    assert _send(api_client, room, "clerk", {"user_id": room["lawyer_id"]}, body="   ").status_code == 422


def test_messages_one_idempotency_key_leaves_one_message(api_client, room):
    key = _once()
    first = _send(api_client, room, "clerk", {"user_id": room["lawyer_id"]}, headers=key)
    again = _send(api_client, room, "clerk", {"user_id": room["lawyer_id"]}, headers=key)
    assert first.status_code == again.status_code == 201 and first.json() == again.json()
    assert len(_inbox(api_client, room["lawyer"])["data"]) == 1


def test_messages_another_tenant_neither_reads_nor_marks_them(api_client, room, make_member):
    message = _send(api_client, room, "clerk", {"user_id": room["lawyer_id"]}).json()["data"]
    _, _, stranger = make_member(("tenant_admin",))
    assert _inbox(api_client, stranger)["data"] == []
    assert api_client.post(f"/api/v1/messages/{message['id']}/read", headers=stranger).status_code == 404
