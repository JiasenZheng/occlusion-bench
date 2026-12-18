# Pilot 03 | Stopping, gaining sight and committing to passage

[Two-page technical brief](output/pdf/occlusion-bench.pdf) · [Downloadable replay](results/passage/replay.html) · [Evidence directory](results/passage)

A car can avoid every pedestrian by staying still. An empty crossing tests whether the same controller can finish when the hazard never appears. This experiment separates two choices available to a vehicle approaching an obstruction. Can it move closer while keeping a stopping option? Can it instead clear the crossing before an unseen pedestrian could enter?

## What changed

The [previous comparison](results/geometry/layouts.csv) found identical decisions from two controllers. After one candidate action both simulated full braking. Neither could predict clearing the crossing. Pilot 03 evaluates a sustained cruise request as a separate action. The first four policies form a two-by-two comparison. The fifth was developed after seeing stress failures.

| Policy | Stopping reserve | Sustained passage | Assumed maximum pedestrian speed |
|---|---|---|---|
| Brake | 1 m | Off | Unused |
| Go | 1 m | On | 2 m/s |
| Peek | Geometry-dependent | Off | Unused |
| Dual | Geometry-dependent | On | 2 m/s |
| Guarded | Geometry-dependent | On | 5 m/s |

The vehicle travels along positive x. The crossing lies at x = 0. The geometry-dependent reserve is the smaller of 1 m and the distance from the obstruction's front to the crossing minus the pedestrian half-size (0.25 m) and 0.10 m of travel beyond the edge. It must be positive. This adjustment gives the front of the car room to move beyond the sight obstruction before stopping. It deliberately trades clearance for progress.

For each unseen approach, the controller uses its position, speed, queued requests and the mapped obstruction. It finds the lowest hidden pedestrian center along the crossing line from the tangent to the near front corner. The distance from that center to lateral overlap, divided by the assumed speed bound, gives an earliest possible arrival. The passage branch rolls out the queued 0.4 s of commands and then requests cruise speed continuously. It commits only if the simulated front reaches +5.75 m (rear clear plus 1 m) strictly before that arrival. The request then stays at cruise even if the pedestrian appears. This irreversible choice makes a wrong speed assumption consequential. No actual pedestrian speed, start time or hidden position is passed to the controller.

Until commitment the stopping branch uses the earlier discrete braking rollout. After detection and without a commitment it requests a stop until the pedestrian has cleared the lane. All simulations use the same kinematics, 15 s timeout and center-point visibility model. Unseen decisions are checked against an empty trajectory. The measured closest gap is sampled. The additional contact test checks interval overlap under constant vehicle acceleration within a step and constant pedestrian speed during motion.

## Main experiment

The [50 ms grid](results/passage/main-50ms/metrics.csv) uses the previous 48 layouts, three initial/cruise speeds, three pedestrian speeds and 31 arrival shifts. There are 13,392 pedestrian cases and 144 distinct empty controls per policy. Of the pedestrian cases, 114 begin visible. No policy contacted a pedestrian or timed out in the pedestrian group.

| Policy | Empty completions | Empty mean (s) | Pedestrian mean (s) | Smallest sampled gap (m) |
|---|---:|---:|---:|---:|
| Brake | 90 / 144 | Incomplete | 8.185 | 1.00 |
| Go | 123 / 144 | Incomplete | 8.155 | 0.35 |
| Peek | 144 / 144 | 6.050 | 8.164 | 0.15 |
| Dual | 144 / 144 | 5.528 | 8.134 | 0.15 |
| Guarded | 144 / 144 | 5.851 | 8.164 | 0.15 |

The [matched effects](results/passage/main-50ms/effects.csv) separate the mechanisms.

- Go recovered 33 of the 54 Brake timeouts with the original stopping reserve. Peek alone recovered all 54. The full recovery cannot be attributed solely to pedestrian prediction.
- With the same variable reserve, Dual saved 0.522 s on average versus Peek on the empty grid. It finished 64 pedestrian cases sooner and tied in 13,328. Of the 64 improvements, 58 occurred at an 8 m front offset and six at 5 m. The mean saving over all pedestrian cases was 0.030 s.
- Guarded reduced the average empty time by 0.199 s versus Peek. It made no passage commitments in the main pedestrian cases.
- The [25 ms](results/passage/main-25ms/metrics.csv) and [10 ms](results/passage/main-10ms/metrics.csv) grids repeated the completion and contact counts. Dual pedestrian commitments changed from 64 to 89 and 119. Timing and exact counts depend on discretization.

