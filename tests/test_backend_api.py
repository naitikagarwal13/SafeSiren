from collections.abc import Iterator
import math
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.main import create_app
from backend.services.simulation_manager import SimulationError, SimulationManager


@pytest.fixture
def client() -> Iterator[TestClient]:
    manager = SimulationManager(
        PROJECT_ROOT / "simulation" / "safesiren.sumocfg"
    )
    with TestClient(create_app(manager)) as test_client:
        yield test_client


def test_health(client: TestClient) -> None:
    assert client.get("/").status_code == 200
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_simulation_operations_and_vehicle_data(client: TestClient) -> None:
    initial_status = client.get("/simulation/status")
    assert initial_status.status_code == 200
    assert initial_status.json() == {"running": False, "time": None, "vehicles": []}

    not_running = client.post("/simulation/step")
    assert not_running.status_code == 409

    started = client.post("/simulation/start")
    assert started.status_code == 200
    assert started.json()["running"] is True
    assert started.json()["time"] == 0

    duplicate_start = client.post("/simulation/start")
    assert duplicate_start.status_code == 409

    stepped = client.post("/simulation/step")
    assert stepped.status_code == 200
    assert stepped.json()["time"] == 1

    status = client.get("/simulation/status")
    assert status.status_code == 200
    data = status.json()
    assert data["running"] is True
    assert data["time"] == 1
    assert data["vehicles"]

    ambulance = next(vehicle for vehicle in data["vehicles"] if vehicle["id"] == "ambulance")
    assert len(ambulance["position"]) == 2
    assert isinstance(ambulance["speed"], (int, float))
    assert ambulance["road_id"]
    assert ambulance["lane_id"]
    assert ambulance["route"]


def test_simulation_completion_and_step_conflict(client: TestClient) -> None:
    config = ET.parse(PROJECT_ROOT / "simulation" / "safesiren.sumocfg").getroot()
    end_time = float(config.find("./time/end").get("value"))
    step_length = float(config.find("./time/step-length").get("value"))
    max_steps = math.ceil(end_time / step_length) + 1

    started = client.post("/simulation/start")
    assert started.status_code == 200
    status = started.json()

    for _ in range(max_steps):
        if not status["running"]:
            break
        response = client.post("/simulation/step")
        assert response.status_code == 200
        status = response.json()

    assert status["running"] is False
    assert status["time"] >= end_time

    final_status = client.get("/simulation/status")
    assert final_status.status_code == 200
    assert final_status.json() == status

    step_after_completion = client.post("/simulation/step")
    assert step_after_completion.status_code == 409
    assert step_after_completion.json()["detail"] == "The simulation has finished"


def test_failed_restart_preserves_completed_status(monkeypatch: pytest.MonkeyPatch) -> None:
    config_path = PROJECT_ROOT / "simulation" / "safesiren.sumocfg"
    manager = SimulationManager(config_path)
    config = ET.parse(config_path).getroot()
    end_time = float(config.find("./time/end").get("value"))
    step_length = float(config.find("./time/step-length").get("value"))

    try:
        status = manager.start()
        for _ in range(math.ceil(end_time / step_length) + 1):
            if not status["running"]:
                break
            status = manager.step()
        assert status["running"] is False

        monkeypatch.setattr(
            manager,
            "_config_path",
            config_path.with_name("missing.sumocfg"),
        )
        with pytest.raises(SimulationError, match="configuration not found"):
            manager.start()

        assert manager.status() == status
    finally:
        manager.close()


def test_yielding_can_be_enabled_and_disabled(
    client: TestClient,
) -> None:
    initial = client.get("/yielding/status")
    assert initial.status_code == 200
    assert initial.json()["enabled"] is False

    enabled = client.post("/yielding/enable")
    assert enabled.status_code == 200
    assert enabled.json()["enabled"] is True

    disabled = client.post("/yielding/disable")
    assert disabled.status_code == 200
    assert disabled.json()["enabled"] is False
    assert disabled.json()["yielding_vehicle_ids"] == []


def test_enabled_yielding_integrates_with_simulation(
    client: TestClient,
) -> None:
    started = client.post("/simulation/start")
    assert started.status_code == 200

    enabled = client.post("/yielding/enable")
    assert enabled.status_code == 200

    for _ in range(3):
        response = client.post("/simulation/step")
        assert response.status_code == 200

    status = client.get("/yielding/status")
    assert status.status_code == 200
    assert status.json()["enabled"] is True

    disabled = client.post("/yielding/disable")
    assert disabled.status_code == 200
    assert disabled.json()["enabled"] is False

