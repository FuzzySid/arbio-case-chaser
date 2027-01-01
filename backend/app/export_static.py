"""Export everything the public demo shows to one JSON file, so it can be hosted with no server.

    cd backend && venv/bin/python -m app.export_static

Runs the S01 scenario and asks Claude for the Inbox drafts (this needs ANTHROPIC_API_KEY and
costs a few cents), then writes frontend/public/demo-data.json. The frontend reads that file
when built with VITE_STATIC=1. The text in it is paraphrased (see seed_cases.py); a test checks
that nothing in it matches Arbio's unlicensed data pack.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from app import inbox
from app.arbio_data import load_arbio_data
from app.llm_client import TIER_MODELS
from app.replay import case_view, state_at
from app.routers.cost import cost_summary
from app.seed_cases import replay_s01

OUTPUT = Path(__file__).resolve().parents[2] / "frontend" / "public" / "demo-data.json"


def build() -> dict:
    data = load_arbio_data()
    steps = replay_s01(data)
    snapshot = data.snapshot_now
    overview = inbox.overview(data)
    drafts, approvals = {}, {}
    for moment in overview["moments"]:
        at = datetime.fromisoformat(moment["at"])
        drafts[moment["at"]] = inbox.draft(data, at)
        # What approving does to the case does not depend on the wording, so one run per message is enough.
        approvals[moment["at"]] = inbox.approve(data, at, "Approved reply")
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "drafted_by": TIER_MODELS["mid"],
        "cases": [case_view(state_at(steps, snapshot).case, snapshot)],
        "replay": {
            "scenario": "S01",
            "title": data.situations["S01"]["title"],
            "snapshot_at": snapshot.isoformat(),
            "steps": [step.view() for step in steps],
        },
        "inbox": overview,
        "drafts": drafts,
        "approvals": approvals,
        "cost": {tier: cost_summary(tier=tier) for tier in ("cheap", "mid", "premium")},
    }


def main() -> None:
    payload = build()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT} ({OUTPUT.stat().st_size // 1024} KB)")
    for at, draft in payload["drafts"].items():
        print(at[11:16], draft["confidence"], "|", (draft["draft_reply"] or draft["reason_if_needs_human"])[:90])


if __name__ == "__main__":
    main()
