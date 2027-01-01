from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app import inbox
from app.agents.reply_drafter import safety_reason
from app.arbio_data import ArbioDataMissing, load_arbio_data, resolve_data_dir
from app.main import app
from app.seed_cases import t

try:
    resolve_data_dir()
except ArbioDataMissing:
    pytest.skip("Arbio data pack not present", allow_module_level=True)

client = TestClient(app)
DRAFT = {"draft_reply": "Hi Anna, we are on it.", "detected_language": "en",
         "confidence": "high", "reason_if_needs_human": None}


@pytest.mark.parametrize("text,category", [
    ("There is black mould in the bathroom", "safety"),
    ("My daughter has asthma and coughed all night", "health"),
    ("I am locked out and the door will not open", "safety"),
    ("Wir sind ausgesperrt", "safety"),
    ("Please can we have a hotel tonight", "money_or_move"),
    ("We want to move to another apartment", "money_or_move"),
    ("I want a refund", "risk"),
])
def test_risky_messages_go_to_a_person(text, category):
    assert safety_reason(text)[0] == category


@pytest.mark.parametrize("text", ["What is the wifi password?", "Please remove the bin bags", "Any update?"])
def test_ordinary_messages_are_drafted(text):
    assert safety_reason(text) is None


def test_four_guest_messages_after_the_handover():
    overview = inbox.overview(load_arbio_data())
    assert [m["at"][11:16] for m in overview["moments"]] == ["09:11", "10:20", "13:30", "17:10"]
    assert overview["messages"][0]["at"].startswith("2026-11-28T07:48")  # the morning's chat, not earlier stays


def test_health_and_money_messages_never_reach_the_model(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("the model must not be called for this message")
    monkeypatch.setattr(inbox, "draft_case_reply", fail)
    data = load_arbio_data()
    for when, category in [("2026-11-28 13:30", "health"), ("2026-11-28 17:10", "money_or_move")]:
        result = inbox.draft(data, t(when))
        assert result["confidence"] == "needs_human" and result["draft_reply"] is None
        assert result["category"] == category


def test_ordinary_message_is_drafted_from_facts_and_case_state(monkeypatch):
    seen = {}

    def fake(messages, facts, case_state, language="en"):
        seen.update(messages=messages, facts=facts, case_state=case_state, language=language)
        return DRAFT
    monkeypatch.setattr(inbox, "draft_case_reply", fake)
    result = inbox.draft(load_arbio_data(), t("2026-11-28 10:20"))
    assert result["draft_reply"] == DRAFT["draft_reply"]
    assert seen["language"] == "en"
    assert seen["facts"] == inbox.S01_FACTS
    assert "Book Haustechnik Kowalczyk" in seen["case_state"]  # the open action at 10:20
    assert seen["messages"][-1]["sender"] == "guest"
    assert all(m["at"] <= "2026-11-28T10:20:00+01:00" for m in inbox.thread(load_arbio_data(), inbox.replay_s01(load_arbio_data()))[: len(seen["messages"])])


def test_approving_a_reply_completes_the_reply_action_but_does_not_close_the_case():
    result = inbox.approve(load_arbio_data(), t("2026-11-28 10:20"), "Hi Anna, we are on it.")
    assert "Done: Reply to Anna" in result["effects"]
    case = result["case"]
    assert case["status"] != "closed"
    assert case["close_blockers"] == ["Fix not confirmed", "Guest not told about the fix"]
    assert not [a for a in case["actions"] if a["id"] == "reply-guest" and a["done_at"] is None]


def test_api_returns_a_clear_503_when_the_key_is_rejected(monkeypatch):
    import anthropic
    import httpx

    def reject(*args, **kwargs):
        response = httpx.Response(401, request=httpx.Request("POST", "https://api.anthropic.com"))
        raise anthropic.AuthenticationError("invalid x-api-key", response=response, body=None)
    monkeypatch.setattr(inbox, "draft_case_reply", reject)
    response = client.post("/api/inbox/s01/draft", json={"at": "2026-11-28T10:20:00+01:00"})
    assert response.status_code == 503
    assert "API key" in response.json()["detail"]


def test_unknown_moment_is_a_404():
    assert client.post("/api/inbox/s01/draft", json={"at": "2026-11-28T03:00:00+01:00"}).status_code == 404


def test_inbox_thread_wording_is_not_copied_from_the_pack():
    from tests.helpers import copied_phrases
    data = load_arbio_data()
    for message in inbox.overview(data)["messages"]:
        assert not copied_phrases(message["text"]), message
