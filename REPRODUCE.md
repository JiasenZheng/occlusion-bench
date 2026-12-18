# Reproduce Occlusion Bench

Choose a goal. The 2D benchmark runs on a CPU with standard CPython. It needs no package installation, credentials, simulator, network connection after download or graphics hardware. CARLA and PDF authoring are separate optional tasks.

| Goal | Run from the extracted project folder | What you get |
|---|---|---|
| Explore without Python | Open [results/passage/replay.html](results/passage/replay.html) in a browser | Four recorded scenarios with paired controls |
| Check the release | `python3 reproduce.py` | Tests, data verification, 12 new sample logs and four re-simulated replay cases across five policies |
| Re-run Pilot 03 | `python3 reproduce.py --full` | Everything above plus all six newly generated grids and exact output comparisons |

## Get a copy

[Download the main branch ZIP](https://github.com/JiasenZheng/occlusion-bench/archive/refs/heads/main.zip), extract it and open a terminal in the folder containing `reproduce.py`. Alternatively, use Git.

```sh
git clone https://github.com/JiasenZheng/occlusion-bench.git
cd occlusion-bench
git rev-parse HEAD
```

For a repeatable citation, save the full commit ID. To retrieve a specific version, replace `COMMIT` in `https://github.com/JiasenZheng/occlusion-bench/archive/COMMIT.zip` with the ID from that run. A ZIP has no Git metadata, so keep the URL alongside your report.

## Run locally

Use CPython 3.9 or later. Python 3.12 matches the full CI job. No activation step is required.

**macOS or Linux**

```sh
python3 --version
python3 reproduce.py
python3 reproduce.py --full
```

**Windows PowerShell**

```powershell
py -3 --version
py -3 reproduce.py
py -3 reproduce.py --full
```

If your installation provides `python` instead, use it in place of `python3` or `py -3`. For an isolated interpreter without pip, the following alternatives work from the project root.

```sh
# macOS / Linux
python3 -m venv --without-pip .venv
.venv/bin/python reproduce.py --full
```

```powershell
# Windows
py -3 -m venv --without-pip .venv
.\.venv\Scripts\python.exe reproduce.py --full
```

Each command prints the location of a fresh directory under `runs/`. Pass `--out my-run` to choose a new folder. Existing folders are refused. The full run uses up to four worker processes and takes longer than the quick check. Larger grids can be quiet for several minutes. No command uploads results.

## Recognize a match

The command exits with code 0 on success. Expect one of these final lines.

```text
PASS (quick) | 14 matched files | 0 of 6 large grids regenerated
PASS (full) | 31 matched files | 6 of 6 large grids regenerated
```

Both modes run unit tests, validate the published manifests, verify scenario coverage, recompute tables from 272,025 stored policy evaluations and compare the main Brake results with the earlier geometry study. They recreate the Pilot 01 summary and 12 trajectory logs plus the Pilot 03 HTML replay. The Pilot 01 logs include expected contacts and timeouts.

Full mode also regenerates 17 data files across the six grids. It checks input metadata, then compares SHA-256 digests of the exact CSV bytes after decompression. Gzip timestamps and compression choices can vary. Do not compare new gzip file hashes directly with the committed ones. The committed archive hashes still matter for integrity checks. This procedure does not regenerate every historical Pilot 02 sweep, the PDF or the CARLA fixture.

| Grid | Policy evaluations | Why it is included |
|---|---:|---|
| main-50ms | 67,680 | Primary comparison |
| main-25ms | 67,680 | Shorter time step |
| main-10ms | 67,680 | Shortest time step |
| offset-50ms | 12,600 | Different grid values |
| stress-50ms | 29,610 | Speeds beyond the initial bound |
| finite-50ms | 26,775 | Finite obstruction and delayed starts |

These counts include repeated scenarios, controllers and time steps. See [the study](PASSAGE.md) for the model's assumptions. As a spot check, the [stress table](results/passage/stress-50ms/metrics.csv) lists 574 sampled contacts and 589 interval contacts for Dual. Read the `swept_contact` column when assessing contact. Passing means reproducing the published observations, including failures.

## Inspect or share a report

- `report.json` records mode, status, UTC start, elapsed time, Python, OS, CPU architecture, local Git revision when available, tracked changes, completed stages, regenerated grids and matched file digests. A null revision is normal for an extracted archive. The tracked-change flag excludes untracked files. Use a fresh copy for an independent run.
- `sample/report.html` and `replay.html` open locally. The latter rebuilds the selected examples and compares their summaries with stored rows.
- In full mode, `passage/<grid>/` contains the newly generated compressed CSV, manifest and tables. Expand `trials.csv.gz` with a gzip reader to inspect individual cases.
- [Submit a voluntary reproduction report](https://github.com/JiasenZheng/occlusion-bench/issues/new?template=reproduction.yml) for a match or discrepancy. Share the revision, command, environment, any changes and observed result. Review logs and reports before sharing on a public issue. Remove private paths and identifying information. Third-party reproduction requires someone outside the project to actually perform the exercise.

## GitHub Actions

[Open the workflow](https://github.com/JiasenZheng/occlusion-bench/actions/workflows/reproduce.yml). Pushes to main and pull requests targeting main run three quick checks and one full Linux check. The same workflow can be started manually from the Actions tab by users with the necessary repository access. A fork can run it in its own Actions tab after enabling Actions there. Review the workflow before running code.

The four jobs use read-only repository access. Each requests a 14-day artifact with the JSON report and two offline replays. The full job includes fresh summary tables. Open a completed run and select the artifact for the job you want. The command-line instructions work without a GitHub account.

## Troubleshooting

| Symptom | What to do |
|---|---|
| Python command missing | Install [CPython](https://www.python.org/downloads/) and reopen the terminal. On Windows try `python` or `py -3`. |
| Output exists | Omit `--out` or use another new name. A partial run remains available for inspection. |
| Source hash mismatch | Start from a fresh ZIP or checkout at the same revision. Preserve LF endings. Inspect `git status --short` and avoid editing released inputs. |
| Data mismatch | Keep the first failing filename and hashes. Compare decompressed CSV files. Do not replace the reference data to make a run pass. |
| Read-only checkout | Add `--out` followed by a writable, unused directory. |
| Worker or memory limits | Try quick mode first. Use a machine that permits local Python child processes for the full run. |
| Failure before a report appears | Save the first error and Python version. A startup or output-directory error may precede report creation. |
