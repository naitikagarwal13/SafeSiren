

import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

import traci

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.services.alert_engine import AlertEngine, VehicleSnapshot
from backend.services.yielding_service import YieldingService

CONFIG_PATH = PROJECT_ROOT / "simulation" / "safesiren.sumocfg"
AMBULANCE_ID = "ambulance"


def find_sumo_binary() -> str:
    binary = shutil.which("sumo") or shutil.which("sumo.exe")

    if binary:
        return binary

    sumo_home = os.environ.get("SUMO_HOME")
    if sumo_home:
        candidate = Path(sumo_home) / "bin" / "sumo.exe"
        if candidate.is_file():
            return str(candidate)

    raise RuntimeError(
        "Could not locate SUMO. Check SUMO_HOME and your installation."
    )


def read_vehicle_state(
    connection: Any,
) -> tuple[list[VehicleSnapshot], dict[str, float]]:
    vehicles = []
    route_edges: set[str] = set()

    for vehicle_id in connection.vehicle.getIDList():
        route = list(connection.vehicle.getRoute(vehicle_id))
        route_edges.update(route)

        position = connection.vehicle.getPosition(vehicle_id)

        vehicles.append(
            VehicleSnapshot(
                vehicle_id=vehicle_id,
                position=(float(position[0]), float(position[1])),
                speed=float(connection.vehicle.getSpeed(vehicle_id)),
                road_id=connection.vehicle.getRoadID(vehicle_id),
                lane_id=connection.vehicle.getLaneID(vehicle_id),
                lane_position=float(
                    connection.vehicle.getLanePosition(vehicle_id)
                ),
                route=route,
            )
        )

    edge_lengths: dict[str, float] = {}

    for lane_id in connection.lane.getIDList():
        edge_id = connection.lane.getEdgeID(lane_id)

        if edge_id in route_edges:
            edge_lengths[edge_id] = max(
                edge_lengths.get(edge_id, 0.0),
                float(connection.lane.getLength(lane_id)),
            )

    return vehicles, edge_lengths


def run_scenario(use_yielding: bool) -> dict[str, Any]:
    label = f"safesiren-evaluation-{int(use_yielding)}"
    connection = None

    result: dict[str, Any] = {
        "scenario": "yielding" if use_yielding else "baseline",
        "arrived": False,
        "travel_time_seconds": None,
        "arrival_time_seconds": None,
        "yielding_steps": 0,
        "yielding_vehicle_ids": [],
    }

    yielding_service = YieldingService(target_speed=2.0)

    if use_yielding:
        yielding_service.enable()

    try:
        traci.start(
            [find_sumo_binary(), "-c", str(CONFIG_PATH)],
            label=label,
        )
        connection = traci.getConnection(label)

        departure_time = None
        end_time = float(connection.simulation.getEndTime())

        while connection.simulation.getTime() < end_time:
            vehicles, edge_lengths = read_vehicle_state(connection)

            ambulance = next(
                (
                    vehicle
                    for vehicle in vehicles
                    if vehicle.vehicle_id == AMBULANCE_ID
                ),
                None,
            )

            if ambulance is not None and departure_time is None:
                departure_time = connection.simulation.getTime()

            if ambulance is None and departure_time is None:
                # The ambulance has not departed yet.
                connection.simulationStep()
                continue

            if use_yielding and ambulance is not None:
                alerts = AlertEngine(
                    edge_lengths=edge_lengths,
                    ambulance_id=AMBULANCE_ID,
                ).analyse(vehicles)

                plan = yielding_service.plan(alerts)
                present_ids = set(connection.vehicle.getIDList())

                for vehicle_id, target_speed in plan[
                    "speed_overrides"
                ].items():
                    if vehicle_id in present_ids:
                        connection.vehicle.setSpeed(
                            vehicle_id, target_speed
                        )

                for vehicle_id in plan["release_vehicle_ids"]:
                    if vehicle_id in present_ids:
                        connection.vehicle.setSpeed(vehicle_id, -1)

                if plan["yielding_vehicle_ids"]:
                    result["yielding_steps"] += 1

                result["yielding_vehicle_ids"] = sorted(
                    set(result["yielding_vehicle_ids"])
                    | set(plan["yielding_vehicle_ids"])
                )

            connection.simulationStep()

            if AMBULANCE_ID in connection.simulation.getArrivedIDList():
                arrival_time = connection.simulation.getTime()

                result["arrived"] = True
                result["arrival_time_seconds"] = arrival_time

                if departure_time is not None:
                    result["travel_time_seconds"] = round(
                        arrival_time - departure_time, 2
                    )

                break

            if (
                connection.simulation.getMinExpectedNumber() == 0
                and AMBULANCE_ID
                not in connection.vehicle.getIDList()
            ):
                break

        return result

    finally:
        if connection is not None:
            connection.close()


def main() -> None:
    if not CONFIG_PATH.is_file():
        raise FileNotFoundError(
            f"SUMO configuration not found: {CONFIG_PATH}"
        )

    baseline = run_scenario(use_yielding=False)
    yielding = run_scenario(use_yielding=True)

    baseline_time = baseline["travel_time_seconds"]
    yielding_time = yielding["travel_time_seconds"]

    comparison: dict[str, Any] = {
        "baseline": baseline,
        "yielding": yielding,
        "time_saved_seconds": None,
        "improvement_percent": None,
    }

    if baseline_time is not None and yielding_time is not None:
        saved = round(baseline_time - yielding_time, 2)
        comparison["time_saved_seconds"] = saved

        if baseline_time > 0:
            comparison["improvement_percent"] = round(
                (saved / baseline_time) * 100, 2
            )

    results_dir = PROJECT_ROOT / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    report_path = results_dir / "yielding_evaluation.json"
    report_path.write_text(
        json.dumps(comparison, indent=2) + "\n",
        encoding="utf-8",
    )

    print(json.dumps(comparison, indent=2))
    print(f"\nReport saved to: {report_path}")


if __name__ == "__main__":
    main()
