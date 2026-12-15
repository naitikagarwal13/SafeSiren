import math
import os
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

import traci


def test_traci_smoke():
    project_root = Path(__file__).resolve().parents[1]
    config_path = project_root / "simulation" / "safesiren.sumocfg"
    route_path = project_root / "simulation" / "traffic.rou.xml"

    route_data = ET.parse(route_path).getroot()
    ambulance_id = "ambulance"
    configured_vehicle_ids = {
        vehicle.get("id") for vehicle in route_data.findall("vehicle")
    }
    assert ambulance_id in configured_vehicle_ids, (
        f"Ambulance vehicle ID {ambulance_id!r} is missing from "
        f"{route_path.relative_to(project_root)}"
    )

    sumo_binary = shutil.which("sumo") or shutil.which("sumo.exe")
    if sumo_binary is None:
        sumo_home = os.environ.get("SUMO_HOME")
        if sumo_home:
            candidate = Path(sumo_home) / "bin" / "sumo.exe"
            if candidate.is_file():
                sumo_binary = str(candidate)
    assert sumo_binary is not None, "Could not locate the SUMO command-line executable"
    assert config_path.is_file(), f"SUMO configuration not found: {config_path}"

    started = False
    try:
        traci.start([sumo_binary, "-c", str(config_path)])
        started = True

        steps_advanced = 0
        for _ in range(10):
            if traci.simulation.getMinExpectedNumber() == 0:
                break
            traci.simulationStep()
            steps_advanced += 1

        assert steps_advanced > 0, "SUMO started but the simulation did not advance"

        vehicle_ids = traci.vehicle.getIDList()
        assert vehicle_ids, "No vehicles were present after advancing the simulation"
        assert ambulance_id in vehicle_ids, (
            f"Configured ambulance {ambulance_id!r} was not present in the simulation"
        )

        vehicle_data = {}
        for vehicle_id in vehicle_ids:
            position = traci.vehicle.getPosition(vehicle_id)
            speed = traci.vehicle.getSpeed(vehicle_id)
            road_id = traci.vehicle.getRoadID(vehicle_id)
            lane_id = traci.vehicle.getLaneID(vehicle_id)
            route = traci.vehicle.getRoute(vehicle_id)

            assert len(position) == 2 and all(map(math.isfinite, position)), (
                f"Invalid position for vehicle {vehicle_id!r}: {position!r}"
            )
            assert math.isfinite(speed) and speed >= 0, (
                f"Invalid speed for vehicle {vehicle_id!r}: {speed!r}"
            )
            assert road_id, f"Missing road ID for vehicle {vehicle_id!r}"
            assert lane_id, f"Missing lane ID for vehicle {vehicle_id!r}"
            assert route, f"Missing route for vehicle {vehicle_id!r}"

            vehicle_data[vehicle_id] = {
                "position": position,
                "speed": speed,
                "road_id": road_id,
                "lane_id": lane_id,
                "route": route,
            }

        assert vehicle_data[ambulance_id]["route"], (
            f"TraCI returned no route for ambulance {ambulance_id!r}"
        )
    finally:
        if started:
            traci.close()
