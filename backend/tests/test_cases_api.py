from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.arbio_data import ArbioDataMissing, resolve_data_dir
from app.main import app

try:
    resolve_data_dir()
except ArbioDataMissing:
    pytest.skip("Arbio data pack not present", allow_module_level=True)

client = TestClient(app)


def test_get_cases_returns_s01():
    response = client.get("/api/cases")
    assert response.status_code == 200
    cases = response.json()
    assert len(cases) == 1
    case = cases[0]
    assert case["unit_id"] == "unt-a80ad179fd0b"
    assert case["reservation_id"] == "rsv-3eeb36b503f1"
    assert case["unit_name"] == "Lindenhof Loft 31"
    assert case["guest_name"] == "Anna Zielińska"
    assert case["owning_team"] == "property_management_de"
    assert case["priority"] == "high"
    assert case["status"] == "open"
    assert datetime.fromisoformat(case["opened_at"]) == datetime.fromisoformat("2026-11-28T08:32:00+01:00")
    assert datetime.fromisoformat(case["due_at"]) == datetime.fromisoformat("2026-11-28T10:32:00+01:00")
    assert case["is_overdue"] is False
