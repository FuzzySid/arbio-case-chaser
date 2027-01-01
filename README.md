# Case Chaser

**From guest problem to fixed.** A prototype that tracks a guest problem as a *case* until the fix is confirmed and the guest has been told, built around one scenario from Arbio's BIG BERLIN HACK challenge.

**Live demo: https://fuzzysid.github.io/arbio-case-chaser/** (static, no server; see [The static demo](#the-static-demo))

> **Independent project.** I did not compete on Arbio's track. I built this afterwards, in my own time, because the problem interested me. It is not affiliated with or endorsed by Arbio. It started from the reply-drafting and cost-metering pieces of an earlier prototype of mine and was rebuilt around Arbio's challenge.

## The idea

Arbio's challenge has three layers. This prototype touches each one, for a single situation (S01, *the heating stops on a cold Saturday*):

1. **Solve the guest's problem without a person where possible.** Claude drafts replies to ordinary guest messages, using only a short list of facts and the current state of the case.
2. **Help the person who takes over.** Messages about health, safety, or money (a hotel, a move, a refund) skip the model entirely and go to a person, with the relevant facts beside the text box. Every reply needs a person's approval.
3. **Keep the case alive until it is really fixed.** Each case knows who still has to act and by when. Overdue actions are caught and escalated to whoever is on call. A case **cannot close** until the fix is confirmed *and* the guest has been told.

The rules come from Arbio's own `HOW_WE_WORK.md`: urgent = at once, high = 2 hours, medium = same working day, low = 24 hours; hand over to a team, not a person; fix first, compensate second.

## What you can see

| Screen | What it shows |
|---|---|
| **Cases** | S01 as it stands at the data snapshot (Sat 28 Nov 2026, 10:00 Berlin): who owns the fix, who talks to the guest, what is due when, and why the case cannot close yet. |
| **Replay** | Step through the rest of the day, 23 steps. The case reacts to each: the 10:32 deadline is missed and escalated, a health flag appears when the guest mentions her son, a 16:50 attempt to close the case is blocked, and it closes only after the fix and the guest update. |
| **Inbox** | Anna's conversation. Pick one of her four messages: ordinary ones get an AI draft, risky ones go to a person. Approving a reply shows how the case reacts. Nothing is actually sent. |
| **Cost** | Token usage of the drafts and a projection per 1,000 replies for three model tiers. |

The replay tracks the three measures the demo is about: time to first guest update, overdue actions caught, and cases closed before the fix was confirmed (must stay at zero).

## What is real and what is scripted

Being clear about this matters more than a polished demo.

- **From Arbio's data pack:** who is who, times, the reservation, the unit, team availability (for example, who is on call that weekend), and the lookup of free flats.
- **Paraphrased:** every guest message and event shown in the app is written in my own words. The data pack has no licence, so none of its text is reproduced or included in this repo. A test fails if six words in a row match the pack.
- **Scripted by me:** the team's decisions in the replay (booking the 16:00 visit, promising a hotel as a fallback) are one plausible path, marked "Team (demo path)". Monday's repair and confirmation are marked "Assumed" because the pack doesn't cover them.
- **Live:** the case rules, deadline and overdue checks, safety routing, and the model drafts in the Inbox.
- **Not built:** sending anything to a guest, multiple situations (only S01), persistence (cases are rebuilt from the replay on each request), and a real model of working hours (medium priority is simply 18:00 the same day).

## Run it locally

You need Python 3.11+ and Node 16.14+.

**1. Get the data pack** (not included here, no licence). Clone it next to this repo:

```bash
git clone https://github.com/Namainchick/arbio-bbh-2026 ../arbio-bbh-2026
```

Or set `ARBIO_DATA_DIR` to its `data/` folder.

**2. Backend**

```bash
cd backend
python3 -m venv venv
venv/bin/python -m pip install -r requirements.txt
cp .env.example .env        # then add your ANTHROPIC_API_KEY
venv/bin/python -m uvicorn app.main:app --reload
```

Cases and Replay work without an API key. Only the Inbox drafts need it.

**3. Frontend**

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Screens can be linked to directly: `#cases`, `#replay/5` (step 5), `#inbox/3` (her third message).

**Tests**

```bash
cd backend
venv/bin/python -m pytest
```

They cover the deadlines and the closing rule, the replay (including the blocked early close and the escalation), the safety routing, and that the model is never called for risky messages. The model is mocked, so no key is needed.

## The static demo

The public version needs no server and no API key. `backend/app/export_static.py` runs the scenario and asks Claude for the Inbox drafts once, then writes `frontend/public/demo-data.json`. Built with `VITE_STATIC=1`, the frontend answers every API route from that file. The draft shown for each message is the real model output from that run, and the page says so.

```bash
# regenerate the data (needs the data pack and ANTHROPIC_API_KEY; costs a few cents)
cd backend && venv/bin/python -m app.export_static

# build and preview the static site
cd ../frontend && VITE_STATIC=1 npm run build && VITE_STATIC=1 npm run preview
```

A GitHub Actions workflow (`.github/workflows/pages.yml`) publishes it to GitHub Pages on every push to `main`.

## How it is built

- **Backend:** FastAPI, Pydantic. `cases.py` holds the case model and rules, `replay.py` the engine that applies timed events to a case, `inbox.py` the safety routing and drafts, `arbio_data.py` the loader. No database: everything derives from the data pack and the scripted path.
- **Frontend:** React, TypeScript, Vite, Tailwind, React Query.
- **Model:** Anthropic Claude through `llm_client.py`, every call logged by `cost_meter.py`.

## Next

Situation S02 (late arrival, smart-lock battery), more of the guest-communication loop (voice, multiple languages), and persisted cases.
