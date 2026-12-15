
from backend.services.alert_engine import AlertEngine, VehicleSnapshot


def make_vehicle(
    vehicle_id: str,
    road_id: str,
    lane_position: float,
    route: list[str],
) -> VehicleSnapshot:
    return VehicleSnapshot(
        vehicle_id=vehicle_id,
        position=(0.0, 0.0),
        speed=10.0,
        road_id=road_id,
        lane_id=f"{road_id}_0",
        lane_position=lane_position,
        route=route,
    )


def test_vehicle_ahead_on_same_road_generates_alert():
    engine = AlertEngine(
        edge_lengths={"road_a": 200.0},
        ambulance_id="ambulance",
    )

    vehicles = [
        make_vehicle("ambulance", "road_a", 50.0, ["road_a", "road_b"]),
        make_vehicle("car_1", "road_a", 90.0, ["road_a", "road_b"]),
    ]

    alerts = engine.analyse(vehicles)

    assert len(alerts) == 1
    assert alerts[0]["vehicle_id"] == "car_1"
    assert alerts[0]["distance"] == 40.0


def test_vehicle_behind_ambulance_does_not_generate_alert():
    engine = AlertEngine(
        edge_lengths={"road_a": 200.0},
        ambulance_id="ambulance",
    )

    vehicles = [
        make_vehicle("ambulance", "road_a", 100.0, ["road_a", "road_b"]),
        make_vehicle("car_1", "road_a", 60.0, ["road_a", "road_b"]),
    ]

    alerts = engine.analyse(vehicles)

    assert alerts == []


def test_vehicle_on_unrelated_road_does_not_generate_alert():
    engine = AlertEngine(
        edge_lengths={"road_a": 200.0},
        ambulance_id="ambulance",
    )

    vehicles = [
        make_vehicle("ambulance", "road_a", 50.0, ["road_a", "road_b"]),
        make_vehicle("car_1", "road_c", 90.0, ["road_c", "road_d"]),
    ]

    alerts = engine.analyse(vehicles)

    assert alerts == []
