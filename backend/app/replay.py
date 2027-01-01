"""Replay a case through timed events and apply Arbio's case rules at each step.

No model calls. Guest messages go through keyword rules; everything else says
what it does to the case through plain parameters (which actions it completes
or opens, whether the fix is confirmed, and so on). Deadlines are checked
between events, so an action that runs late is caught at its due time.
"""

import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

from app.arbio_data import ArbioData
from app.cases import (
    BERLIN,
    Action,
    Case,
    CaseRuleError,
    Status,
    close_blockers,
    close_case,
    compute_due_at,
    confirm_fix,
    is_overdue,
    open_actions,
    sync_next_step,
)

Source = Literal["data", "situation", "team", "assumed", "system"]

TEAM_NAMES = {
    "guest_comm_de_at": "Guest Communication",
    "property_management_de": "Property Management Berlin",
    "property_management_at": "Property Management Vienna",
    "guest_experience": "Guest Experience",
    "central_ops": "Central Ops",
    "finops": "FinOps",
}

HEALTH_WORDS = ["runny nose", "sick", "fever", "cough", "asthma", "inhaler", "ill"]
RELOCATION_WORDS = ["hotel", "another apartment", "move", "money back", "refund"]


class ActionSpec(BaseModel):
    id: str
    team: str
    text: str
    due: datetime | None = None  # None: due by the case priority, counted from the event


class Event(BaseModel):
    at: datetime
    source: Source
    kind: str
    by: str
    text: str
    complete: list[str] = []
    open: list[ActionSpec] = []
    status: Status | None = None
    waiting_on: str | None = None  # used when status is "waiting"
    guest_update: bool = False
    confirm_fix: bool = False
    close_attempt: bool = False
    note: str | None = None


class Metrics(BaseModel):
    first_guest_update_minutes: int | None = None
    overdue_caught: int = 0
    close_attempts_blocked: int = 0
    closed_before_fix_confirmed: int = 0


class Step(BaseModel):
    at: datetime
    source: Source
    kind: str
    by: str
    text: str
    effects: list[str]
    case: Case  # the case right after this step
    metrics: Metrics

    def view(self) -> dict:
        data = self.model_dump(mode="json", exclude={"case"})
        return {**data, "case": case_view(self.case, self.at)}


def team_name(team: str) -> str:
    return TEAM_NAMES.get(team, team)


def hhmm(value: datetime) -> str:
    return value.astimezone(BERLIN).strftime("%H:%M")


def day_hhmm(value: datetime) -> str:
    return value.astimezone(BERLIN).strftime("%a %d %b %H:%M")


def case_view(case: Case, at: datetime) -> dict:
    return {
        **case.model_dump(mode="json"),
        "is_overdue": is_overdue(case, at),
        "close_blockers": close_blockers(case),
        "as_of": at.isoformat(),
    }


def _matches(text: str, words: list[str]) -> list[str]:
    lowered = text.casefold()
    return [w for w in words if re.search(rf"\b{re.escape(w)}\b", lowered)]


def on_call_contact(data: ArbioData, team: str, at: datetime) -> str | None:
    """On weekends, the team member whose availability says they are on call."""
    record = data.teams.get(team)
    if record is None or at.astimezone(BERLIN).weekday() < 5:
        return None
    for person in data.people:
        availability = (person.get("attributes") or {}).get("availability", "")
        if person.get("parent") == record["_id"] and availability.casefold().startswith("on call"):
            return person["name"]
    return None


def free_units(data: ArbioData, unit_id: str, guests: int, start: date, end: date) -> list[dict]:
    """Units in the same city that fit the guests and have no booking overlapping the dates."""
    city = data.units[unit_id]["parent"].split(".")[0]
    busy = {
        r["unitResourceId"]
        for r in data.reservations.values()
        if r["lifecycleState"] not in ("cancelled", "expired", "no_show")
        and date.fromisoformat(r["arrivalDate"]) < end
        and date.fromisoformat(r["departureDate"]) > start
    }
    return [
        u for u in data.units.values()
        if u["resourceId"] != unit_id
        and u["parent"].split(".")[0] == city
        and u["maxOccupancy"] >= guests
        and u["resourceId"] not in busy
    ]


