"""Cases built from Arbio's example situations (SITUATIONS.md in the data pack).

Facts (unit, guest, dates, handover time, who said what and when) come from the
data pack. The pack has no licence, so none of its wording is reproduced here:
every message and event text below is paraphrased, keyed by the time it happens.
Judgement calls (priority, owning team) and the team's decisions during the
replay are set by hand and labelled: "team" for the path we chose, and
"assumed" for events the data pack does not cover.
"""

from datetime import datetime

from app.arbio_data import ArbioData
from app.cases import Action, Case, Priority, Status, compute_due_at
from app.replay import ActionSpec, Event, Step, replay

AUTOMATED_SENDERS = {"Auto-reply", "Arbio (automatic message)"}
S01_UNIT, S01_RESERVATION = "unt-a80ad179fd0b", "rsv-3eeb36b503f1"
PM, GC, TECH = "property_management_de", "guest_comm_de_at", "Haustechnik Kowalczyk"


def t(value: str) -> datetime:
    """Berlin time, e.g. t("2026-11-28 10:40")."""
    return datetime.fromisoformat(f"{value}:00+01:00")


def handover_time(conversation: dict) -> datetime:
    """When the automatic replies handed the chat to the team: the last
    Auto-reply message before the first message from a colleague."""
    last_auto = None
    for message in conversation["messages"]:
        if message["isIncoming"]:
            continue
        if message["sentBy"] == "Auto-reply":
            last_auto = message
        elif message["sentBy"] not in AUTOMATED_SENDERS:
            break
    if last_auto is None:
        raise ValueError(f"No auto-reply handover in conversation {conversation['id']}")
    return datetime.fromisoformat(last_auto["date"])


def build_s01_case(data: ArbioData) -> Case:
    unit = data.units[S01_UNIT]
    reservation = data.reservations[S01_RESERVATION]
    guest = reservation["guest"]
    children = guest["composition"]["children"]

    opened_at = handover_time(data.conversations[S01_RESERVATION])
    # High, not urgent: nobody is in danger. Not medium: a small child at 15 °C
    # cannot wait for the end of the working day.
    priority = Priority.high
    book = Action(
        id="book-technician", team=PM, opened_at=opened_at, due_at=compute_due_at(priority, opened_at),
        text="Book Haustechnik Kowalczyk (weekend emergency service) and get a visit time",
    )
    return Case(
        id="case-s01",
        unit_id=S01_UNIT,
        unit_name=unit["profile"]["name"],
        reservation_id=S01_RESERVATION,
        guest_name=guest["fullName"],
        summary=(
            f"Boiler fault F.28 (it will not ignite), so the flat has lost heating and hot water and is down to "
            f"15 °C. A reset bought only a little time. {guest['composition']['adults']} adults and "
            f"{children} toddler are booked until {reservation['departureDate']}."
        ),
        priority=priority,
        # Hand over to a team, not a person. Guest Communication stays
        # responsible for the guest.
        owning_team=PM,
        next_step=book.text,
        opened_at=opened_at,
        due_at=book.due_at,
        actions=[book],
    )


