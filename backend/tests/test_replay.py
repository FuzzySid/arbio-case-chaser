from datetime import datetime

import pytest

from app.arbio_data import ArbioDataMissing, load_arbio_data, resolve_data_dir
from app.cases import Status, is_overdue
from app.replay import state_at
from app.seed_cases import replay_s01, t

try:
    resolve_data_dir()
except ArbioDataMissing:
    pytest.skip("Arbio data pack not present", allow_module_level=True)


@pytest.fixture(scope="module")
def steps():
    return replay_s01(load_arbio_data())


def test_steps_are_in_time_order(steps):
    times = [s.at for s in steps]
    assert times == sorted(times)


def test_case_at_snapshot_matches_data(steps):
    now = datetime.fromisoformat("2026-11-28T10:00:00+01:00")
    case = state_at(steps, now).case
    assert case.status is Status.open
    assert case.next_team == "property_management_de"
    assert case.due_at == t("2026-11-28 10:32")
    assert not is_overdue(case, now)


def test_missed_technician_booking_is_caught_and_escalated(steps):
    overdue = [s for s in steps if s.kind == "overdue"]
    assert [s.at for s in overdue] == [t("2026-11-28 10:32")]
    assert any("Sophie Wendt" in e for e in overdue[0].effects)  # on call this weekend per people.json
    assert is_overdue(overdue[0].case, overdue[0].at)


def test_relocation_request_looks_up_free_flats(steps):
    hotel = next(s for s in steps if s.kind == "guest_message" and "hotel" in s.text)
    assert any("none free" in e for e in hotel.effects)
    assert "Health: runny nose" in hotel.case.flags


def test_closing_after_technician_visit_is_blocked(steps):
    attempt = next(s for s in steps if s.kind == "close_attempt")
    assert attempt.case.status is not Status.closed
    assert any(e.startswith("Blocked") for e in attempt.effects)


def test_case_closes_only_after_fix_confirmed_and_guest_told(steps):
    closed = [s for s in steps if s.case.status is Status.closed]
    first_closed = closed[0].case
    assert first_closed.fix_confirmed_at == t("2026-11-30 09:00")
    assert first_closed.guest_informed_at == t("2026-11-30 09:30")
    assert first_closed.closed_at >= first_closed.guest_informed_at
    assert steps[-1].metrics.closed_before_fix_confirmed == 0


def test_demo_measures(steps):
    metrics = steps[-1].metrics
    assert metrics.first_guest_update_minutes == 32  # 08:32 handover, 09:04 Lena's reply
    assert metrics.overdue_caught == 1
    assert metrics.close_attempts_blocked == 1


def _words(text: str) -> list[str]:
    return "".join(c.lower() if c.isalnum() else " " for c in text).split()


def test_no_wording_is_copied_from_the_unlicensed_data_pack(steps):
    """Arbio's pack has no licence: replay text must be our own, not quoted.
    Fails if any 6 consecutive words of a step also appear in the pack's messages or events."""
    import json

    from app.arbio_data import resolve_data_dir

    path = resolve_data_dir()
    situations = json.loads((path / "situations.json").read_text(encoding="utf-8"))
    pack_texts = [m["body"] for c in json.loads((path / "conversations.json").read_text(encoding="utf-8")) for m in c["messages"]]
    pack_texts += [e["text"] for s in situations for e in s["whatCanStillHappen"]]
    pack_texts += [s["whatIsGoingOn"] for s in situations]
    shingles = set()
    for text in pack_texts:
        words = _words(text)
        shingles.update(tuple(words[i:i + 6]) for i in range(len(words) - 5))
    for step in steps:
        for label, text in [("text", step.text), ("summary", step.case.summary), *[("effect", e) for e in step.effects]]:
            words = _words(text)
            copied = [" ".join(words[i:i + 6]) for i in range(len(words) - 5) if tuple(words[i:i + 6]) in shingles]
            assert not copied, f"{step.at} {label} copies the pack: {copied[:2]}"
