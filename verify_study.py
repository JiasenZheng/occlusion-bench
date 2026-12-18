"""Verify source and output hashes, matched scenario coverage and published totals."""
import csv
import gzip
import json
from itertools import product
from pathlib import Path

from pilot import ROOT, sha
from study import effects, metrics

DATA = ROOT/"results"/"passage"


def equal(a, b, context):
    if a != b:
        raise ValueError(f"Mismatch in {context}")


def read_rows(path):
    with gzip.open(path/"trials.csv.gz", "rt") as f:
        for row in csv.DictReader(f):
            result = {k:(v if k in ("policy","status") else float(v) if v else None) for k,v in row.items()}
            if "launch_s" in result:
                result.update(shift_s=result["launch_s"],commit_s=0 if result["committed"] else None)
            result["swept_contact"] = int(result["swept_contact"])
            yield result


def validate(path):
    manifest = json.loads((path/"manifest.json").read_text())
    for folder, key in ((ROOT, "source_sha256"), (path, "output_sha256")):
        for name, digest in manifest[key].items():
            equal(sha(folder/name),digest,name)
    rows = list(read_rows(path))
    axes = manifest["axes"]
    expected = set(product(*axes,manifest["policies"]))
    expected.update(product(*axes[:3],[None],[None],manifest["policies"]))
    equal(len(expected),len(rows),path)
    index = {(r["distance_m"],r["lateral_m"],r["speed_mps"],r["walk_mps"],r["shift_s"],r["policy"]): r
             for r in rows}
    equal(set(index),expected,path)
    for name, fn in (("metrics",metrics),("effects",effects)):
        if name == "effects" and manifest["grid"] == "finite":
            continue
        with (path/(name+".csv")).open() as f:
            saved = list(csv.DictReader(f))
        calculated = [{k:"" if v is None else str(v) for k,v in r.items()} for r in fn(rows)]
        equal(calculated,saved,name)
    if path.name == "main-50ms":
        with (ROOT/"results"/"geometry"/"pairs.csv").open() as f:
            old = list(csv.DictReader(f))
        equal(len(old),len(rows)//5,"baseline size")
        for r in old:
            key = tuple(float(r[k]) if r[k] else None for k in
                        ("distance_m","lateral_m","speed_mps","walk_mps","shift_s"))
            current = index[key+("brake",)]
            equal((current["status"],current["end_s"],current["min_gap_m"]),
                  (r["brake_status"], float(r["brake_end_s"]),float(r["brake_gap_m"]) if r["brake_gap_m"] else None),key)
    return len(rows)


if __name__ == "__main__":
    total = 0
    for name in ("main-50ms","main-25ms","main-10ms","offset-50ms","stress-50ms","finite-50ms"):
        count = validate(DATA/name)
        print(name,count)
        total += count
    print("Verified",total,"policy runs including sensitivity checks")
