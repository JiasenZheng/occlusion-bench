# Occlusion Bench

Maintained by [Jiasen Zheng](https://github.com/JiasenZheng).

How should an autonomous vehicle or a robot move when part of its path is hidden? Occlusion Bench pairs a hidden hazard with an empty path to measure both contact and task completion.

The first experiment covers a road crossing. A planned indoor experiment will examine a robot carrying a box through a doorway. All results in this release are from the road crossing.

## Start here

[![Reproduce Occlusion Bench](https://github.com/JiasenZheng/occlusion-bench/actions/workflows/reproduce.yml/badge.svg?branch=main)](https://github.com/JiasenZheng/occlusion-bench/actions/workflows/reproduce.yml)

[Download ZIP](https://github.com/JiasenZheng/occlusion-bench/archive/refs/heads/main.zip) and extract it. Open `results/passage/replay.html` to compare policies in a browser, or run these commands from the project folder with Python 3.9+. The 2D study needs only the standard library.

```sh
python3 reproduce.py         # Quick check of the release and replay examples
python3 reproduce.py --full  # Also regenerate all six Pilot 03 grids
```

On Windows use `py -3` instead of `python3`. Results go into a new folder under `runs/`. [Reproduction guide](REPRODUCE.md) · [Report a match or discrepancy](https://github.com/JiasenZheng/occlusion-bench/issues/new?template=reproduction.yml)

## Pilot 03 · Can the vehicle finish a hidden crossing?

In 48 simulated layouts, moving closer to gain sight resolved all 54 empty-crossing timeouts, with a smaller minimum gap. Committing to passage reduced mean empty time by a further 0.522 s. When pedestrians exceeded the assumed speed bound, that commitment led to 589 contacts in 5,859 stress cases. The release includes failures and a more conservative follow-up.

[Study and reproduction](PASSAGE.md) · [Two-page brief](output/pdf/occlusion-bench.pdf) · [Offline comparison replay](results/passage/replay.html) · [Data](results/passage)

Download the replay and open it locally. Use the case menu to compare two policies on the same timeline. Run `python3 verify_study.py` to check the published records.

## Pilot 01 · Occluded crossing

Can a vehicle avoid a crossing pedestrian and still get through an empty crossing? This small, deterministic experiment tests three rules against the same parked obstruction.

**The included results come from a Python 2D geometry model.** The optional CARLA 0.9.16 ray adapter has not been run against a server. All vehicle motion, pedestrian motion and scoring are kinematic in both modes.

[Download or open the offline replay](sample/report.html) · [Summary table](sample/summary.csv) · [Run metadata](sample/manifest.json) · [CARLA setup](CARLA.md)

## Reproduce the sample

From this folder with Python 3.9 or newer, no additional packages are needed.

```sh
python3 -m unittest -v
python3 pilot.py --out runs/first
diff -r sample/logs runs/first/logs
diff sample/summary.csv runs/first/summary.csv
```

Open `runs/first/report.html` locally. Select any run, press Play or scrub through the recorded samples. The observer sees the pedestrian only along an unobstructed ray. The replay also shows the hidden ground truth to the reader. The run directory must be new. Each manifest records the UTC creation time, Python version, scenario settings, source and output hashes. There is no random sampling or seed.

## Results from the included 2D run

Each rule faces three arrival times and one empty crossing. The empty run is reused as the control for all three arrival times within a rule.

| Rule | Crossings completed / 3 | Contacts / 3 | Timeouts / 3 | Empty crossing | Extra empty time |
|---|---:|---:|---:|---|---:|
| React on sight | 1 | 2 | 0 | 3.60 s | 0.00 s |
| Slow approach | 3 | 0 | 0 | 8.05 s | 4.45 s |
| Stop while blocked | 0 | 0 | 3 | Timeout | Unobserved |

The stop rule never moves far enough to see past the obstruction. It produces zero contacts and zero completions. Slowing down avoids contact in these particular trials at the cost of a longer empty crossing.

In the nominal arrival case, the reactive rule first sees the pedestrian at 1.80 s. At 10 m/s, the vehicle has 11.75 m before its front reaches the near edge of the crossing person's footprint. Its nominal stopping distance is 14 m. The footprints overlap at 3.30 s. This is an illustrative failure in a constructed setting. The counts are not crash probabilities or evidence of superiority in real traffic.

## Model and measurements

- The front of a 4.5 m by 2 m rectangle starts at x = −30 m on y = 0 and travels toward positive x at 10 m/s. Completion means the front reaches x = 6 m. Runs terminate at first sampled contact, completion or 15 s.
- A stationary 10 m by 2.5 m bus proxy spans x = −12 to −2 m and y = 2.25 to 4.75 m. A person with a 0.5 m square footprint crosses at x = 0. Their center follows y = 5.5 − 1.6(t − shift) in metres, with shifts of −0.4, 0 and +0.4 s. The empty scene omits the person.
- The sight line starts at the vehicle front center. A target is hidden when the segment to its center intersects the proxy. For this one straight layout, the line's y coordinate at the bus front determines obstruction. This ideal observer has no camera field-of-view limit, perception error or image input. The fixed point (0, 3.5) measures curb visibility. It is a proxy for how much of the approach can be inspected.
- Each controller receives only the curb obstruction flag and the lateral position of a visible pedestrian. When a person is visible and has not cleared the vehicle's width, every rule requests zero speed. Otherwise the reactive rule requests 10 m/s. While the curb is blocked, the slow and stop rules request 3 and 0 m/s respectively. When it opens they request 10 m/s. The controller has no knowledge of the arrival shift.
- Requested speeds take effect after 0.4 s. Acceleration is capped at 2 m/s² and braking at 5 m/s². The 50 ms update integrates the average of beginning and ending speeds. The first-sight stopping estimate is v × 0.4 + v² / (2 × 5), assuming constant speed during reaction followed by full braking. It is a reference calculation, even when braking is already underway.
- Available distance is signed distance to x = −0.25 m at first sight. Minimum clearance is the sampled Euclidean gap between the two rectangles. Contact includes touching. A between-sample event could be missed. Tests also check outcome labels at 25 and 10 ms.
- Extra empty time is completion time minus the uninterrupted 3.60 s transit. It measures the full approach cost, not time waiting after visibility. Missing events and censored times are blank. The program checks paired histories up to first sight. Rows in the log include hidden states for auditing.
- See [scenario.json](scenario.json) for assumptions. New layouts may require a different intersection test and replay scale. This pilot uses no trained models, vehicle dynamics engine, real sensor data or private assets. It does not evaluate a world model or establish actual road safety.

## Files

`pilot.py` runs the trials. `carla_sensor.py` replaces the analytic sight line with CARLA ray queries. `report.py` embeds the full sampled trajectory into `template.html`. Each output includes a CSV file for each run, a summary, a self-contained replay and a manifest. Run names encode policy and arrival offset in seconds. The program and initial analysis were prepared with AI assistance.

## Pilot 02 · Phase A and fixed-speed sweep

Run the extended 2D experiment in a fresh directory with Python 3.9 or newer.

```sh
python3 pilot.py --phase-a --out runs/pilot02
```

The first 16 rows cover the original policies and the predictive controller. The sweep reuses the original 3 m/s slow approach and adds targets from 3.5 to 8 m/s in 0.5 m/s increments, for 56 trajectories in total. Fixed targets apply only while the curb is blocked. Every policy brakes for a visible pedestrian until they clear the lane. The default command still runs Pilot 01.

At each 50 ms step with no visible pedestrian, the predictor inverts the 2D sight line to find the nearest possible hidden pedestrian center. It assumes motion toward the lane at up to 2 m/s. It rolls forward the queued 0.4 s of commands and tries one new command at a time, from 10 to 0 m/s in 0.5 m/s decrements. Each candidate is followed by simulated maximum braking. The first acceptable candidate either stops at least 1 m before the footprint or clears it by 1 m at the rear before the earliest possible pedestrian entry and within 3 s. The stopping check continues to rest. If neither condition holds, it requests zero. Once the front passes the bus edge, the crossing line is fully visible. This controller uses ego motion and known geometry in addition to the observations available to the original rules.

### Observed 2D results at 50 ms

| Policy | Empty time (s) | Empty delay (s) | Mean time with pedestrian (s) | Smallest sampled gap (m) |
|---|---:|---:|---:|---:|
| Fixed 3 m/s | 8.05 | 4.45 | 10.88 | 7.87 |
| Predictive | 6.30 | 2.70 | 7.40 | 1.25 |
| Fixed 8 m/s | 4.25 | 0.65 | 7.92 | 1.75 |

All 11 fixed targets and the predictor completed all four trials without sampled contact. The predictor reduced empty delay by 39.3% relative to 3 m/s and tied 4.5 m/s. The fastest tested fixed target saved another 2.05 s on the empty crossing. The predictor finished sooner in each pedestrian trial but had a smaller minimum gap than the 8 m/s rule.

Disabling the early passage condition (setting the prediction horizon to zero) left all four predictive trajectories unchanged. In these trials the stopping constraint alone explains the decisions. At 25 and 10 ms all outcome labels stayed the same, while predictive empty time changed to 6.175 and 6.12 s respectively. These are sensitivity checks on the same scenarios. The sweep cannot establish a generally safe speed or an advantage from pedestrian reachability prediction.

## Pilot 02 · Phase B

Run each command in a fresh output directory. The runner imports the Phase A controllers unchanged.

```sh
python3 phase_b.py --out runs/phase-b
python3 phase_b.py --step 0.025 --out runs/phase-b-25ms
python3 phase_b.py --step 0.01 --out runs/phase-b-10ms
```

The grid crosses 31 arrival offsets (−1.5 to +1.5 s in 0.1 s steps), three walking speeds (1, 1.6, 2 m/s) and three initial vehicle speeds (8, 10, 12 m/s). As in the pilot, initial speed also sets the unobstructed cruise target. Each of 14 policies runs 279 pedestrian trials and three empty controls, one per vehicle speed. Every pedestrian trial is checked against its empty control up to first sight. Each time grid yields 3,948 trials.

- `summary.csv` records one row per trial with its control ID.
- `comparison.csv` gives overall and per-speed counts and unweighted means. Faster, tie and slower counts compare each policy with prediction on matching trials. A scene group with any failure has no mean completion time or paired time ranking. The pass flag requires all pedestrian and empty trials in the group to complete.
- `manifest.json` records the grid, controller settings and hashes. Phase B saves summary data only.

### Observed results at 50 ms

| Policy | Contacts / 279 | Mean empty time (s) | Mean crossing time with pedestrian (s) | Minimum sampled gap (m) |
|---|---:|---:|---:|---:|
| Predictive | 0 | 6.37 | 8.23 | 1.000 |
| Fixed 5 m/s | 0 | 5.85 | 9.39 | 0.445 |
| Fixed 5.5 m/s | 3 | 5.50 | — | 0 |
| Fixed 8 m/s | 87 | 4.27 | — | 0 |

Fixed targets from 3 to 5 m/s in 0.5 m/s increments passed every trial. Of these, 5 m/s was fastest on average in both scene groups. It beat prediction on all three empty controls, but was faster in only two pedestrian trials, tied once and slower in 276. All three contacts at 5.5 m/s occurred at 12 m/s initial speed, 1 m/s walking speed and offsets +1.3 to +1.5 s. Both finer time grids gave the same set of passing policies.

No tested fixed target beat prediction on both means. With equal weights within each group, the 50 ms means favor 5 m/s if empty scenes exceed about 69% of the mix. That threshold depends on the time step and the chosen scenario distribution. The grid does not estimate traffic frequencies or guarantee safety between samples.

## Phase B follow-up · Fine targets and early-passage ablation

```sh
python3 ablation.py --out runs/fine
python3 ablation.py --step 0.025 --out runs/fine-25ms
python3 ablation.py --step 0.01 --out runs/fine-10ms
```

Each run uses the complete Phase B grid, 11 fixed targets from 5.00 to 5.50 m/s in 0.05 m/s increments, the original predictor and a braking-only variant (3,666 trials). The variant sets the early-passage horizon to zero. This disables the only decision that uses estimated hidden pedestrian entry time. It retains the visibility gate, queued commands, discrete target search, full braking rollout, 1 m margin and visible pedestrian response. A synthetic unit test verifies that the switch can change a command.

Alongside the Phase B summary and comparison formats, `pairs.csv` compares requested speeds and every logged field at six-decimal precision, including the time of the first difference if one exists. All 282 pairs matched at each step size. The dynamic stopping check with the shared controller logic reproduced the full results. The hidden pedestrian entry estimate provided no observed benefit on this grid.

| 50 ms policy | Contacts / 279 | Empty mean (s) | Pedestrian mean (s) | Minimum sampled gap (m) |
|---|---:|---:|---:|---:|
| Fixed 5.00 m/s | 0 | 5.85 | 9.39 | 0.445 |
| Fixed 5.05 m/s | 0 | 5.82 | 9.37 | 0.293 |
| Fixed 5.10 m/s | 0 | 5.77 | 9.34 | 0.140 |
| Predictive | 0 | 6.37 | 8.23 | 1.000 |
| Braking only | 0 | 6.37 | 8.23 | 1.000 |

At 50 ms, 5.15 m/s made contact once (12 m/s vehicle, 1 m/s pedestrian, +1.5 s shift). The curb opened at 3.30 s and the pedestrian appeared at 3.40 s. Queued acceleration raised speed to 5.35 m/s before braking at 3.80 s. At 25 and 10 ms, 5.15 m/s passed with minimum gaps of 0.06125 and 0.0989 m. Every tested target from 5.20 m/s upward made contact on each time grid. Changing the step changes both action timing and contact sampling. The highest tested target passing all three grids was 5.10 m/s. This finite sweep cannot establish a continuous safety threshold.

## Pilot 02 · Occluder geometry scan

**No tested layout changed a command or improved completion time relative to Brake Only.** Moving the obstruction exposed an empty-crossing deadlock shared by both policies.

[Layout results](results/geometry/layouts.csv) · [Paired trials](results/geometry/pairs.csv) · [Empty-control audit](results/geometry/audit.csv) · [Scan manifest](results/geometry/manifest.json)

```sh
python3 geometry_scan.py --out runs/geometry
python3 geometry_audit.py --out runs/geometry-audit
```

The scan varies the distance from the obstruction's front to the crossing center (0.5, 1, 1.25, 1.5, 2, 3, 5, 8 m) and the distance from its near side to the lane center (1.25, 1.5, 1.75, 2, 2.25, 2.75 m). The rectangle size and both Phase B policies are unchanged. Each of the 48 layouts uses 279 pedestrian cases and three empty controls per policy at 50 ms. Positive saved time means the full predictor finished sooner. Unfinished pairs have no time saving.

All 13,536 pairs had matching commands, motion and complete logged records at six-decimal precision. Of the 13,392 pedestrian pairs, 114 began with the person visible and 13,278 began hidden. The scan flags initial visibility separately from curb visibility and checks each unseen prefix against its empty control. All pedestrian trials completed without sampled contact.

| Front distance tested (m) | Empty completions per policy | Empty timeouts per policy | Changed command sequences |
|---|---:|---:|---:|
| 0.5, 1, 1.25 | 0 / 54 | 54 | 0 |
| 1.5, 2, 3, 5, 8 | 90 / 90 | 0 | 0 |

On the three closest layouts at every lateral offset, the car stopped about 1.25 m short of the crossing. Both policies keep the stopping constraint until the car reaches the obstruction's front or a pedestrian becomes visible. Opening the curb sight line alone does not release the constraint. On an empty crossing the car can remain stopped through the 15 s timeout. The equality case at 1.25 m is sensitive to numerical precision.

### Why the entry-time estimate had no effect

While the person is hidden, the controller evaluates queued commands, one candidate step and then maximum braking. For early passage the front must reach +5.75 m (4.5 m vehicle length, 0.25 m pedestrian half-size and 1 m margin) before possible entry. The audit replays every empty approach before the bus edge and substitutes the highest allowed candidate at each decision. The speed update is monotone in target speed, so braking to rest from this candidate bounds forward travel for all candidates at that step.

The farthest such stopping positions were −0.535 m at 50 ms, −0.903125 m at 25 ms and −1.1525 m at 10 ms. No candidate met even the spatial requirement. Changing the estimated entry time could not make it feasible. The empty controls cover the hidden prefixes by construction. Once visible, the pedestrian stays visible in this geometry and both policies use the same response. The finer grids checked only the 144 empty pairs each and reproduced the same timeout pattern. The audit concerns these sampled approaches and this particular one-step action followed by braking.
