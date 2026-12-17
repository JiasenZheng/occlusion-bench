"""Compare frozen Phase B controllers across rectangular occluder layouts."""
import argparse
import json
import platform
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from itertools import product
from pathlib import Path
from statistics import mean

from ablation import BRAKE_ONLY, compare
from phase_b import SHIFTS, SPEEDS, WALKS
from pilot import CONFIG, Geometry, PREDICTION, ROOT, sha, trial, write_csv

DISTANCES = (0.5, 1, 1.25, 1.5, 2, 3, 5, 8)
LATERAL = (1.25, 1.5, 1.75, 2, 2.25, 2.75)


def check_prefix(control, log):
    """The curb or pedestrian can be visible at t=0 in expanded layouts."""
    keys = ("t_s", "front_m", "speed_mps", "requested_mps", "applied_mps", "curb_blocked")
    for i, row in enumerate(log):
        if row["visible"]:
            return
        if i >= len(control) or any(row[k] != control[i][k] for k in keys):
            raise ValueError(f"Unobserved scene changed decisions at sample {i}")


def layout(args):
    distance, lateral, step = args
    common = dict(distance_m=distance, lateral_m=lateral)
    pairs = []
    for speed in SPEEDS:
        controls = {}
        for walk, shift in [(None, None), *product(WALKS, SHIFTS)]:
            c = dict(CONFIG, bus_front_m=-distance, bus_near_m=lateral, step_s=step,
                     speed_mps=speed, walk_mps=walk or CONFIG["walk_mps"])
            sensor = Geometry(c)
            logs, results = [], []
            for name, settings in (("full", PREDICTION), ("brake", BRAKE_ONLY)):
                result, log = trial("predictive", shift, sensor, c, prediction=settings)
                if shift is None:
                    controls[name] = log
                else:
                    check_prefix(controls[name], log)
                logs.append(log)
                results.append(result)
            a, b = logs
            full, brake = results
            run = f"d{distance}_y{lateral}_v{speed}_w{walk}_s{shift}"
            diff = compare(run, a, b)
            same_motion = len(a) == len(b) and all(
                (r["front_m"], r["speed_mps"]) == (s["front_m"], s["speed_mps"])
                for r, s in zip(a, b))
            saved = None
            if full["status"] == brake["status"] == "complete":
                saved = round(brake["end_s"] - full["end_s"], 6)
            pairs.append(dict(**common, speed_mps=speed, walk_mps=walk, shift_s=shift,
                              initial_visible=a[0]["visible"], curb_blocked=a[0]["curb_blocked"],
                              **diff, same_motion=same_motion, saved_s=saved,
                              full_status=full["status"], brake_status=brake["status"],
                              full_end_s=full["end_s"], brake_end_s=brake["end_s"],
                              full_gap_m=full["min_gap_m"], brake_gap_m=brake["min_gap_m"]))
    summary = dict(**common, pairs=len(pairs), initial_visible=sum(p["initial_visible"] for p in pairs),
                   curb_blocked=pairs[0]["curb_blocked"], samples=sum(p["samples"] for p in pairs),
                   changed_commands=sum(not p["same_commands"] for p in pairs),
                   changed_motion=sum(not p["same_motion"] for p in pairs),
                   changed_logs=sum(not p["same_log"] for p in pairs),
                   faster=sum((p["saved_s"] or 0) > 0 for p in pairs),
                   slower=sum((p["saved_s"] or 0) < 0 for p in pairs))
    for name in ("full", "brake"):
        for scene, empty in (("empty", True), ("crossing", False)):
            group = [p for p in pairs if (p["shift_s"] is None) == empty]
            counts = Counter(p[name + "_status"] for p in group)
            prefix = name + "_" + scene + "_"
            for status in ("complete", "contact", "timeout"):
                summary[prefix + status] = counts[status]
            summary[prefix + "mean_s"] = (round(mean(p[name + "_end_s"] for p in group), 6)
                                          if counts["complete"] == len(group) else None)
    return summary, pairs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--step", type=float, choices=(.05, .025, .01), default=.05)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    with ProcessPoolExecutor(args.workers) as pool:
        results = list(pool.map(layout, product(DISTANCES, LATERAL, [args.step])))
    write_csv(out / "layouts.csv", [s for s, _ in results])
    write_csv(out / "pairs.csv", [p for _, pairs in results for p in pairs])
    manifest = dict(backend="geometry", generated_utc=datetime.now(timezone.utc).isoformat(),
                    python=platform.python_version(), base_config=CONFIG, step_s=args.step,
                    speeds_mps=SPEEDS, walks_mps=WALKS, shifts_s=SHIFTS,
                    distances_m=DISTANCES, lateral_m=LATERAL,
                    prediction=PREDICTION, brake_only=BRAKE_ONLY,
                    source_sha256={name: sha(ROOT / name) for name in
                                   ("geometry_scan.py", "ablation.py", "phase_b.py", "pilot.py", "scenario.json")},
                    output_sha256={p.name: sha(p) for p in sorted(out.glob("*.csv"))})
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(out, len(results), "layouts")


if __name__ == "__main__":
    main()
