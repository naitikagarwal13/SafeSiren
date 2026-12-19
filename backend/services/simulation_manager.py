
import logging
import os
import shutil
import threading
from pathlib import Path
from typing import Any

import traci


logger = logging.getLogger(__name__)


class SimulationError(Exception):
    """Base error for simulation operations."""


class SimulationAlreadyRunning(SimulationError):
    """The simulation is already running."""


class SimulationNotRunning(SimulationError):
    """The simulation is not running."""


class SimulationFinished(SimulationNotRunning):
    """The simulation has finished."""


class SimulationManager:
    def __init__(self, config_path: Path) -> None:
        self._config_path = Path(config_path).resolve()
        self._label = f"safesiren-{id(self)}"
        self._connection: Any = None
        self._completed_status: dict[str, Any] | None = None
        self._lock = threading.Lock()

    def start(self) -> dict[str, Any]:
        with self._lock:
            if self._connection is not None:
                raise SimulationAlreadyRunning(
                    "The simulation is already running"
                )

            if not self._config_path.is_file():
                raise SimulationError(
                    f"SUMO configuration not found: {self._config_path}"
                )

            sumo_binary = shutil.which("sumo") or shutil.which("sumo.exe")

            if sumo_binary is None:
                sumo_home = os.environ.get("SUMO_HOME")
                if sumo_home:
                    candidate = Path(sumo_home) / "bin" / "sumo.exe"
                    if candidate.is_file():
                        sumo_binary = str(candidate)

            if sumo_binary is None:
                raise SimulationError(
                    "Could not locate the SUMO command-line executable"
                )

            try:
                traci.start(
                    [sumo_binary, "-c", str(self._config_path)],
                    label=self._label,
                )
                self._connection = traci.getConnection(self._label)
                self._completed_status = None
                return self._status()

            except Exception as error:
                cleanup_error = None

                if self._connection is not None:
                    try:
                        self._close_connection()
                    except Exception as close_error:
                        cleanup_error = close_error
                elif traci.connection.has(self._label):
                    try:
                        traci.getConnection(self._label).close()
                    except Exception as close_error:
                        cleanup_error = close_error

                detail = f"Could not start SUMO: {error}"
                if cleanup_error is not None:
                    detail += f"; cleanup also failed: {cleanup_error}"

                raise SimulationError(detail) from error


    def restart(self) -> dict[str, Any]:
        """Restart SUMO and advance once to load departing vehicles."""
        with self._lock:
            try:
                self._close_connection()
            except Exception as error:
                raise SimulationError(
                    f"Could not close SUMO before restarting: {error}"
                ) from error

            self._completed_status = None

        # Start a fresh simulation, then advance once so vehicles
        # scheduled to depart at time zero appear in the vehicle list.
        self.start()
        return self.step()


    def step(self) -> dict[str, Any]:
        with self._lock:
            if self._completed_status is not None:
                raise SimulationFinished(
                    "The simulation has finished"
                )

            connection = self._require_connection()

            try:
                connection.simulationStep()
                return self._status()
            except Exception as error:
                try:
                    self._close_connection()
                except Exception:
                    logger.exception(
                        "Failed to close SUMO after a step error"
                    )

                raise SimulationError(
                    f"Could not advance SUMO: {error}"
                ) from error

    def apply_yielding_plan(
        self,
        plan: dict[str, Any],
    ) -> dict[str, Any]:
        """Apply yielding speed overrides through the active TraCI connection."""
        with self._lock:
            connection = self._connection

            if connection is None:
                return {
                    "applied_vehicle_ids": [],
                    "released_vehicle_ids": [],
                }

            try:
                present_ids = set(connection.vehicle.getIDList())
                applied_ids = []
                released_ids = []

                for vehicle_id, target_speed in plan.get(
                    "speed_overrides", {}
                ).items():
                    if vehicle_id not in present_ids:
                        continue

                    if not isinstance(target_speed, (int, float)):
                        continue

                    if target_speed < 0:
                        continue

                    connection.vehicle.setSpeed(
                        vehicle_id,
                        float(target_speed),
                    )
                    applied_ids.append(vehicle_id)

                for vehicle_id in plan.get(
                    "release_vehicle_ids", []
                ):
                    if vehicle_id not in present_ids:
                        continue

                    # -1 releases the explicit speed override and lets
                    # SUMO control the vehicle's speed normally again.
                    connection.vehicle.setSpeed(vehicle_id, -1)
                    released_ids.append(vehicle_id)

                return {
                    "applied_vehicle_ids": sorted(applied_ids),
                    "released_vehicle_ids": sorted(released_ids),
                }

            except Exception as error:
                raise SimulationError(
                    f"Could not apply yielding controls: {error}"
                ) from error

    def status(self) -> dict[str, Any]:
        with self._lock:
            if self._connection is None:
                if self._completed_status is not None:
                    return self._completed_status

                return {
                    "running": False,
                    "time": None,
                    "vehicles": [],
                }

            try:
                return self._status()
            except Exception as error:
                try:
                    self._close_connection()
                except Exception:
                    logger.exception(
                        "Failed to close SUMO after a status error"
                    )

                raise SimulationError(
                    f"Could not read SUMO status: {error}"
                ) from error

    def close(self) -> None:
        with self._lock:
            self._close_connection()
            self._completed_status = None

    def _require_connection(self) -> Any:
        if self._connection is None:
            raise SimulationNotRunning(
                "The simulation is not running"
            )
        return self._connection

    def _status(self) -> dict[str, Any]:
        connection = self._require_connection()
        current_time = connection.simulation.getTime()
        end_time = connection.simulation.getEndTime()

        vehicles = []

        for vehicle_id in connection.vehicle.getIDList():
            vehicles.append(
                {
                    "id": vehicle_id,
                    "position": list(
                        connection.vehicle.getPosition(vehicle_id)
                    ),
                    "speed": connection.vehicle.getSpeed(vehicle_id),
                    "road_id": connection.vehicle.getRoadID(vehicle_id),
                    "lane_id": connection.vehicle.getLaneID(vehicle_id),
                    "lane_position": connection.vehicle.getLanePosition(
                        vehicle_id
                    ),
                    "route": list(
                        connection.vehicle.getRoute(vehicle_id)
                    ),
                }
            )

        # Collect all road IDs used by the vehicles' planned routes.
        route_edges = {
            edge_id
            for vehicle in vehicles
            for edge_id in vehicle["route"]
        }

        # Use the longest lane length associated with each route edge.
        edge_lengths: dict[str, float] = {}

        for lane_id in connection.lane.getIDList():
            edge_id = connection.lane.getEdgeID(lane_id)

            if edge_id not in route_edges:
                continue

            lane_length = connection.lane.getLength(lane_id)

            edge_lengths[edge_id] = max(
                edge_lengths.get(edge_id, 0.0),
                lane_length,
            )

        status = {
            "running": current_time < end_time,
            "time": current_time,
            "vehicles": vehicles,
            "edge_lengths": edge_lengths,
        }

        if not status["running"]:
            self._completed_status = status
            try:
                self._close_connection()
            except Exception:
                logger.exception(
                    "Failed to close TraCI after simulation completion"
                )

        return status

    def _close_connection(self) -> None:
        connection = self._connection

        if connection is not None:
            try:
                connection.close()
            finally:
                self._connection = None
