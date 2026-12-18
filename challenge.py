"""Follow-up with finite obstruction, delayed starts and unseen grid values."""
import argparse
import csv
import gzip
import io
import json
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path

from crossing_control import POLICIES, controller, reserve
from pilot import CONFIG, ROOT, advance, clearance, sha, write_csv
from study import metrics

DISTANCES = (.45, .9, 1.2, 1.4, 2.4, 4.5, 7.5)
LATERALS = (1.35, 1.9, 2.6)
SPEEDS = (8.5, 10.5, 11.5)
WALKS = (1.75, 2.25, 3.25, 4.75)
LAUNCH = tuple(i/4 for i in range(21))
START_Y = 6.75


def occluded(x, y, c):
    """Ray parameter ranges through the two slabs of the finite box."""
    if x >= c["bus_front_m"] or y <= 0:
        return False
    x0 = c["bus_front_m"] - c["bus_length_m"]
    y0 = c["bus_near_m"]
    enter = max(0, (x0 - x)/(-x), y0/y)
    leave = min(1, (c["bus_front_m"] - x)/(-x), (y0 + c["bus_width_m"])/y)
    return enter <= leave


def crossing_time(target, x, v, nv, dt):
    """Invert displacement under constant acceleration over this step."""
    if target <= x:
        return 0.
    if target > x + (v+nv)*dt/2:
        return float("inf")
    end_speed = max(0., v*v + 2*(nv-v)*(target-x)/dt)**.5
    return 2*(target-x)/(v+end_speed)


def case(c, action, walk, launch, control):
    dt = c["step_s"]
    x, v = c["start_m"], c["speed_mps"]
    queue = (v,) * round(c["reaction_s"]/dt)
    committed = seen = hit = False
    closest = None
    limit = round(c["timeout_s"]/dt)
    pad = c["person_half_size_m"]
    width = c["half_width_m"] + pad
    for i in range(limit+1):
        t = i * dt
        y = None if walk is None else START_Y - walk * max(0., t-launch)
        obs = y if y is not None and not occluded(x, y, c) else None
        seen |= obs is not None
        cmd, slack = action(x, v, queue, obs, committed)
        committed |= slack is not None
        if walk is None:
            control.append((x,v,cmd))
        elif not seen and (x,v,cmd) != control[i]:
            raise AssertionError("Hidden-input mismatch")
        gap = clearance(x, y, c)
        if gap is not None:
            closest = gap if closest is None else min(closest, gap)
        if gap == 0 or x >= c["finish_m"] or i == limit:
            status = "contact" if gap == 0 else "complete" if x >= c["finish_m"] else "timeout"
            break
        nx, nv = advance(x, v, queue[0], c)
        queue = queue[1:] + (cmd,)
        if walk is not None and nx >= -pad and x <= c["length_m"]+pad:
            enter = t + crossing_time(-pad, x, v, nv, dt)
            leave = t + min(dt, crossing_time(c["length_m"]+pad, x, v, nv, dt))
            hit |= enter <= launch+(START_Y+width)/walk and leave >= launch+(START_Y-width)/walk
        x, v = nx, nv
    return dict(status=status, end_s=round(t,6), min_gap_m=None if closest is None else round(closest,6),
                committed=int(committed), swept_contact=int(hit or gap == 0))


def block(args):
    d, lateral, speed = args
    c = dict(CONFIG, bus_front_m=-d, bus_near_m=lateral, speed_mps=speed)
    rows = []
    for policy in POLICIES:
        action = controller(policy,c)
        control = []
        for walk, launch in [(None,None), *product(WALKS,LAUNCH)]:
            result = case(c, action, walk, launch, control)
            rows.append(dict(distance_m=d,lateral_m=lateral,speed_mps=speed,walk_mps=walk,
                             launch_s=launch,policy=policy,reserve_m=round(reserve(policy,c),6),**result))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    out = parser.parse_args().out
    out.mkdir(parents=True,exist_ok=False)
    with ProcessPoolExecutor(4) as pool:
        rows = [r for batch in pool.map(block,product(DISTANCES,LATERALS,SPEEDS)) for r in batch]
    with gzip.GzipFile(str(out/"trials.csv.gz"),"wb",mtime=0) as gz, io.TextIOWrapper(gz,encoding="utf-8",newline="") as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    normalized = [dict(r,shift_s=r["launch_s"],commit_s=0 if r["committed"] else None) for r in rows]
    write_csv(out/"metrics.csv",list(metrics(normalized)))
    sources = ["challenge.py","study.py","crossing_control.py","pilot.py","scenario.json","ablation.py","geometry_scan.py","phase_b.py"]
    manifest = dict(grid="finite",step_s=CONFIG["step_s"],start_y=START_Y,
                    axes=[DISTANCES,LATERALS,SPEEDS,WALKS,LAUNCH],policies=POLICIES,
                    source_sha256={p:sha(ROOT/p) for p in sources},
                    output_sha256={p.name:sha(p) for p in sorted(out.iterdir())})
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(len(rows))
