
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
    """Identify route obstructions and potential junction conflicts."""

    def __init__(
        self,
        edge_lengths: dict[str, float],
        ambulance_id: str = "ambulance",
        junction_alert_distance: float = 100.0,
    ) -> None:
        self.ambulance_id = ambulance_id
        self.edge_lengths = edge_lengths
        self.junction_alert_distance = junction_alert_distance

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
        alerts: list[dict[str, Any]] = []
        alerted_vehicle_ids: set[str] = set()

        # 1. Identify vehicles ahead on the ambulance's remaining route.
        for vehicle in vehicles:
            if vehicle.vehicle_id == self.ambulance_id:
                continue

            if vehicle.road_id not in remaining_route:
                continue

            vehicle_index = remaining_route.index(vehicle.road_id)

            if vehicle_index == 0:
                distance = (
                    vehicle.lane_position - ambulance.lane_position
                )
                if distance <= 0:
                    continue
            else:
                current_length = self.edge_lengths.get(ambulance.road_id)
                if current_length is None:
                    continue

                distance = current_length - ambulance.lane_position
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
            alerted_vehicle_ids.add(vehicle.vehicle_id)

        # 2. Identify vehicles approaching the same next road
        # from different incoming roads.
        ambulance_next_index = ambulance_index + 1

        if ambulance_next_index < len(route):
            ambulance_next_road = route[ambulance_next_index]
            ambulance_road_length = self.edge_lengths.get(
                ambulance.road_id
            )

            if ambulance_road_length is not None:
                ambulance_distance_to_junction = (
                    ambulance_road_length - ambulance.lane_position
                )

                ambulance_is_approaching = (
                    0 <= ambulance_distance_to_junction
                    <= self.junction_alert_distance
                )

                if ambulance_is_approaching:
                    for vehicle in vehicles:
                        if vehicle.vehicle_id == self.ambulance_id:
                            continue

                        if vehicle.vehicle_id in alerted_vehicle_ids:
                            continue

                        # The vehicles must approach from different roads.
                        if vehicle.road_id == ambulance.road_id:
                            continue

                        if vehicle.road_id not in vehicle.route:
                            continue

                        vehicle_index = vehicle.route.index(
                            vehicle.road_id
                        )
                        vehicle_next_index = vehicle_index + 1

                        if vehicle_next_index >= len(vehicle.route):
                            continue

                        # Both planned routes must enter the same next road.
                        if (
                            vehicle.route[vehicle_next_index]
                            != ambulance_next_road
                        ):
                            continue

                        vehicle_road_length = self.edge_lengths.get(
                            vehicle.road_id
                        )

                        if vehicle_road_length is None:
                            continue

                        vehicle_distance_to_junction = (
                            vehicle_road_length - vehicle.lane_position
                        )

                        if not (
                            0 <= vehicle_distance_to_junction
                            <= self.junction_alert_distance
                        ):
                            continue

                        alerts.append(
                            {
                                "type": "potential_junction_conflict",
                                "ambulance_id": self.ambulance_id,
                                "vehicle_id": vehicle.vehicle_id,
                                "road_id": vehicle.road_id,
                                "lane_id": vehicle.lane_id,
                                "next_road_id": ambulance_next_road,
                                "distance": round(
                                    ambulance_distance_to_junction, 2
                                ),
                                "vehicle_distance_to_junction": round(
                                    vehicle_distance_to_junction, 2
                                ),
                                "message": (
                                    f"Vehicle {vehicle.vehicle_id} and "
                                    f"the ambulance are approaching "
                                    f"{ambulance_next_road} from "
                                    "different roads."
                                ),
                            }
                        )

        return sorted(alerts, key=lambda alert: alert["distance"])
