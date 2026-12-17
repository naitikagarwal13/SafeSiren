# SafeSiren — Evaluation Methodology

## 1. Objective

Evaluate whether simulated vehicle yielding can reduce ambulance travel time compared with a baseline traffic scenario in SUMO.

## 2. Simulation Environment

- **Traffic simulator:** Eclipse SUMO 1.29.0
- **Simulation interface:** TraCI
- **Backend:** Python and FastAPI
- **Alert engine:** SafeSiren alert detection service
- **Yielding service:** SafeSiren vehicle yielding service
- **Evaluation script:** `scripts/evaluate_yielding.py`
- **Simulation configuration:** `simulation/safesiren.sumocfg`

## 3. Experimental Scenarios

### Baseline scenario

The simulation runs without SafeSiren's yielding intervention. Vehicles follow their configured routes and normal SUMO driving behaviour.

### Yielding-enabled scenario

The simulation uses the SafeSiren alert engine to identify potential obstructions and junction conflicts. When a supported alert triggers a yielding plan, selected vehicles are assigned a target speed of 2.0 m/s. Vehicles are released from the imposed speed when they are no longer required to yield.

Both scenarios use the same SUMO configuration to support a fair comparison.

## 4. Measurements

- **Arrival status:** Whether the ambulance reaches its destination.
- **Travel time:** Simulation arrival time minus the recorded departure time.
- **Yielding steps:** Number of simulation steps in which the yielding plan identifies vehicles to yield.
- **Yielding vehicle IDs:** Unique vehicles identified for yielding during the run.
- **Time saved:** Baseline travel time minus yielding-enabled travel time.
- **Improvement percentage:** Time saved divided by baseline travel time, multiplied by 100.

## 5. Preliminary Results

| Metric | Baseline | Yielding enabled |
|---|---:|---:|
| Ambulance arrived | Yes | Yes |
| Travel time | 34 seconds | 30 seconds |
| Arrival time | 35 seconds | 31 seconds |
| Yielding steps | 0 | 8 |
| Vehicles identified for yielding | None | car_north_1 |

**Time saved:** 4 seconds

**Relative travel-time improvement:** 11.76%

These results describe the current simulation configuration and should be treated as preliminary.

## 6. Limitations

- The results represent one configured traffic scenario, not a statistically validated general improvement.
- Only a limited set of vehicles and routes is simulated.
- A vehicle identified for yielding is not necessarily guaranteed to clear every obstruction.
- Simulation results do not establish real-world emergency response improvements.
- Additional traffic densities, route configurations, random seeds, and repeated trials are required for broader conclusions.

## 7. Future Evaluation

Future testing should compare baseline and yielding-enabled scenarios across multiple traffic conditions. The evaluation should record successful arrivals, travel times, alert counts, yielding behaviour, and the consistency of measured improvements.

## 8. Reproduction

From the project root, with the Python virtual environment activated, run:

```powershell
python scripts\evaluate_yielding.py
```

The script prints the comparison and saves the generated JSON report to `results/yielding_evaluation.json`.