# Own wording for the pack's S01 messages and events, keyed by when they happen.
# tests/test_replay.py checks that none of this text matches the pack.
PARAPHRASED_TEXT: dict[datetime, str] = {
    t("2026-11-28 07:48"): "Good morning. We woke up cold, with neither heating nor hot water. The bathroom boiler is "
                           "flashing F.28, the thermometer reads 15 degrees, and our son is only two.",
    t("2026-11-28 07:49"): "Hi Anna, sorry you are dealing with this. Please try one reset of the boiler: press and hold "
                           "the round flame-symbol button for roughly three seconds, then give it two minutes.",
    t("2026-11-28 08:31"): "We did the reset and it helped for a bit, but F.28 has returned and the radiators are cooling down.",
    t("2026-11-28 08:32"): "Thanks for giving that a go. I have escalated your case to my colleagues, and one of them will contact you soon.",
    t("2026-11-28 09:04"): "Hello Anna, Lena from Arbio here. Sorry about the cold. We are arranging a technician "
                           "and will tell you a time as soon as we have one. Until then, a portable heater is "
                           "stored in the cupboard in the hall.",
    t("2026-11-28 09:11"): "Thanks, but one heater will not cover the whole flat. Our bedroom is in the attic "
                           "and it is freezing up there.",
    t("2026-11-28 10:20"): "Any update? It keeps getting colder, and the heater only takes the edge off the living room.",
    t("2026-11-28 11:40"): "Kowalczyk offers two slots: this afternoon at 16:00 on the weekend tariff (180 EUR call-out "
                           "fee plus labour), or first thing Monday, 08:00, at the regular price.",
    t("2026-11-28 12:10"): "Automatic reply from the owner's company: away until Monday 30 November.",
    t("2026-11-28 13:30"): "Our son now has a runny nose and keeps sniffling. Please find us a hotel room for this "
                           "evening. If you cannot, we will pay for one ourselves and send you the bill.",
    t("2026-11-28 16:45"): "The ignition electrode has failed again. The replacement part arrives on Monday, "
                           "and there is no safe stopgap until then.",
    t("2026-11-28 17:10"): "So it stays cold until Monday?! We would like to be moved to another apartment, or get a refund.",
    t("2026-11-30 09:15"): "The owner, Frau Weiß, replies that she wants to talk through the boiler quote by phone first.",
}


def paraphrase(at: datetime) -> str:
    try:
        return PARAPHRASED_TEXT[at]
    except KeyError:
        raise KeyError(f"No paraphrased text for the event at {at.isoformat()}; add it to PARAPHRASED_TEXT") from None


def _conversation_events(data: ArbioData, reservation_id: str, after: datetime) -> list[Event]:
    """Who wrote after the handover, and when, from conversations.json (text paraphrased)."""
    events = []
    for message in data.conversations[reservation_id]["messages"]:
        at = datetime.fromisoformat(message["date"])
        if at <= after or message["sentBy"] in AUTOMATED_SENDERS:
            continue
        if message["isIncoming"]:
            events.append(Event(at=at, source="data", kind="guest_message",
                                by=data.conversations[reservation_id]["recipientName"], text=paraphrase(at)))
        else:
            events.append(Event(at=at, source="data", kind="team_message", by=message["sentBy"],
                                text=paraphrase(at), guest_update=True, complete=["reply-guest"]))
    return events


# What each timed S01 event does to the case, keyed by its time in situations.json.
# Guest messages need no entry: the guest-message rules handle them.
S01_SITUATION_EFFECTS: dict[datetime, dict] = {
    t("2026-11-28 11:40"): dict(
        complete=["tech-callback"],
        open=[ActionSpec(id="choose-slot", team=PM,
                         text="Choose a visit: today 16:00 with weekend surcharge, or Monday 08:00")],
        status=Status.open,
    ),
    t("2026-11-28 12:10"): dict(
        note="Owner away until Mon 30 Nov. The call-out goes ahead; the boiler decision waits for the owner.",
    ),
    t("2026-11-28 16:45"): dict(
        complete=["visit"],
        open=[ActionSpec(id="fit-part", team=TECH, due=t("2026-11-30 12:00"),
                         text="Fit the new ignition electrode (part arrives Monday)")],
        status=Status.waiting, waiting_on=TECH,
        note="No fix today, so the hotel fallback applies.",
    ),
    t("2026-11-30 09:15"): dict(
        note="Boiler replacement is a separate owner topic for Property Management. It does not block this case.",
    ),
}

