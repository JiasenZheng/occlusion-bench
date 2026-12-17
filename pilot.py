"""Paired virtual crossing trials. Python 3.9+, standard library for geometry."""
import argparse
import csv
import hashlib
import json
import math
import platform
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
POLICIES = ("react", "creep", "stop")
CONFIG = json.loads((ROOT / "scenario.json").read_text())


class Geometry:
    """Horizontal sight line from (front, 0) to (0, target_y)."""
    def __init__(self, c):
        self.c = c
        self.info = {"backend": "geometry", "occluder": "rectangular bus proxy"}

    def blocked(self, x, y):
        edge = self.c["bus_front_m"]
        return x < edge and y * (1 - edge / x) >= self.c["bus_near_m"]


def decide(policy, blocked, observed_y, c):
    """Only two observations. No hidden position or arrival time."""
    if observed_y is not None and observed_y >= -(c["half_width_m"] + c["person_half_size_m"]):
        return 0.0
    if blocked and policy != "react":
        return c["creep_mps"] if policy == "creep" else 0.0
    return c["speed_mps"]


def clearance(x, y, c):
    if y is None:
        return None
    pad = c["person_half_size_m"]
    dx = max(-pad - x, x - c["length_m"] - pad, 0)
    dy = max(abs(y) - c["half_width_m"] - pad, 0)
    return math.hypot(dx, dy)


def rounded(row):
    return {k: round(v, 6) if isinstance(v, float) else v for k, v in row.items()}


def trial(policy, shift, sensor, c):
    dt, v, x = c["step_s"], c["speed_mps"], c["start_m"]
    lag = round(c["reaction_s"] / dt)
    if not math.isclose(lag * dt, c["reaction_s"]):
        raise ValueError("reaction_s must be a multiple of step_s")
    pending = deque([v] * lag)
    limit = round(c["timeout_s"] / dt)
    rows = []
    first = clear = brake = closest = None
    size = c["person_half_size_m"]
    for i in range(limit + 1):
        t = i * dt
        y = None if shift is None else c["pedestrian_start_m"] - c["walk_mps"] * (t - shift)
        blocked = sensor.blocked(x, c["curb_m"])
        seen = y is not None and not sensor.blocked(x, y)
        obs = y if seen else None
        gap = clearance(x, y, c)
        if gap is not None:
            closest = gap if closest is None else min(closest, gap)
        if seen and first is None:
            first = (t, v, -x - size, v * c["reaction_s"] + v * v / (2 * c["brake_mps2"]))
        if not blocked and clear is None:
            clear = t
        target = decide(policy, blocked, obs, c)
        pending.append(target)
        applied = pending.popleft()
        if applied < v and brake is None:
            brake = t
        rows.append(rounded(dict(t_s=t, front_m=x, speed_mps=v, person_y_m=y, curb_blocked=int(blocked),
                                 visible=int(seen), requested_mps=target, applied_mps=applied, gap_m=gap)))
        if gap == 0 or x >= c["finish_m"] or i == limit:
            status = "contact" if gap == 0 else "complete" if x >= c["finish_m"] else "timeout"
            break
        new_v = max(v - c["brake_mps2"] * dt, min(applied, v + c["accelerate_mps2"] * dt))
        x += 0.5 * (v + new_v) * dt
        v = new_v
    sight, speed, available, stopping = first or (None,) * 4
    free_time = (c["finish_m"] - c["start_m"]) / c["speed_mps"]
    delay = t - free_time if shift is None and status == "complete" else None
    return rounded(dict(policy=policy, scene="empty" if shift is None else "crossing",
                        shift_s=shift, status=status, end_s=t, first_visible_s=sight,
                        sight_speed_mps=speed, available_m=available, stopping_m=stopping,
                        first_brake_s=brake, curb_visible_s=clear, min_gap_m=closest,
                        empty_delay_s=delay)), rows


def check_pair(empty, crossing):
    if crossing[0]["visible"] or not empty[0]["curb_blocked"]:
        raise ValueError("Invalid initial occlusion")
    for i, b in enumerate(crossing):
        if i >= len(empty):
            raise ValueError("Empty trial ended before pair diverged")
        a = empty[i]
        keys = ["t_s", "front_m", "speed_mps", "curb_blocked"]
        if not b["visible"]:
            keys += ["requested_mps", "applied_mps"]
        if any(a[k] != b[k] for k in keys):
            raise ValueError(f"Pair diverged prematurely at sample {i}")
        if b["visible"]:
            return


def experiment(sensor, c):
    summary, logs = [], {}
    for policy in POLICIES:
        for shift in [None] + c["arrival_shifts_s"]:
            result, log = trial(policy, shift, sensor, c)
            if shift is None:
                empty = log
            else:
                check_pair(empty, log)
            key = policy + ("_empty" if shift is None else f"_{shift:+.2f}")
            summary.append(dict(run=key, **result))
            logs[key] = log
    return summary, logs


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("geometry", "carla"), default="geometry")
    parser.add_argument("--out", type=Path, required=True, help="New directory, never overwritten")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=2000)
    parser.add_argument("--dedicated-server", action="store_true", help="Confirm disposable CARLA session")
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Choose a new output directory")
    if args.backend == "carla":
        if not args.dedicated_server:
            parser.error("CARLA mode requires an isolated server and --dedicated-server")
        from carla_sensor import CarlaSensor
        with CarlaSensor(CONFIG, args.host, args.port) as sensor:
            summary, logs = experiment(sensor, CONFIG)
    else:
        sensor = Geometry(CONFIG)
        summary, logs = experiment(sensor, CONFIG)
    out = args.out
    (out / "logs").mkdir(parents=True)
    write_csv(out / "summary.csv", summary)
    for key, rows in logs.items():
        write_csv(out / "logs" / (key + ".csv"), rows)
    if args.backend == "carla":
        write_csv(out / "rays.csv", sensor.rays)
    from report import render
    render(out, sensor.info, CONFIG, summary, logs)
    files = sorted(p for p in out.rglob("*") if p.is_file())
    manifest = dict(sensor.info, generated_utc=datetime.now(timezone.utc).isoformat(),
                    python=platform.python_version(), scenario=CONFIG,
                    source_sha256={p.name: sha(p) for p in sorted(ROOT.glob("*.py")) +
                                   [ROOT / "scenario.json", ROOT / "template.html"]},
                    output_sha256={p.relative_to(out).as_posix(): sha(p) for p in files})
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(out / "report.html")
    for r in summary:
        print(r["run"], r["status"], r["end_s"])


if __name__ == "__main__":
    main()
