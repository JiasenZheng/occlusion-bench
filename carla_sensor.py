"""CARLA 0.9.16 ray fixture. The moving observer and target are virtual points."""
from contextlib import ExitStack


class CarlaSensor:
    def __init__(self, c, host, port):
        self.c, self.host, self.port = c, host, port
        self.rays = []
        self.cleanup = ExitStack()

    def __enter__(self):
        try:
            self.setup()
            return self
        except BaseException:
            self.cleanup.close()
            raise

    def __exit__(self, *exc):
        self.cleanup.close()

    def setup(self):
        try:
            import carla
        except ImportError as exc:
            raise SystemExit("Install carla==0.9.16 in the client environment. No geometry fallback.") from exc
        self.carla = carla
        self.client = carla.Client(self.host, self.port)
        self.client.set_timeout(15.0)
        server, client = self.client.get_server_version(), self.client.get_client_version()
        if not all(v.startswith("0.9.16") for v in (server, client)):
            raise RuntimeError(f"Expected CARLA 0.9.16, server {server}, client {client}")
        world = self.world = self.client.get_world()
        if world.get_settings().synchronous_mode:
            raise RuntimeError("Use an idle, asynchronous dedicated server")
        # Isolate the occluder high above the map. No change to traffic, map or settings.
        blueprint = world.get_blueprint_library().find("vehicle.mercedes.sprinter")
        self.z = 300.0
        transform = carla.Transform(carla.Location(z=self.z))
        van = world.spawn_actor(blueprint, transform)
        self.cleanup.callback(van.destroy)
        van.set_simulate_physics(False)
        b = van.bounding_box
        # Match the nearest side and front edge of the rectangular bus proxy.
        transform.location = carla.Location(
            x=self.c["bus_front_m"] - b.extent.x - b.location.x,
            y=self.c["bus_near_m"] + b.extent.y - b.location.y,
            z=self.z)
        van.set_transform(transform)
        world.wait_for_tick(10.0)
        world.wait_for_tick(10.0)
        if van.get_location().distance(transform.location) > 0.05:
            raise RuntimeError("Occluder placement failed")
        self.height = self.z + b.location.z
        self.info = dict(backend="carla", server=server, client=client, map=world.get_map().name,
                         occluder=blueprint.id, ray_height_m=self.height,
                         box_half_extents_m=[b.extent.x, b.extent.y, b.extent.z],
                         actor_origin_m=[transform.location.x, transform.location.y, self.z])
        self.xmin = self.c["bus_front_m"] - 2 * b.extent.x
        self.ymax = self.c["bus_near_m"] + 2 * b.extent.y
        if not self.blocked(self.c["start_m"], self.c["pedestrian_start_m"]):
            raise RuntimeError("CARLA did not resolve the occluder. No valid trial.")
        if self.blocked(self.c["start_m"], 0) or self.blocked(-1, self.c["curb_m"]):
            raise RuntimeError("Unobstructed calibration ray failed")

    def blocked(self, x, y):
        # A single stationary actor. No frame stepping or image sensor is needed.
        if abs(x) + abs(y) < 1e-6:
            return False
        start = self.carla.Location(x=x, y=0, z=self.height)
        end = self.carla.Location(x=0, y=y, z=self.height)
        hits = self.world.cast_ray(start, end)
        for hit in hits:
            p = hit.location
            if not (self.xmin - 0.2 <= p.x <= self.c["bus_front_m"] + 0.2
                    and self.c["bus_near_m"] - 0.2 <= p.y <= self.ymax + 0.2):
                raise RuntimeError("Ray hit geometry outside fixture")
        self.rays.append(dict(ray=len(self.rays), front_m=x, target_y_m=y, hits=len(hits),
                              first_x_m=hits[0].location.x if hits else None,
                              first_y_m=hits[0].location.y if hits else None))
        return bool(hits)
