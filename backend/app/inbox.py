"""Inbox for situation S01: Anna's thread, safety routing, grounded drafts, and what approving a reply does to the case.

Nothing is sent anywhere. A person approves a reply; the replay engine then shows
how the case reacts (applied to a copy). Wording is paraphrased (see seed_cases.py).
"""

from datetime import datetime, timedelta

from app.agents.reply_drafter import draft_case_reply, safety_reason
from app.arbio_data import ArbioData
from app.replay import Step, case_view, preview_reply, state_at
from app.seed_cases import S01_RESERVATION, build_s01_case, paraphrase, replay_s01, t

DAY_START = t("2026-11-28 00:00")

# Facts the drafter may use, in our own words. The drafter sees these and the case
# state, never the raw data pack.
S01_FACTS = [
    "Flat: Lindenhof Loft 31, top floor of the back building. A gas boiler in the bathroom (installed 2009) "
    "provides both heating and hot water.",
    "Boiler fault F.28 means it failed to ignite. A guest may reset it once; if the fault returns within the hour, "
    "a technician is needed. Guests must not do anything else to the boiler.",
    "Anna already did the reset and the fault came back. A portable electric heater is in the hallway cupboard; "
    "it only warms the living room.",
    "Nobody at Arbio touches the boiler. Haustechnik Kowalczyk is the technician; at weekends they work as an "
    "emergency service with a surcharge.",
]


def thread(data: ArbioData, steps: list[Step]) -> list[dict]:
    """Every message in S01, oldest first: the morning's chat from the pack, then the replay's messages."""
    case = steps[0].case
    messages = []
    for message in data.conversations[S01_RESERVATION]["messages"]:
        at = datetime.fromisoformat(message["date"])
        if at < DAY_START or at > case.opened_at:
            continue
        messages.append({
            "at": at.isoformat(),
            "sender": "guest" if message["isIncoming"] else "auto",
            "name": case.guest_name if message["isIncoming"] else "Automatic reply",
            "text": paraphrase(at),
            "source": "data",
        })
    for step in steps:
        if step.kind in ("guest_message", "team_message"):
            messages.append({
                "at": step.at.isoformat(),
                "sender": "guest" if step.kind == "guest_message" else "team",
                "name": step.by,
                "text": step.text,
                "source": step.source,
            })
    return sorted(messages, key=lambda m: m["at"])


def moments(steps: list[Step]) -> list[Step]:
    """The guest messages that arrive after the handover: each one needs an answer."""
    opened = steps[0].case.opened_at
    return [s for s in steps if s.kind == "guest_message" and s.at > opened]


def overview(data: ArbioData) -> dict:
    steps = replay_s01(data)
    case = steps[0].case
    return {
        "guest_name": case.guest_name,
        "unit_name": case.unit_name,
        "channel": "Booking.com",
        "language": data.reservations[S01_RESERVATION]["guest"]["preferredLanguage"],
        "facts": S01_FACTS,
        "messages": thread(data, steps),
        "moments": [
            {"at": s.at.isoformat(), "text": s.text, "case": case_view(s.case, s.at)} for s in moments(steps)
        ],
    }


def _moment(steps: list[Step], at: datetime) -> Step:
    for step in moments(steps):
        if step.at == at:
            return step
    raise KeyError(at.isoformat())


def _case_state_text(step: Step) -> str:
    case = step.case
    lines = [f"Status: {case.status.value}. Priority: {case.priority.value}."]
    for action in case.actions:
        if action.done_at is None:
            lines.append(f"Open: {action.text} (owner: {action.team}, due {action.due_at.strftime('%H:%M')}).")
    if case.last_guest_update_at:
        lines.append(f"The guest was last updated at {case.last_guest_update_at.strftime('%H:%M')}.")
    return "\n".join(lines)


def draft(data: ArbioData, at: datetime) -> dict:
    steps = replay_s01(data)
    step = _moment(steps, at)
    history = [m for m in thread(data, steps) if m["at"] <= at.isoformat()]
    base = {"at": at.isoformat(), "facts": S01_FACTS}
    routed = safety_reason(step.text)
    if routed:
        category, reason = routed
        return {**base, "draft_reply": None, "detected_language": "en", "confidence": "needs_human",
                "reason_if_needs_human": reason, "category": category}
    result = draft_case_reply(
        [{"sender": m["sender"], "text": m["text"]} for m in history], S01_FACTS, _case_state_text(step),
        language=data.reservations[S01_RESERVATION]["guest"]["preferredLanguage"],
    )
    return {**base, **result, "category": None}


def approve(data: ArbioData, at: datetime, text: str, by: str = "Guest Communication") -> dict:
    steps = replay_s01(data)
    step = _moment(steps, at)
    sent_at = at + timedelta(minutes=5)
    after = preview_reply(data, step.case, sent_at, by, text)
    return {
        "sent_at": sent_at.isoformat(),
        "effects": after.effects,
        "case": case_view(after.case, sent_at),
    }
