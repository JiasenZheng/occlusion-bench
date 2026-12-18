"""Check the release offline or regenerate every Pilot 03 trial. Standard library only."""
import argparse
import gzip
import hashlib
import json
import platform
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REFERENCE = ROOT / "results" / "passage"
GRIDS = ("main-50ms", "main-25ms", "main-10ms", "offset-50ms", "stress-50ms", "finite-50ms")


def digest(path):
    """Ignore gzip metadata and compression differences, retain exact CSV bytes."""
    h = hashlib.sha256()
    reader = gzip.open if path.suffix == ".gz" else open
    with reader(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 256), b""):
            h.update(chunk)
    return h.hexdigest()


def compare(expected, actual, label, matches):
    original, new = digest(expected), digest(actual)
    if original != new:
        raise ValueError(f"{label} differs (expected {original}, got {new})")
    matches[label] = new


def compare_grid(name, path, matches):
    ref = REFERENCE / name
    files = ["metrics.csv", "trials.csv.gz"]
    if name != "finite-50ms":
        files.append("effects.csv")
    for filename in files:
        compare(ref / filename, path / filename, f"{name}/{filename}", matches)
    # The compressed output hash is specific to the compressor used on each host.
    def metadata(folder):
        data = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        del data["output_sha256"]
        return data
    if metadata(ref) != metadata(path):
        raise ValueError(f"{name} manifest inputs differ")


def revision():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True,
                                       stderr=subprocess.DEVNULL, timeout=10).strip()
    try:
        if Path(git("rev-parse", "--show-toplevel")).resolve() == ROOT:
            return {"commit": git("rev-parse", "HEAD"),
                    "tracked_changes": bool(git("status", "--porcelain", "-uno"))}
    except (OSError, subprocess.SubprocessError):
        pass
    return {"commit": None, "tracked_changes": None}


def execute(out, full):
    started = time.monotonic()
    report = dict(mode="full" if full else "quick", status="running", **revision(),
                  utc=datetime.now(timezone.utc).isoformat(), python=platform.python_version(),
                  system=platform.system(), architecture=platform.machine(),
                  passed=[], matched_sha256={}, regenerated_grids=[])
    matches = report["matched_sha256"]

    def run(label, *args):
        print(f"\n>>> {label}", flush=True)
        cmd = [sys.executable, "-B", "-E", "-s", "-X", "utf8", *map(str, args)]
        if subprocess.run(cmd, cwd=ROOT).returncode:
            raise ValueError(f"{label} failed. See output above.")
        report["passed"].append(label)

    try:
        run("Unit tests", "-m", "unittest", "discover", "-s", ".", "-p", "test_*.py")
        run("Published records", "verify_study.py")
        run("Pilot 01 simulation", "pilot.py", "--out", out / "sample")
        logs = sorted((ROOT / "sample" / "logs").glob("*.csv"))
        if len(logs) != 12 or {p.name for p in logs} != {p.name for p in (out/"sample"/"logs").glob("*.csv")}:
            raise ValueError("Pilot 01 must have exactly 12 matching log names")
        for ref in [ROOT / "sample" / "summary.csv", *logs]:
            rel = ref.relative_to(ROOT)
            compare(ref, out / rel, rel.as_posix(), matches)
        run("Pilot 03 replay cases", "passage_replay.py", "--out", out / "replay.html")
        compare(REFERENCE / "replay.html", out / "replay.html", "replay.html", matches)
        if full:
            data = out / "passage"
            run("Regenerate five passage grids", "study.py", "--out", data)
            run("Regenerate finite rectangle", "challenge.py", "--out", data / "finite-50ms")
            for name in GRIDS:
                compare_grid(name, data / name, matches)
                report["regenerated_grids"].append(name)
                print("Matched", name)
        report["status"] = "pass"
    except (OSError, ValueError, KeyError, EOFError) as exc:
        report["status"] = "fail"
        report["error"] = str(exc).replace(str(ROOT), "<repo>").replace(str(out), "<out>")
        print("FAIL", exc, file=sys.stderr)
    finally:
        report["elapsed_seconds"] = round(time.monotonic() - started, 2)
        (out / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print("Report:", out / "report.json")
    if report["status"] != "pass":
        return 1
    print(f"PASS ({report['mode']}) | {len(matches)} matched files | "
          f"{len(report['regenerated_grids'])} of 6 large grids regenerated")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="Also regenerate all six Pilot 03 grids")
    parser.add_argument("--out", type=Path, help="New results folder (default: unique folder in runs/)")
    args = parser.parse_args()
    if sys.version_info < (3, 9):
        parser.error("Use Python 3.9 or later")
    try:
        if args.out:
            out = args.out.resolve()
            out.mkdir(parents=True, exist_ok=False)
        else:
            (ROOT / "runs").mkdir(exist_ok=True)
            out = Path(tempfile.mkdtemp(prefix="reproduce-", dir=ROOT / "runs"))
    except FileExistsError:
        parser.error("Output exists. Choose a fresh folder or omit --out.")
    except OSError as exc:
        parser.error(str(exc))
    return execute(out, args.full)


if __name__ == "__main__":
    sys.exit(main())
