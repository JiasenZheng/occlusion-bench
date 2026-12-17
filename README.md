# Occlusion Bench

How should an autonomous vehicle or a robot move when part of its path is hidden? Occlusion Bench pairs a hidden hazard with an empty path to measure both contact and task completion.

The first experiment covers a road crossing. A planned indoor experiment will examine a robot carrying a box through a doorway. All results in this release are from the road crossing.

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