class _Replay:
    def __init__(self, data: ArbioData, case: Case):
        self.data = data
        self.case = case.model_copy(deep=True)
        self.metrics = Metrics()
        self.reservation = data.reservations[case.reservation_id]
        self.steps: list[Step] = []
        sync_next_step(self.case)

    # Helpers that change the case in place and describe what changed.

    def _open(self, spec: ActionSpec, at: datetime) -> str:
        due = spec.due or compute_due_at(self.case.priority, at)
        self.case.actions.append(Action(id=spec.id, team=spec.team, text=spec.text, due_at=due, opened_at=at))
        return f"New action for {team_name(spec.team)}: {spec.text} (due {day_hhmm(due)})"

    def _complete(self, action_id: str, at: datetime) -> str | None:
        for action in open_actions(self.case):
            if action.id == action_id:
                action.done_at = at
                late = " (late)" if at > action.due_at else ""
                return f"Done{late}: {action.text}"
        return None

    def _has_open(self, action_id: str) -> bool:
        return any(a.id == action_id for a in open_actions(self.case))

    def _record(self, event: Event, effects: list[str]) -> None:
        sync_next_step(self.case)
        self.steps.append(Step(
            at=event.at, source=event.source, kind=event.kind, by=event.by, text=event.text,
            effects=effects, case=self.case.model_copy(deep=True), metrics=self.metrics.model_copy(),
        ))

    # Rules.

    def check_deadlines(self, until: datetime) -> None:
        late = [a for a in open_actions(self.case) if not a.overdue_flagged and a.due_at < until]
        for action in late:
            action.overdue_flagged = True
            self.metrics.overdue_caught += 1
            owner = action.team if action.team in self.data.teams else self.case.owning_team
            contact = on_call_contact(self.data, owner, action.due_at)
            escalation = f"Escalated to {team_name(owner)}" + (f" on call: {contact}" if contact else "")
            self._record(Event(
                at=action.due_at, source="system", kind="overdue", by="Case Chaser",
                text=f"Deadline passed: {action.text}",
            ), [f"Overdue, owed by {team_name(action.team)}", escalation])

    def guest_message(self, event: Event) -> list[str]:
        effects = []
        first_name = self.case.guest_name.split()[0]
        if self._has_open("reply-guest"):
            waiting = next(a for a in open_actions(self.case) if a.id == "reply-guest")
            effects.append(f"Guest asks again; still waiting for a reply since {hhmm(waiting.opened_at)}")
        else:
            effects.append(self._open(ActionSpec(id="reply-guest", team=self.case.guest_team,
                                                 text=f"Reply to {first_name}"), event.at))

        health = _matches(event.text, HEALTH_WORDS)
        if health:
            flag = f"Health: {', '.join(health)}"
            if flag not in self.case.flags:
                self.case.flags.append(flag)
            effects.append(f"Flagged: {flag}")

        if _matches(event.text, RELOCATION_WORDS):
            guests = self.reservation["guest"]["composition"]["numberOfGuests"]
            start = event.at.astimezone(BERLIN).date()
            end = date.fromisoformat(self.reservation["departureDate"])
            options = free_units(self.data, self.case.unit_id, guests, start, end)
            city = self.data.properties[self.data.units[self.case.unit_id]["parent"].split(".")[0]]["city"]
            span = f"{start:%d %b} to {end:%d %b}"
            if options:
                names = ", ".join(u["profile"]["name"] for u in options)
                effects.append(f"Looked up free flats in {city} for {guests} guests, {span}: {names}")
                text = f"Offer a move to {options[0]['profile']['name']} (hold it first)"
            else:
                effects.append(f"Looked up free flats in {city} for {guests} guests, {span}: none free")
                text = "Decide on a hotel: no free flat to move to"
            if self._has_open("relocate"):
                effects.append("A move or hotel is already being handled")
            else:
                effects.append(self._open(ActionSpec(id="relocate", team=self.case.guest_team, text=text), event.at))
        return effects

    def apply(self, event: Event) -> None:
        self.check_deadlines(event.at)
        effects: list[str] = []
        if event.kind == "guest_message":
            effects += self.guest_message(event)
        for action_id in event.complete:
            done = self._complete(action_id, event.at)
            if done:
                effects.append(done)
        if event.confirm_fix:
            self.case = confirm_fix(self.case, event.at)
            effects.append("Fix confirmed")
        elif event.status is not None:
            self.case.status = event.status
            self.case.waiting_on = event.waiting_on if event.status is Status.waiting else None
            effects.append(f"Waiting on {event.waiting_on}" if event.status is Status.waiting else f"Status: {event.status.value}")
        if event.confirm_fix:
            self.case.waiting_on = None
        if event.guest_update:
            self.case.last_guest_update_at = event.at
            if self.case.first_guest_update_at is None:
                self.case.first_guest_update_at = event.at
                self.metrics.first_guest_update_minutes = int((event.at - self.case.opened_at).total_seconds() // 60)
            if self.case.fix_confirmed_at is not None and event.at >= self.case.fix_confirmed_at:
                self.case.guest_informed_at = event.at
                effects.append("Guest told about the fix")
            else:
                effects.append("Guest updated")
        for spec in event.open:
            effects.append(self._open(spec, event.at))
        if event.close_attempt:
            try:
                self.case = close_case(self.case, event.at)
                effects.append("Case closed")
            except CaseRuleError as exc:
                self.metrics.close_attempts_blocked += 1
                effects.append(f"Blocked: {exc}")
        if event.note:
            effects.append(event.note)
        self._record(event, effects)
        self.auto_close(event.at)

    def auto_close(self, at: datetime) -> None:
        case = self.case
        if case.status is Status.fix_confirmed and not close_blockers(case) and not open_actions(case):
            self.case = close_case(case, at)
            if self.case.fix_confirmed_at is None or self.case.fix_confirmed_at > at:
                self.metrics.closed_before_fix_confirmed += 1
            self._record(Event(
                at=at, source="system", kind="case_closed", by="Case Chaser",
                text="Case closed: the fix is confirmed and the guest has been told",
            ), [f"Fix confirmed {day_hhmm(case.fix_confirmed_at)}", f"Guest told {day_hhmm(case.guest_informed_at)}"])


def replay(data: ArbioData, case: Case, events: list[Event]) -> list[Step]:
    run = _Replay(data, case)
    opened = Event(
        at=case.opened_at, source="system", kind="case_opened", by="Case Chaser",
        text=f"Case opened: {case.summary}",
    )
    run._record(opened, [
        f"Priority {case.priority.value}",
        f"Fix owned by {team_name(case.owning_team)}; {team_name(case.guest_team)} talks to the guest",
    ] + [f"Action for {team_name(a.team)}: {a.text} (due {day_hhmm(a.due_at)})" for a in case.actions])
    for event in sorted(events, key=lambda e: e.at):
        run.apply(event)
    return run.steps


def state_at(steps: list[Step], at: datetime) -> Step:
    """The last step at or before `at` (the case as it stood then)."""
    current = steps[0]
    for step in steps:
        if step.at > at:
            break
        current = step
    return current


def preview_reply(data: ArbioData, case: Case, at: datetime, by: str, text: str) -> Step:
    """What approving a reply to the guest does to `case`, applied to a copy (nothing is stored)."""
    run = _Replay(data, case)
    run.apply(Event(at=at, source="team", kind="team_message", by=by, text=text,
                    guest_update=True, complete=["reply-guest"]))
    return next(step for step in run.steps if step.kind == "team_message")
