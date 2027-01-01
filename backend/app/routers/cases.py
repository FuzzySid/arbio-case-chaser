from fastapi import APIRouter, HTTPException

from app.arbio_data import ArbioData, ArbioDataMissing, load_arbio_data
from app.replay import case_view, state_at
from app.seed_cases import SCENARIOS

router = APIRouter(tags=["cases"])


def _data() -> ArbioData:
    try:
        return load_arbio_data()
    except ArbioDataMissing as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/cases")
def list_cases():
    """Every case as it stands at the data snapshot (Sat 28 Nov 2026, 10:00)."""
    data = _data()
    now = data.snapshot_now
    return [case_view(state_at(run(data), now).case, now) for _, run in SCENARIOS.values()]


@router.get("/replay/{scenario}")
def replay_scenario(scenario: str):
    """Every step of a situation replay, with the case as it stood after each step."""
    if scenario not in SCENARIOS:
        raise HTTPException(status_code=404, detail="Unknown scenario")
    data = _data()
    situation_id, run = SCENARIOS[scenario]
    steps = run(data)
    return {
        "scenario": situation_id,
        "title": data.situations[situation_id]["title"],
        "snapshot_at": data.snapshot_now.isoformat(),
        "steps": [step.view() for step in steps],
    }
