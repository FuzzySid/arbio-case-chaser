import json
from pathlib import Path

import pytest

from app import export_static, inbox
from app.arbio_data import ArbioDataMissing, resolve_data_dir

try:
    resolve_data_dir()
except ArbioDataMissing:
    pytest.skip("Arbio data pack not present", allow_module_level=True)

from tests.helpers import copied_phrases  # noqa: E402

DEMO_DATA = Path(__file__).resolve().parents[2] / "frontend" / "public" / "demo-data.json"


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def test_export_has_every_route_the_static_frontend_serves(monkeypatch):
    monkeypatch.setattr(inbox, "draft_case_reply", lambda *a, **k: {
        "draft_reply": "Hi Anna, we are on it.", "detected_language": "en",
        "confidence": "high", "reason_if_needs_human": None})
    payload = export_static.build()
    assert {"cases", "replay", "inbox", "drafts", "approvals", "cost"} <= payload.keys()
    moments = [m["at"] for m in payload["inbox"]["moments"]]
    assert list(payload["drafts"]) == moments and list(payload["approvals"]) == moments
    assert set(payload["cost"]) == {"cheap", "mid", "premium"}
    assert len(payload["replay"]["steps"]) == 23


@pytest.mark.skipif(not DEMO_DATA.exists(), reason="demo-data.json has not been exported")
def test_committed_demo_data_has_no_wording_from_the_data_pack():
    """Covers the replay, the thread, the facts AND the model drafts in the published file."""
    payload = json.loads(DEMO_DATA.read_text(encoding="utf-8"))
    for text in _strings(payload):
        assert not copied_phrases(text), f"copied from the pack: {copied_phrases(text)[:2]} in {text[:80]!r}"
