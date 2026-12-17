# Optional CARLA visibility fixture

**Unverified on a live server.** No CARLA data is bundled. This is a minimal server-side visibility experiment using a stationary vehicle mesh. It is not a full CARLA driving scenario. There is no RGB camera, pedestrian actor, dynamic vehicle, Traffic Manager or physics-based impact sensor.

## Setup

Use a dedicated, idle, asynchronous CARLA 0.9.16 server on a supported machine. The official [quick start](https://carla.readthedocs.io/en/0.9.16/start_quickstart/) covers Ubuntu and Windows. Keep the server local or on a trusted private network. The adapter spawns a temporary van, disables physics on that actor and requests its removal on exit. It never replaces the map or changes the server settings.

Example for Ubuntu with the matching package and Python 3.10. Start the server from the extracted simulator folder.

```sh
./CarlaUE4.sh -RenderOffScreen
```

In a second terminal, from this repository, use a supported Python client with a matching wheel.

```sh
python3.10 -m venv .venv
. .venv/bin/activate
python -m pip install carla==0.9.16
python pilot.py --backend carla --dedicated-server --out runs/carla-01
```

The default host is 127.0.0.1 and port is 2000. Stop the disposable server after the run. If the process is forcibly terminated, restart the disposable server before repeating it.

## What changes

The adapter places a [Mercedes Sprinter](https://carla.readthedocs.io/en/0.9.16/bp_library/) above the map at a fixed altitude to isolate the mesh. The nearest side and front of the vehicle bounding box line up with the near side and front of the 2D proxy. The van has different dimensions and collision geometry. The replay depicts its bounding box. A virtual observer moves in the horizontal plane through the box center. At each virtual step, [World.cast_ray](https://carla.readthedocs.io/en/0.9.16/python_api/#carla.World) queries the line to the curb and, where present, to the pedestrian center. Virtual time is independent of server tick time.

The first three rays test a blocked target and two unobstructed lines. The runner rejects failed checks and hits outside the fixture. Inspect the recorded mesh dimensions, server and client versions, raw rays in `rays.csv`, and initial paired samples before interpreting an output. If the server cannot resolve the mesh, the run fails. It never substitutes a geometry result.

## Review

Repeat into a fresh directory. Compare the two CARLA summaries for reproducibility. Compare first visibility and curb opening to the 2D run separately. A change in visibility could come from the van shape or ray collision mesh. No conclusion about a predictive model follows from that difference. A full end-to-end driving study would require a road scene, synchronized actors and sensor evaluation.
