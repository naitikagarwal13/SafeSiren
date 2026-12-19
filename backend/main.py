from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException

from backend.services.alert_engine import AlertEngine, VehicleSnapshot
from backend.services.simulation_manager import (
    SimulationAlreadyRunning,
    SimulationError,
    SimulationFinished,
    SimulationManager,
    SimulationNotRunning,
)
from backend.services.yielding_service import YieldingService


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def create_app(
    simulation_manager: SimulationManager | None = None,
) -> FastAPI:
    manager = simulation_manager or SimulationManager(
        PROJECT_ROOT / "simulation" / "safesiren.sumocfg"
    )
    yielding_service = YieldingService()
    latest_alerts: list[dict[str, Any]] = []
    alerts_time: float | None = None

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        yield
        manager.close()

    app = FastAPI(title="SafeSiren API", lifespan=lifespan)

    def alerts_from_status(
        status: dict[str, Any],
    ) -> list[dict[str, Any]]:
        vehicles = [
            VehicleSnapshot(
                vehicle_id=vehicle["id"],
                position=(
                    float(vehicle["position"][0]),
                    float(vehicle["position"][1]),
                ),
                speed=float(vehicle["speed"]),
                road_id=vehicle["road_id"],
                lane_id=vehicle["lane_id"],
                lane_position=float(vehicle["lane_position"]),
                route=vehicle["route"],
            )
            for vehicle in status.get("vehicles", [])
        ]

        engine = AlertEngine(
            edge_lengths=status.get("edge_lengths", {})
        )
        return engine.analyse(vehicles)

    def refresh_alerts(
        status: dict[str, Any],
    ) -> list[dict[str, Any]]:
        nonlocal latest_alerts, alerts_time

        latest_alerts = alerts_from_status(status)
        alerts_time = status.get("time")
        return latest_alerts

    @app.get("/")
    def root() -> dict[str, str]:
        return {"message": "SafeSiren API"}

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/simulation/start")
    def start_simulation() -> dict[str, Any]:
        try:
            result = manager.start()
            refresh_alerts(result)
            return result
        except SimulationAlreadyRunning as error:
            raise HTTPException(
                status_code=409,
                detail=str(error),
            ) from error
        except SimulationError as error:
            raise HTTPException(
                status_code=503,
                detail=str(error),
            ) from error

    @app.post("/simulation/restart")
    def restart_simulation() -> dict[str, Any]:
        try:
            result = manager.restart()
            refresh_alerts(result)

            plan = yielding_service.plan(latest_alerts)
            manager.apply_yielding_plan(plan)

            return result
        except SimulationError as error:
            raise HTTPException(
                status_code=503,
                detail=str(error),
            ) from error

    @app.post("/simulation/step")
    def step_simulation() -> dict[str, Any]:
        try:
            # Advance first, then calculate alerts from the latest state.
            result = manager.step()
            refresh_alerts(result)

            alerts_to_use = (
                latest_alerts if yielding_service.enabled else []
            )
            plan = yielding_service.plan(alerts_to_use)

            if (
                plan.get("speed_overrides")
                or plan.get("release_vehicle_ids")
            ):
                manager.apply_yielding_plan(plan)

            return result

        except SimulationFinished as error:
            raise HTTPException(
                status_code=409,
                detail=str(error),
            ) from error
        except SimulationNotRunning as error:
            raise HTTPException(
                status_code=409,
                detail=str(error),
            ) from error
        except SimulationError as error:
            raise HTTPException(
                status_code=503,
                detail=str(error),
            ) from error

    @app.get("/simulation/status")
    def simulation_status() -> dict[str, Any]:
        try:
            return manager.status()
        except SimulationError as error:
            raise HTTPException(
                status_code=503,
                detail=str(error),
            ) from error

    @app.get("/alerts")
    def get_alerts() -> dict[str, Any]:
        try:
            status = manager.status()
        except SimulationError as error:
            raise HTTPException(
                status_code=503,
                detail=str(error),
            ) from error

        if alerts_time != status.get("time"):
            refresh_alerts(status)

        return {
            "running": status["running"],
            "time": status["time"],
            "alerts": latest_alerts,
        }

    @app.post("/yielding/enable")
    def enable_yielding() -> dict[str, Any]:
        yielding_service.enable()

        try:
            status = manager.status()
            refresh_alerts(status)

            plan = yielding_service.plan(latest_alerts)
            controls = manager.apply_yielding_plan(plan)

        except SimulationNotRunning:
            controls = {
                "applied_vehicle_ids": [],
                "released_vehicle_ids": [],
            }
        except SimulationError as error:
            raise HTTPException(
                status_code=503,
                detail=str(error),
            ) from error

        return {
            **yielding_service.status(),
            **controls,
        }

    @app.post("/yielding/disable")
    def disable_yielding() -> dict[str, Any]:
        yielding_service.disable()
        plan = yielding_service.plan([])

        try:
            controls = manager.apply_yielding_plan(plan)
        except SimulationError as error:
            raise HTTPException(
                status_code=503,
                detail=str(error),
            ) from error

        return {
            **yielding_service.status(),
            **controls,
        }

    @app.get("/yielding/status")
    def yielding_status() -> dict[str, Any]:
        return yielding_service.status()

    return app


app = create_app()