"""Write a portable, offline side-by-side replay of four audited cases."""
import argparse
import json
from pathlib import Path

from crossing_control import POLICIES, controller, simulate
from pilot import CONFIG
from verify_study import DATA, read_rows

CASES = [
    ("Empty crossing", .5, 1.25, 10, None, None, "Brake stops before it can see beyond the obstruction. Peek can move closer. Dual also commits to passage."),
    ("Hidden pedestrian", 5, 2.25, 12, 1., 1.5, "Dual commits just before sight. Compare with Peek, which uses the same stopping reserve."),
    ("Bound exceeded", .5, 1.25, 8, 5., 5.8, "The pedestrian exceeds the 2 m/s assumption. Compare Dual with Guarded on the same trajectory."),
    ("Between samples", .5, 1.25, 10, 3.5, 5.2, "Dual reaches the finish with no sampled contact. The interval check detects overlap between frames."),
]


def build(out=DATA / "replay.html"):
    clips = []
    for title,d,y,v,w,s,note in CASES:
        c = dict(CONFIG, bus_front_m=-d,bus_near_m=y,speed_mps=v)
        grid = "stress-50ms" if w and w>2 else "main-50ms"
        ref = {r["policy"]:r for r in read_rows(DATA/grid) if
               (r["distance_m"],r["lateral_m"],r["speed_mps"],r["walk_mps"],r["shift_s"])==(d,y,v,w,s)}
        tracks = {}
        for policy in POLICIES:
            result,_,log = simulate(c,controller(policy,c),w,s,trace=True)
            if any(ref[policy][k] != value for k,value in result.items()):
                raise ValueError("Replay diverged")
            tracks[policy] = dict(**result,log=log)
        clips.append(dict(title=title,d=d,y=y,v=v,w=w,s=s,note=note,tracks=tracks))
    html = Path(__file__).with_name("passage.html.in").read_text(encoding="utf-8")
    out.write_bytes(html.replace("__DATA__",json.dumps(clips,separators=(",",":"))).encode("utf-8"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DATA / "replay.html")
    build(parser.parse_args().out)
