from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException

from backend.services.simulation_manager import (
    SimulationAlreadyRunning,
    SimulationError,
    SimulationManager,
    SimulationNotRunning,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def create_app(simulation_manager: SimulationManager | None = None) -> FastAPI:
    manager = simulation_manager or SimulationManager(
        PROJECT_ROOT / "simulation" / "safesiren.sumocfg"
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        yield
        manager.close()

    app = FastAPI(title="SafeSiren API", lifespan=lifespan)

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
            raise HTTPException(status_code=409, detail=str(error)) from error
        except SimulationError as error:
            raise HTTPException(status_code=503, detail=str(error)) from error

    @app.post("/simulation/step")
    def step_simulation() -> dict[str, Any]:
        try:
            return manager.step()
        except SimulationNotRunning as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        except SimulationError as error:
            raise HTTPException(status_code=503, detail=str(error)) from error

    @app.get("/simulation/status")
    def simulation_status() -> dict[str, Any]:
        try:
            return manager.status()
        except SimulationError as error:
            raise HTTPException(status_code=503, detail=str(error)) from error

    return app


app = create_app()
