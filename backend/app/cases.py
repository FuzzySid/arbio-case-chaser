"""Case model and Arbio's case rules (see HOW_WE_WORK.md in the data pack).

- How fast: urgent at once, high within 2 hours, medium the same working day,
  low within 24 hours.
- A case is done only when the fix is confirmed AND the guest has been told.
"""

from datetime import datetime, time, timedelta
from enum import Enum
from zoneinfo import ZoneInfo

from pydantic import BaseModel

BERLIN = ZoneInfo("Europe/Berlin")

# Simplification: "same working day" means 18:00 Berlin time, or 18:00 the next
# day when the case opens after 18:00. Weekends and team hours are ignored.
END_OF_WORKING_DAY = time(18, 0)


class Priority(str, Enum):
    urgent = "urgent"
    high = "high"
    medium = "medium"
    low = "low"


class Status(str, Enum):
    open = "open"
    waiting = "waiting"
    fix_confirmed = "fix_confirmed"
    closed = "closed"


class CaseRuleError(ValueError):
    pass


class Action(BaseModel):
    """Something one team (or an outside company) still owes on the case."""

    id: str
    team: str
    text: str
    due_at: datetime
    opened_at: datetime
    done_at: datetime | None = None
    overdue_flagged: bool = False


class Case(BaseModel):
    id: str
    unit_id: str
    unit_name: str
    reservation_id: str
    guest_name: str
    summary: str
    priority: Priority
    owning_team: str
    # Hand over to a team, not a person: Guest Communication stays responsible
    # for the guest while another team owns the fix.
    guest_team: str = "guest_comm_de_at"
    status: Status = Status.open
    # Next step and due time mirror the earliest open action when there are actions.
    next_step: str
    next_team: str | None = None
    opened_at: datetime
    due_at: datetime
    waiting_on: str | None = None
    flags: list[str] = []
    actions: list[Action] = []
    first_guest_update_at: datetime | None = None
    last_guest_update_at: datetime | None = None
    fix_confirmed_at: datetime | None = None
    guest_informed_at: datetime | None = None
    closed_at: datetime | None = None


def open_actions(case: Case) -> list[Action]:
    return sorted((a for a in case.actions if a.done_at is None), key=lambda a: a.due_at)


def sync_next_step(case: Case) -> None:
    """Point next_step / next_team / due_at at the earliest open action (in place)."""
    pending = open_actions(case)
    if pending:
        first = pending[0]
        case.next_step, case.next_team, case.due_at = first.text, first.team, first.due_at
    elif case.actions:
        case.next_step, case.next_team = "Nothing open", None


def compute_due_at(priority: Priority, opened_at: datetime) -> datetime:
    if opened_at.tzinfo is None:
        raise ValueError("opened_at must be timezone-aware")
    if priority is Priority.urgent:
        return opened_at
    if priority is Priority.high:
        return opened_at + timedelta(hours=2)
    if priority is Priority.low:
        return opened_at + timedelta(hours=24)
    local = opened_at.astimezone(BERLIN)
    day = local.date() if local.time() <= END_OF_WORKING_DAY else local.date() + timedelta(days=1)
    return datetime.combine(day, END_OF_WORKING_DAY, tzinfo=BERLIN)


def is_overdue(case: Case, now: datetime) -> bool:
    if case.status is Status.closed:
        return False
    if case.actions:
        return any(a.overdue_flagged or now > a.due_at for a in open_actions(case))
    return now > case.due_at


def confirm_fix(case: Case, at: datetime) -> Case:
    if case.status is Status.closed:
        raise CaseRuleError("Case is already closed")
    return case.model_copy(update={"status": Status.fix_confirmed, "fix_confirmed_at": at})


def mark_guest_informed(case: Case, at: datetime) -> Case:
    return case.model_copy(update={"guest_informed_at": at})


def close_blockers(case: Case) -> list[str]:
    """Why the case cannot close yet. Empty when it can."""
    if case.status is Status.closed:
        return []
    blockers = []
    if case.status is not Status.fix_confirmed or case.fix_confirmed_at is None:
        blockers.append("Fix not confirmed")
    if case.guest_informed_at is None or (
        case.fix_confirmed_at is not None and case.guest_informed_at < case.fix_confirmed_at
    ):
        blockers.append("Guest not told about the fix")
    return blockers


def close_case(case: Case, at: datetime) -> Case:
    blockers = close_blockers(case)
    if case.status is Status.closed:
        raise CaseRuleError("Case is already closed")
    if blockers:
        raise CaseRuleError("Cannot close: " + "; ".join(blockers))
    return case.model_copy(update={"status": Status.closed, "closed_at": at})
