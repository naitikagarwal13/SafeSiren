# SafeSiren Architecture

## 1. Overview

SafeSiren is a simulation-based emergency traffic coordination prototype.
It provides ambulance route guidance and relevant vehicle approach alerts.

## 2. System Components

### Traffic Simulation
- Eclipse SUMO models the road network and traffic.
- TraCI provides access to actual simulated vehicle states.
- The configured ambulance travels toward a hospital destination.

### Backend
- Python 3.12 and FastAPI expose the system API.
- A single simulation manager controls the running SUMO instance.
- Vehicle tracking reads positions, speeds, roads, lanes, and routes.
- The alert engine identifies relevant vehicles and manages alert states.
- The route planner evaluates road connectivity and simulated traffic conditions.
- Evaluation services record measurable simulation outcomes.

### Frontend
- React, TypeScript, Vite, and Tailwind CSS.
- Ambulance dashboard: route guidance, congestion, obstructions, and status.
- Vehicle dashboard: relevant ambulance warnings, distance, and urgency.
- Both dashboards consume the same backend and simulation state.

## 3. Data Flow

1. SUMO simulates traffic.
2. TraCI exposes vehicle and road state to the backend.
3. Backend services analyse vehicles, alerts, and route conditions.
4. FastAPI exposes the resulting state through documented endpoints.
5. Both dashboards display data from the same simulation.

## 4. Safety and Scope

- This is a software simulation, not a real-world vehicle warning system.
- The prototype does not control real vehicles or traffic lights.
- Route recommendations assist the driver; they do not control the ambulance.
- Alerts must be based on simulation state, not hardcoded demonstrations.
- Performance improvements must be measured through comparable experiments.

## 5. Implementation Order

1. Verify workspace and environment.
2. Establish a reliable SUMO and TraCI connection.
3. Track ambulance and ordinary vehicles.
4. Implement route-aware alerts.
5. Implement route recommendations.
6. Simulate and measure yielding behaviour.
7. Build both dashboards.
8. Evaluate results and document limitations.
