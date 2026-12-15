
from dataclasses import dataclass
from typing import Any


@dataclass
class VehicleSnapshot:
    vehicle_id: str
    position: tuple[float, float]
    speed: float
    road_id: str
    lane_id: str
    lane_position: float
    route: list[str]


class AlertEngine:
    """Identify vehicles ahead on the ambulance's planned route."""

    def __init__(
        self,
        edge_lengths: dict[str, float],
        ambulance_id: str = "ambulance",
    ) -> None:
        self.ambulance_id = ambulance_id
        self.edge_lengths = edge_lengths

    def analyse(
        self, vehicles: list[VehicleSnapshot]
    ) -> list[dict[str, Any]]:
        vehicles_by_id = {
            vehicle.vehicle_id: vehicle for vehicle in vehicles
        }
        ambulance = vehicles_by_id.get(self.ambulance_id)

        if ambulance is None or ambulance.road_id not in ambulance.route:
            return []

        route = ambulance.route
        ambulance_index = route.index(ambulance.road_id)
        remaining_route = route[ambulance_index:]
        alerts = []

        for vehicle in vehicles:
            if vehicle.vehicle_id == self.ambulance_id:
                continue

            if vehicle.road_id not in remaining_route:
                continue

            vehicle_index = remaining_route.index(vehicle.road_id)

            if vehicle_index == 0:
                # Same road: only vehicles farther along the road count.
                distance = (
                    vehicle.lane_position - ambulance.lane_position
                )
                if distance <= 0:
                    continue
            else:
                # Distance to the end of the ambulance's current road.
                current_length = self.edge_lengths.get(ambulance.road_id)
                if current_length is None:
                    continue

                distance = current_length - ambulance.lane_position

                # Add the intervening road lengths.
                valid_distance = True
                for road_id in remaining_route[1:vehicle_index]:
                    length = self.edge_lengths.get(road_id)
                    if length is None:
                        valid_distance = False
                        break
                    distance += length

                if not valid_distance:
                    continue

                distance += vehicle.lane_position

            alerts.append(
                {
                    "type": "potential_obstruction",
                    "ambulance_id": self.ambulance_id,
                    "vehicle_id": vehicle.vehicle_id,
                    "road_id": vehicle.road_id,
                    "lane_id": vehicle.lane_id,
                    "distance": round(distance, 2),
                    "message": (
                        f"Vehicle {vehicle.vehicle_id} is "
                        f"{distance:.1f} metres ahead on the "
                        "ambulance's planned route."
                    ),
                }
            )

        return sorted(alerts, key=lambda alert: alert["distance"])
