"""Reproducible factorial comparison of stopping reserve and committed passage."""
import argparse
import csv
import gzip
import json
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
from statistics import mean

from crossing_control import POLICIES, controller, reserve, simulate
from geometry_scan import DISTANCES, LATERAL, SHIFTS, SPEEDS, WALKS
from pilot import CONFIG, ROOT, sha, write_csv

GRIDS = {
    "main": (DISTANCES, LATERAL, SPEEDS, WALKS, SHIFTS),
    "offset": ((.4, .75, 1.1, 1.3, 1.75, 3.75, 6.5), (1.4, 1.85, 2.4, 2.65),
               (9, 11), (1.25, 1.85), tuple(i/10 for i in range(-13, 31, 2))),
    "stress": ((.5, 1, 1.5, 2, 3, 5, 8), (1.25, 2, 2.75), SPEEDS,
               (2.5, 3.5, 5.), tuple(i/10 for i in range(0, 61, 2))),
}


def block(args):
    grid, step, d, y, speed = args
    c = dict(CONFIG, bus_front_m=-d, bus_near_m=y, speed_mps=speed, step_s=step)
    walks, shifts = GRIDS[grid][-2:]
    rows = []
    for policy in POLICIES:
        action = controller(policy, c)
        control = None
        for walk, shift in [(None, None), *product(walks, shifts)]:
            result, history, _ = simulate(c, action, walk, shift, control)
            if shift is None:
                control = history
            rows.append(dict(distance_m=d, lateral_m=y, speed_mps=speed,
                             walk_mps=walk, shift_s=shift, policy=policy,
                             reserve_m=round(reserve(policy, c), 6), **result))
    return rows


def metrics(rows):
    for policy, empty in product(POLICIES, (True, False)):
        group = [r for r in rows if r["policy"] == policy and (r["shift_s"] is None) == empty]
        complete = [r for r in group if r["status"] == "complete"]
        yield dict(policy=policy, scene="empty" if empty else "pedestrian", trials=len(group),
                   completed=len(complete), timeouts=sum(r["status"] == "timeout" for r in group),
                   contacts=sum(r["status"] == "contact" for r in group),
                   swept_contacts=sum(r["swept_contact"] for r in group),
                   committed=sum(r["commit_s"] is not None for r in group),
                   mean_s=round(mean(r["end_s"] for r in group), 6) if len(group)==len(complete) else None,
                   min_gap_m=None if empty else min(r["min_gap_m"] for r in group))


def effects(rows):
    for base, variant in (("brake","go"), ("brake","peek"), ("peek","dual"), ("brake","dual"), ("peek","guarded"), ("brake","guarded")):
        for empty in (True, False):
            def matched(policy):
                return {tuple(r[k] for k in ("distance_m","lateral_m","speed_mps","walk_mps","shift_s")): r
                        for r in rows if r["policy"] == policy and (r["shift_s"] is None) == empty}
            a, b = matched(base), matched(variant)
            if a.keys() != b.keys():
                raise ValueError("Unpaired results")
            def ok(r):
                return r["status"] == "complete" and not r["swept_contact"]
            delta = [round(a[k]["end_s"] - b[k]["end_s"], 6) for k in a if ok(a[k]) and ok(b[k])]
            yield dict(base=base, variant=variant, scene="empty" if empty else "pedestrian",
                       recovered=sum(not ok(a[k]) and ok(b[k]) for k in a),
                       lost=sum(ok(a[k]) and not ok(b[k]) for k in a),
                       both_completed=len(delta), faster=sum(t>0 for t in delta),
                       tied=delta.count(0), slower=sum(t<0 for t in delta),
                       mean_saved_s=round(mean(delta),6) if delta else None)


def run(grid, step, out, workers):
    out.mkdir(parents=True, exist_ok=False)
    tasks = product([grid], [step], *GRIDS[grid][:3])
    with ProcessPoolExecutor(workers) as pool:
        rows = [r for group in pool.map(block, tasks) for r in group]
    import io
    with gzip.GzipFile(str(out/"trials.csv.gz"), "wb", mtime=0) as gz, io.TextIOWrapper(gz, encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    for name, compute in (("metrics", metrics), ("effects", effects)):
        write_csv(out/(name+".csv"), list(compute(rows)))
    sources = ["study.py","crossing_control.py","geometry_scan.py","ablation.py","phase_b.py","pilot.py","scenario.json"]
    manifest = dict(grid=grid, step_s=step, axes=GRIDS[grid], policies=POLICIES,
                    source_sha256={p:sha(ROOT/p) for p in sources},
                    output_sha256={p.name:sha(p) for p in sorted(out.iterdir())})
    (out/"manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")
    print(out, len(rows), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    for grid, step in (("main", .05), ("offset", .05), ("stress", .05), ("main", .025), ("main", .01)):
        run(grid, step, args.out/f"{grid}-{round(step*1000)}ms", args.workers)
