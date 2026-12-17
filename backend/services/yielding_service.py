
from typing import Any


class YieldingService:
    """Decide which vehicles should yield based on live alerts."""

    SUPPORTED_ALERT_TYPES = {
        "potential_obstruction",
        "potential_junction_conflict",
    }

    def __init__(
        self,
        ambulance_id: str = "ambulance",
        target_speed: float = 2.0,
    ) -> None:
        if target_speed < 0:
            raise ValueError("Target speed cannot be negative")

        self.ambulance_id = ambulance_id
        self.target_speed = target_speed
        self.enabled = False
        self._active_vehicle_ids: set[str] = set()

    def enable(self) -> dict[str, Any]:
        self.enabled = True
        return self.status()

    def disable(self) -> dict[str, Any]:
        self.enabled = False
        return self.status()

    def vehicles_to_yield(
        self,
        alerts: list[dict[str, Any]],
    ) -> set[str]:
        """Return vehicle IDs that should yield for current alerts."""
        if not self.enabled:
            return set()

        vehicle_ids = set()

        for alert in alerts:
            if alert.get("type") not in self.SUPPORTED_ALERT_TYPES:
                continue

            vehicle_id = alert.get("vehicle_id")

            if (
                isinstance(vehicle_id, str)
                and vehicle_id
                and vehicle_id != self.ambulance_id
            ):
                vehicle_ids.add(vehicle_id)

        return vehicle_ids

    def plan(
        self,
        alerts: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Calculate speed overrides and vehicles to release."""
        desired_ids = self.vehicles_to_yield(alerts)

        speed_overrides = {
            vehicle_id: self.target_speed
            for vehicle_id in sorted(desired_ids)
        }

        release_ids = sorted(
            self._active_vehicle_ids - desired_ids
        )

        self._active_vehicle_ids = desired_ids

        return {
            "enabled": self.enabled,
            "target_speed": self.target_speed,
            "speed_overrides": speed_overrides,
            "release_vehicle_ids": release_ids,
            "yielding_vehicle_ids": sorted(desired_ids),
        }

    def status(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "target_speed": self.target_speed,
            "yielding_vehicle_ids": sorted(
                self._active_vehicle_ids
            ),
        }
