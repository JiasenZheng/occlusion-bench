"""Check empty controls and the spatial prerequisite for early passage."""
import argparse
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

from geometry_scan import BRAKE_ONLY, DISTANCES, LATERAL, SPEEDS
from pilot import CONFIG, Geometry, advance, trial, write_csv


def audit(args):
    distance, lateral, speed, dt = args
    c = dict(CONFIG, bus_front_m=-distance, bus_near_m=lateral, speed_mps=speed, step_s=dt)
    sensor = Geometry(c)
    result, log = trial("predictive", None, sensor, c)
    _, baseline = trial("predictive", None, sensor, c, prediction=BRAKE_ONLY)
    # Replay the logged grid commands from the exact initial state. The largest
    # candidate maximizes forward travel under the monotone speed update.
    pending = deque([speed] * round(c["reaction_s"] / dt))
    x, v = c["start_m"], speed
    farthest = x
    for row in log:
        if x >= -distance:
            break
        front, velocity = x, v
        for target in (*pending, speed):
            front, velocity = advance(front, velocity, target, c)
        while velocity > 0:
            front, velocity = advance(front, velocity, 0, c)
        farthest = max(farthest, front)
        pending.append(row["requested_mps"])
        x, v = advance(x, v, pending.popleft(), c)
    required = c["length_m"] + c["person_half_size_m"] + BRAKE_ONLY["margin_m"]
    return dict(step_s=dt, distance_m=distance, lateral_m=lateral, speed_mps=speed,
                identical=log == baseline, status=result["status"], end_s=result["end_s"],
                final_front_m=log[-1]["front_m"], farthest_stop_m=round(farthest, 6),
                required_front_m=required, spatially_possible=farthest >= required)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    grid = product(DISTANCES, LATERAL, SPEEDS, (.05, .025, .01))
    with ProcessPoolExecutor(4) as pool:
        write_csv(args.out / "audit.csv", list(pool.map(audit, grid)))