# The path the team takes in this demo. "team" steps are our choices; "assumed"
# steps are outcomes the data pack does not describe.
S01_TEAM_STEPS: list[Event] = [
    Event(at=t("2026-11-28 10:40"), source="team", kind="team_message", by="Lena Hartmann",
          text="Sorry for the wait, Anna. We are calling the technician now and will confirm a time by 12:00.",
          guest_update=True, complete=["reply-guest"]),
    Event(at=t("2026-11-28 10:45"), source="team", kind="team_action", by="Sophie Wendt",
          text="Called Haustechnik Kowalczyk's weekend emergency line. Waiting for a callback.",
          complete=["book-technician"],
          open=[ActionSpec(id="tech-callback", team=TECH, text="Call back with a visit time")],
          status=Status.waiting, waiting_on=TECH),
    Event(at=t("2026-11-28 11:50"), source="team", kind="team_action", by="Sophie Wendt",
          text="Booked today 16:00 with the surcharge. A two-year-old without heating until Monday is not acceptable.",
          complete=["choose-slot"],
          open=[ActionSpec(id="visit", team=TECH, due=t("2026-11-28 17:00"), text="Visit at 16:00 and report back"),
                ActionSpec(id="tell-visit", team=GC, text="Tell Anna the technician comes at 16:00")],
          status=Status.waiting, waiting_on=TECH),
    Event(at=t("2026-11-28 11:55"), source="team", kind="team_message", by="Lena Hartmann",
          text="Good news, Anna: the technician comes today at 16:00.",
          guest_update=True, complete=["tell-visit"]),
    Event(at=t("2026-11-28 12:00"), source="team", kind="team_action", by="Sophie Wendt",
          text="Emailed the owner about the weekend call-out and the open offer for a new boiler."),
    Event(at=t("2026-11-28 13:45"), source="team", kind="team_message", by="Lena Hartmann",
          text="I am sorry your son is unwell. The technician is still coming at 16:00. "
               "If he cannot fix it today, we will book and pay a hotel for you tonight.",
          guest_update=True, complete=["reply-guest", "relocate"],
          open=[ActionSpec(id="relocate", team=GC, due=t("2026-11-28 18:00"),
                           text="If the 16:00 visit does not fix it: book a hotel for tonight")]),
    Event(at=t("2026-11-28 16:50"), source="team", kind="close_attempt", by="Sophie Wendt",
          text="Technician has been, marking the case as solved.", close_attempt=True),
    Event(at=t("2026-11-28 17:25"), source="team", kind="team_message", by="Tomás Ribeiro",
          text="Anna, we have booked a hotel nearby for tonight and Sunday, at our cost. "
               "The part arrives Monday; we will tell you as soon as the heating works.",
          guest_update=True, complete=["reply-guest", "relocate"],
          note="Compensation waits until the heating works: fix first, compensate second."),
    Event(at=t("2026-11-30 08:00"), source="assumed", kind="technician_note", by=TECH,
          text="New ignition electrode fitted. The boiler runs.",
          complete=["fit-part"],
          open=[ActionSpec(id="check-fix", team=PM, text="Check heating and hot water in the flat")],
          status=Status.open),
    Event(at=t("2026-11-30 09:00"), source="assumed", kind="team_action", by="Jonas Albrecht",
          text="Checked the flat: 21 °C, hot water works.",
          complete=["check-fix"], confirm_fix=True,
          open=[ActionSpec(id="tell-fixed", team=GC, text="Tell Anna the heating works")]),
    Event(at=t("2026-11-30 09:30"), source="assumed", kind="team_message", by="Aylin Demir",
          text="Anna, the heating and hot water work again and the flat is warm. "
               "You can move back today. We will also make up for the cold weekend.",
          guest_update=True, complete=["tell-fixed"]),
]


def s01_events(data: ArbioData, case: Case) -> list[Event]:
    situation = data.situations["S01"]
    guest = case.guest_name
    events = _conversation_events(data, case.reservation_id, after=case.opened_at)
    for item in situation["whatCanStillHappen"]:
        at = datetime.fromisoformat(item["at"])
        events.append(Event(
            at=at, source="situation", kind=item["kind"],
            by=guest if item["by"] == "guest" else item["by"], text=paraphrase(at),
            **S01_SITUATION_EFFECTS.get(at, {}),
        ))
    return events + S01_TEAM_STEPS


def replay_s01(data: ArbioData) -> list[Step]:
    case = build_s01_case(data)
    return replay(data, case, s01_events(data, case))


SCENARIOS = {"s01": ("S01", replay_s01)}
