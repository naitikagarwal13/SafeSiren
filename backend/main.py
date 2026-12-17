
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

    @app.get("/")
    def root() -> dict[str, str]:
        return {"message": "SafeSiren API"}

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/simulation/start")
    def start_simulation() -> dict[str, Any]:
        try:
            return manager.start()
        except SimulationAlreadyRunning as error:
            raise HTTPException(
                status_code=409, detail=str(error)
            ) from error
        except SimulationError as error:
            raise HTTPException(
                status_code=503, detail=str(error)
            ) from error

    @app.post("/simulation/step")
    def step_simulation() -> dict[str, Any]:
        try:
            # Apply controls based on the latest state before advancing.
            if yielding_service.enabled:
                current_status = manager.status()
                alerts = alerts_from_status(current_status)
                plan = yielding_service.plan(alerts)
                manager.apply_yielding_plan(plan)

            return manager.step()

        except SimulationFinished as error:
            raise HTTPException(
                status_code=409, detail=str(error)
            ) from error
        except SimulationNotRunning as error:
            raise HTTPException(
                status_code=409, detail=str(error)
            ) from error
        except SimulationError as error:
            raise HTTPException(
                status_code=503, detail=str(error)
            ) from error

    @app.get("/simulation/status")
    def simulation_status() -> dict[str, Any]:
        try:
            return manager.status()
        except SimulationError as error:
            raise HTTPException(
                status_code=503, detail=str(error)
            ) from error

    @app.get("/alerts")
    def get_alerts() -> dict[str, Any]:
        try:
            status = manager.status()
        except SimulationError as error:
            raise HTTPException(
                status_code=503, detail=str(error)
            ) from error

        return {
            "running": status["running"],
            "time": status["time"],
            "alerts": alerts_from_status(status),
        }

    @app.post("/yielding/enable")
    def enable_yielding() -> dict[str, Any]:
        return yielding_service.enable()

    @app.post("/yielding/disable")
    def disable_yielding() -> dict[str, Any]:
        yielding_service.disable()
        plan = yielding_service.plan([])

        try:
            controls = manager.apply_yielding_plan(plan)
        except SimulationError as error:
            raise HTTPException(
                status_code=503, detail=str(error)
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
