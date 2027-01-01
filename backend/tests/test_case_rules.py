from datetime import datetime, timedelta

import pytest

from app.cases import (
    BERLIN,
    Case,
    CaseRuleError,
    Priority,
    Status,
    close_blockers,
    close_case,
    compute_due_at,
    confirm_fix,
    is_overdue,
    mark_guest_informed,
)

OPENED = datetime(2026, 11, 28, 8, 32, tzinfo=BERLIN)


def make_case(priority: Priority = Priority.high, opened_at: datetime = OPENED) -> Case:
    return Case(
        id="case-test",
        unit_id="unt-test",
        unit_name="Test Flat",
        reservation_id="rsv-test",
        guest_name="Test Guest",
        summary="Something is broken",
        priority=priority,
        owning_team="property_management_de",
        next_step="Fix it",
        opened_at=opened_at,
        due_at=compute_due_at(priority, opened_at),
    )


# Deadlines

def test_urgent_is_due_at_once():
    assert compute_due_at(Priority.urgent, OPENED) == OPENED


def test_high_is_due_within_two_hours():
    assert compute_due_at(Priority.high, OPENED) == OPENED + timedelta(hours=2)


def test_low_is_due_within_24_hours():
    assert compute_due_at(Priority.low, OPENED) == OPENED + timedelta(hours=24)


def test_medium_is_due_end_of_same_working_day():
    assert compute_due_at(Priority.medium, OPENED) == datetime(2026, 11, 28, 18, 0, tzinfo=BERLIN)


def test_medium_after_working_hours_is_due_next_day():
    late = datetime(2026, 11, 28, 21, 15, tzinfo=BERLIN)
    assert compute_due_at(Priority.medium, late) == datetime(2026, 11, 29, 18, 0, tzinfo=BERLIN)


def test_deadline_requires_timezone():
    with pytest.raises(ValueError):
        compute_due_at(Priority.high, datetime(2026, 11, 28, 8, 32))


def test_overdue_only_after_due_time():
    case = make_case()
    assert not is_overdue(case, case.due_at)
    assert is_overdue(case, case.due_at + timedelta(minutes=1))


def test_closed_case_is_never_overdue():
    case = make_case()
    t = OPENED + timedelta(minutes=30)
    closed = close_case(mark_guest_informed(confirm_fix(case, t), t), t)
    assert not is_overdue(closed, closed.due_at + timedelta(days=3))


# Closing rule: fix confirmed AND guest told

def test_cannot_close_without_confirmed_fix():
    case = mark_guest_informed(make_case(), OPENED)
    with pytest.raises(CaseRuleError):
        close_case(case, OPENED)


def test_cannot_close_when_guest_not_told():
    case = confirm_fix(make_case(), OPENED)
    with pytest.raises(CaseRuleError):
        close_case(case, OPENED)


def test_telling_guest_before_the_fix_does_not_count():
    t = OPENED + timedelta(hours=1)
    case = confirm_fix(mark_guest_informed(make_case(), OPENED), t)
    with pytest.raises(CaseRuleError):
        close_case(case, t)


def test_close_blockers_list_what_is_missing():
    case = make_case()
    assert close_blockers(case) == ["Fix not confirmed", "Guest not told about the fix"]
    fixed = confirm_fix(case, OPENED)
    assert close_blockers(fixed) == ["Guest not told about the fix"]
    assert close_blockers(mark_guest_informed(fixed, OPENED)) == []


def test_closes_when_fix_confirmed_and_guest_told():
    t = OPENED + timedelta(hours=1)
    case = mark_guest_informed(confirm_fix(make_case(), t), t)
    closed = close_case(case, t)
    assert closed.status is Status.closed
    assert closed.closed_at == t
