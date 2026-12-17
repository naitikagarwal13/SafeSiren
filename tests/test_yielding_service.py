
import pytest

from backend.services.yielding_service import YieldingService


def test_yielding_is_disabled_by_default():
    service = YieldingService()

    assert service.enabled is False
    assert service.vehicles_to_yield([
        {"type": "potential_obstruction", "vehicle_id": "car_1"}
    ]) == set()


def test_enabled_service_selects_alerted_vehicles():
    service = YieldingService()
    service.enable()

    alerts = [
        {"type": "potential_obstruction", "vehicle_id": "car_1"},
        {
            "type": "potential_junction_conflict",
            "vehicle_id": "car_north_1",
        },
        {"type": "unrelated_alert", "vehicle_id": "car_2"},
        {"type": "potential_obstruction", "vehicle_id": "ambulance"},
    ]

    assert service.vehicles_to_yield(alerts) == {
        "car_1",
        "car_north_1",
    }


def test_plan_creates_speed_overrides():
    service = YieldingService(target_speed=2.0)
    service.enable()

    result = service.plan([
        {"type": "potential_obstruction", "vehicle_id": "car_1"}
    ])

    assert result["speed_overrides"] == {"car_1": 2.0}
    assert result["release_vehicle_ids"] == []
    assert result["yielding_vehicle_ids"] == ["car_1"]


def test_plan_releases_vehicle_when_alert_disappears():
    service = YieldingService()
    service.enable()

    service.plan([
        {"type": "potential_obstruction", "vehicle_id": "car_1"}
    ])

    result = service.plan([])

    assert result["speed_overrides"] == {}
    assert result["release_vehicle_ids"] == ["car_1"]
    assert result["yielding_vehicle_ids"] == []


def test_disable_releases_previous_yielding_vehicle():
    service = YieldingService()
    service.enable()

    service.plan([
        {"type": "potential_obstruction", "vehicle_id": "car_1"}
    ])

    service.disable()
    result = service.plan([])

    assert result["speed_overrides"] == {}
    assert result["release_vehicle_ids"] == ["car_1"]
    assert result["yielding_vehicle_ids"] == []


def test_negative_target_speed_is_rejected():
    with pytest.raises(ValueError):
        YieldingService(target_speed=-1)
