"""Fine fixed targets and paired early-passage ablation on the Phase B grid."""
import argparse
import json
import platform
from datetime import datetime, timezone
from pathlib import Path

from phase_b import SHIFTS, SPEEDS, WALKS, summarize
from pilot import CONFIG, Geometry, PREDICTION, ROOT, check_pair, sha, trial, write_csv

FINE = {f"fixed_{i/100:.2f}": i/100 for i in range(500, 551, 5)}
RULES = ("predictive", "brake_only", *FINE)
# The strict early-passage inequality cannot hold with a zero horizon.
# The independent stopping check still rolls forward until speed reaches zero.
BRAKE_ONLY = dict(PREDICTION, horizon_s=0.0)


def compare(run, original, ablated):
    first = next((a["t_s"] for a, b in zip(original, ablated) if a != b), None)
    if first is None and len(original) != len(ablated):
        first = (original if len(original) > len(ablated) else ablated)[min(len(original), len(ablated))]["t_s"]
    return dict(run=run, samples=len(original), brake_only_samples=len(ablated),
                same_commands=len(original) == len(ablated) and all(
                    a["requested_mps"] == b["requested_mps"] for a, b in zip(original, ablated)),
                same_log=original == ablated, first_difference_s=first)


def run_grid(step, speeds=SPEEDS, walks=WALKS, shifts=SHIFTS):
    rows, pairs = [], []
    for speed in speeds:
        controls = {}
        scenes = [(None, None)] + [(w, s) for w in walks for s in shifts]
        for walk, shift in scenes:
            suffix = "empty" if shift is None else f"w{walk:.1f}_{shift:+.2f}"
            for policy in RULES:
                c = dict(CONFIG, speed_mps=speed, step_s=step,
                         walk_mps=walk if walk is not None else CONFIG["walk_mps"],
                         creep_mps=FINE.get(policy, CONFIG["creep_mps"]))
                rule = "creep" if policy in FINE else "predictive"
                settings = BRAKE_ONLY if policy == "brake_only" else PREDICTION
                result, log = trial(rule, shift, Geometry(c), c, prediction=settings)
                result["policy"] = policy
                if shift is None:
                    controls[policy] = log
                else:
                    check_pair(controls[policy], log)
                prefix = f"{policy}_v{speed}_"
                rows.append(dict(run=prefix + suffix, control=prefix + "empty",
                                 speed_mps=speed, walk_mps=walk, **result))
                if policy == "predictive":
                    reference = log
                elif policy == "brake_only":
                    pairs.append(compare(f"predictive_v{speed}_{suffix}", reference, log))
    return rows, pairs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--step", type=float, choices=(.05, .025, .01), default=.05)
    args = parser.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    rows, pairs = run_grid(args.step)
    write_csv(out / "summary.csv", rows)
    write_csv(out / "comparison.csv", list(summarize(rows, RULES, FINE)))
    write_csv(out / "pairs.csv", pairs)
    manifest = dict(backend="geometry", generated_utc=datetime.now(timezone.utc).isoformat(),
                    python=platform.python_version(), base_config=CONFIG, step_s=args.step,
                    speeds_mps=SPEEDS, walks_mps=WALKS, shifts_s=SHIFTS,
                    prediction=PREDICTION, brake_only=BRAKE_ONLY, fixed_mps=FINE,
                    source_sha256={name: sha(ROOT / name) for name in
                                   ("ablation.py", "phase_b.py", "pilot.py", "scenario.json")},
                    output_sha256={p.name: sha(p) for p in sorted(out.glob("*.csv"))})
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(out, len(rows), "trials,", sum(p["same_log"] for p in pairs), "identical pairs")


if __name__ == "__main__":
    main()