## Tests of the assumptions

Each row counts pedestrian cases with any detected overlap, including contacts between samples. All additional grids use 50 ms steps.

| Grid | Cases per policy | Brake | Go | Peek | Dual | Guarded |
|---|---:|---:|---:|---:|---:|---:|
| [Offset values](results/passage/offset-50ms/metrics.csv) | 2,464 | 0 | 0 | 0 | 0 | 0 |
| [Speed stress](results/passage/stress-50ms/metrics.csv) | 5,859 | 0 | 504 | 0 | 589 | 0 |
| [Finite rectangle](results/passage/finite-50ms/metrics.csv) | 5,292 | 0 | 188 | 0 | 197 | 0 |

The offset grid varies all five scenario axes and reduces the smallest Dual gap to 0.05 m. The speed stress grid uses 2.5, 3.5 and 5 m/s against the original 2 m/s bound. Dual made contact in 38, 204 and 347 cases respectively. It reached a sampled contact in 574 cases overall. Checking the motion between frames revealed 15 more. See the replay's fourth example.

The inherited sight test treats the near front corner as an extended screen. Far-away pedestrians might be visible past the back of a real obstruction. The separate [finite-box experiment](challenge.py) intersects the sight segment with both dimensions of the rectangle. A pedestrian waits at y = 6.75 m, then starts at one of 21 launch times. The new grid uses 21 layouts, vehicle speeds of 8.5, 10.5 and 11.5 m/s and pedestrian speeds of 1.75, 2.25, 3.25 and 4.75 m/s. It checks overlap by inverting vehicle displacement, separately from the primary interval implementation. The finite grid changes several factors together. It cannot isolate the effect of the sensor model.

Guarded used a bound chosen after seeing the speed stress grid. These checks do not establish reliability outside the assumptions. The model omits perception noise, steering, variable friction, multiple pedestrians and unexpected acceleration. Real-world risk, deployment, regulatory compliance and independent validation remain unmeasured. The [NHTSA 2024 test discussion, PDF page 186](https://www.nhtsa.gov/sites/nhtsa.gov/files/2024-04/final-rule-automatic-emergency-braking-systems-light-vehicles_web-version.pdf#page=186) provides context for testing an obstructed pedestrian crossing. Its procedure and geometry differ from this experiment.

## Verify or reproduce

Run `python3 reproduce.py --full` for a fresh simulation and exact comparisons against the release. The [reproduction guide](REPRODUCE.md) covers Windows, quick checks, CI, expected output and discrepancy reports. The following commands expose the individual stages.

Use Python 3.9 or newer and the standard library from the repository root. The first two commands check the included release. The next commands regenerate data in fresh directories and rebuild the offline replay from the published records.

```sh
python3 -m unittest -v
python3 verify_study.py
python3 study.py --out runs/passage
python3 challenge.py --out runs/passage/finite-50ms
python3 passage_replay.py
```

The verifier checks file hashes, scenario keys, recomputed tables and the earlier Brake results. Compare decompressed CSV content across systems because gzip versions can differ. The optional static brief can be rebuilt with ReportLab 4.2.5 and `python3 brief.py`. Review its fixed text before using it with another release.

Every grid has a manifest, metrics and a compressed trial CSV. The first five also have paired effects. The 272,025 rows include five controllers and re-runs with smaller steps. They are deterministic policy evaluations, not independent observations or miles of driving. In the trial data, `status` and `end_s` describe sampled termination. Use `swept_contact` for contact analyses. A sampled finish can still have a between-step contact. Paired time comparisons exclude contacts and timeouts and record lost and recovered completions separately. A blank indicates an unobserved or inapplicable event. The launch schedule in the finite grid replaces the shift axis.

Project code, experiments and writing were developed with AI assistance.
