"""Phase B. Paired 2D sweep with the unchanged Phase A controllers."""
import argparse
import json
import platform
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

from pilot import (CONFIG, FIXED, POLICIES, PREDICTION, ROOT, Geometry,
                   check_pair, sha, trial, write_csv)

SPEEDS = (8, 10, 12)
WALKS = (1.0, 1.6, 2.0)
SHIFTS = tuple(i / 10 for i in range(-15, 16))
RULES = (*POLICIES, "predictive", *FIXED)
TARGETS = dict(creep=CONFIG["creep_mps"], **FIXED)


def sweep(step, speeds=SPEEDS, walks=WALKS, shifts=SHIFTS):
    for speed in speeds:
        for policy in RULES:
            rule = "creep" if policy in TARGETS else policy
            c = dict(CONFIG, step_s=step, speed_mps=speed,
                     creep_mps=TARGETS.get(policy, CONFIG["creep_mps"]))
            control = f"{policy}_v{speed}_empty"
            result, empty = trial(rule, None, Geometry(c), c)
            result["policy"] = policy
            yield dict(run=control, control=control, speed_mps=speed, walk_mps=None, **result)
            for walk in walks:
                scene = dict(c, walk_mps=walk)
                sensor = Geometry(scene)
                for shift in shifts:
                    result, log = trial(rule, shift, sensor, scene)
                    check_pair(empty, log)
                    result["policy"] = policy
                    key = f"{policy}_v{speed}_w{walk:.1f}_{shift:+.2f}"
                    yield dict(run=key, control=control, speed_mps=speed, walk_mps=walk, **result)


def summarize(rows, rules=RULES, targets=TARGETS):
    # Only compare times over a complete set of matched scenarios.
    for speed in [None] + sorted({r["speed_mps"] for r in rows}):
        subset = [r for r in rows if speed is None or r["speed_mps"] == speed]
        reference = {r["run"][len("predictive"):]: r for r in subset
                     if r["policy"] == "predictive"}
        for policy in rules:
            group = [r for r in subset if r["policy"] == policy]
            crossing = [r for r in group if r["scene"] == "crossing"]
            empty = [r for r in group if r["scene"] == "empty"]
            counts = Counter(r["status"] for r in crossing)
            passed = all(r["status"] == "complete" for r in group)
            stats = dict(speed_mps=speed or "all", policy=policy, target_mps=targets.get(policy),
                         complete=counts["complete"], contacts=counts["contact"],
                         timeouts=counts["timeout"], empty_complete=sum(
                             r["status"] == "complete" for r in empty), passed=passed,
                         min_gap_m=min(r["min_gap_m"] for r in crossing))
            for name, trials in (("empty", empty), ("crossing", crossing)):
                valid = all(r["status"] == "complete" for r in trials)
                stats[name + "_mean_s"] = round(mean(r["end_s"] for r in trials), 6) if valid else None
                if name == "empty":
                    stats["empty_delay_s"] = round(mean(r["empty_delay_s"] for r in trials), 6) if valid else None
                refs = [reference[r["run"][len(policy):]] for r in trials]
                paired = valid and all(r["status"] == "complete" for r in refs)
                diffs = [r["end_s"] - ref["end_s"] for r, ref in zip(trials, refs)]
                for label, count in (("faster", sum(d < 0 for d in diffs)),
                                     ("tie", diffs.count(0)), ("slower", sum(d > 0 for d in diffs))):
                    stats[name + "_" + label] = count if paired else None
            yield stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--step", type=float, choices=(.05, .025, .01), default=CONFIG["step_s"])
    args = parser.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    rows = list(sweep(args.step))
    stats = list(summarize(rows))
    write_csv(out / "summary.csv", rows)
    write_csv(out / "comparison.csv", stats)
    manifest = dict(backend="geometry", generated_utc=datetime.now(timezone.utc).isoformat(),
                    python=platform.python_version(), base_config=CONFIG, step_s=args.step,
                    speeds_mps=SPEEDS, walks_mps=WALKS, shifts_s=SHIFTS,
                    prediction=PREDICTION, fixed_mps=TARGETS,
                    source_sha256={name: sha(ROOT / name) for name in
                                   ("phase_b.py", "pilot.py", "scenario.json")},
                    output_sha256={p.name: sha(p) for p in sorted(out.glob("*.csv"))})
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(len(rows), "trials in", out)


if __name__ == "__main__":
    main()
