"""Read-only loader for Arbio's data pack (github.com/Namainchick/arbio-bbh-2026).

The pack has no licence, so it is never copied into this repo. Clone it next to
this repo, or point ARBIO_DATA_DIR at its data/ folder.
"""

import json
import os
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from pathlib import Path

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[3] / "arbio-bbh-2026" / "data"


class ArbioDataMissing(RuntimeError):
    pass


@dataclass(frozen=True)
class ArbioData:
    snapshot_now: datetime
    units: dict[str, dict]
    reservations: dict[str, dict]
    conversations: dict[str, dict]  # keyed by reservationResourceId
    people: list[dict]
    teams: dict[str, dict]  # keyed by team name, e.g. "property_management_de"
    knowledge: dict[str, list[dict]]  # keyed by linked resourceId (unit, property or city)
    properties: dict[str, dict]  # cities, properties and buildings, keyed by pmsId
    situations: dict[str, dict]  # keyed by id, e.g. "S01"


def resolve_data_dir(data_dir: str | Path | None = None) -> Path:
    path = Path(data_dir or os.getenv("ARBIO_DATA_DIR") or DEFAULT_DATA_DIR)
    if not (path / "_meta.json").is_file():
        raise ArbioDataMissing(
            f"Arbio data pack not found at {path}. Clone "
            "https://github.com/Namainchick/arbio-bbh-2026 next to this repo "
            "or set ARBIO_DATA_DIR to its data/ folder."
        )
    return path


def _read(path: Path, name: str):
    return json.loads((path / name).read_text(encoding="utf-8"))


@lru_cache(maxsize=4)
def _load(path: Path) -> ArbioData:
    meta = _read(path, "_meta.json")

    knowledge: dict[str, list[dict]] = {}
    for entry in _read(path, "knowledge.json"):
        for link in entry.get("links", []):
            knowledge.setdefault(link["resourceId"], []).append(entry)

    people = _read(path, "people.json")
    return ArbioData(
        snapshot_now=datetime.fromisoformat(meta["snapshotAt"]),
        units={u["resourceId"]: u for u in _read(path, "units.json")},
        reservations={r["resourceId"]: r for r in _read(path, "reservations.json")},
        conversations={c["reservationResourceId"]: c for c in _read(path, "conversations.json")},
        people=people,
        teams={p["name"]: p for p in people if p["type"] == "Team"},
        knowledge=knowledge,
        properties={p["pmsId"]: p for p in _read(path, "properties.json")},
        situations={s["id"]: s for s in _read(path, "situations.json")},
    )


def load_arbio_data(data_dir: str | Path | None = None) -> ArbioData:
    return _load(resolve_data_dir(data_dir).resolve())
