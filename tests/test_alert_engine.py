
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

def test_vehicles_approaching_same_next_road_generate_junction_alert():
    engine = AlertEngine(
        edge_lengths={
            "west_to_junction": 192.8,
            "north_to_junction": 192.8,
            "junction_to_hospital": 192.8,
        },
        ambulance_id="ambulance",
    )

    vehicles = [
        make_vehicle(
            "ambulance",
            "west_to_junction",
            120.0,
            ["west_to_junction", "junction_to_hospital"],
        ),
        make_vehicle(
            "car_north_1",
            "north_to_junction",
            120.0,
            ["north_to_junction", "junction_to_hospital"],
        ),
    ]

    alerts = engine.analyse(vehicles)

    junction_alerts = [
        alert
        for alert in alerts
        if alert["type"] == "potential_junction_conflict"
    ]

    assert len(junction_alerts) == 1
    assert junction_alerts[0]["vehicle_id"] == "car_north_1"
    assert junction_alerts[0]["next_road_id"] == "junction_to_hospital"
    assert junction_alerts[0]["distance"] == 72.8
    assert junction_alerts[0]["vehicle_distance_to_junction"] == 72.8


def test_vehicle_far_from_junction_does_not_generate_junction_alert():
    engine = AlertEngine(
        edge_lengths={
            "west_to_junction": 192.8,
            "north_to_junction": 192.8,
            "junction_to_hospital": 192.8,
        },
        ambulance_id="ambulance",
    )

    vehicles = [
        make_vehicle(
            "ambulance",
            "west_to_junction",
            50.0,
            ["west_to_junction", "junction_to_hospital"],
        ),
        make_vehicle(
            "car_north_1",
            "north_to_junction",
            120.0,
            ["north_to_junction", "junction_to_hospital"],
        ),
    ]

    alerts = engine.analyse(vehicles)

    junction_alerts = [
        alert
        for alert in alerts
        if alert["type"] == "potential_junction_conflict"
    ]

    assert junction_alerts == []
