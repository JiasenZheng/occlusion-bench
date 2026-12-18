"""Paired crossing controllers and continuous interval contact checks."""
from functools import lru_cache
from math import isclose

from ablation import BRAKE_ONLY
from pilot import Geometry, advance, clearance, decide, predict

POLICIES = ("brake", "go", "peek", "dual", "guarded")
HEADROOM = 0.10


def reserve(policy, c):
    """Leave room to reach the edge while staying short of the crossing."""
    margin = BRAKE_ONLY["margin_m"]
    if policy in ("peek", "dual", "guarded"):
        available = -c["bus_front_m"] - c["person_half_size_m"] - HEADROOM
        if available <= 0:
            raise ValueError("No positive stopping reserve in this layout")
        return min(margin, available)
    return margin


def go_slack(x, v, pending, c, bound):
    """Positive slack certifies rear clearance under a sustained cruise request."""
    edge = c["bus_front_m"]
    boundary = c["bus_near_m"] / (1 - edge / x)
    entry = (boundary - c["half_width_m"] - c["person_half_size_m"]) / bound
    threshold = c["length_m"] + c["person_half_size_m"] + BRAKE_ONLY["margin_m"]
    dt = c["step_s"]
    n = 0
    while x < threshold:
        if n * dt >= entry:
            return None
        cmd = pending[n] if n < len(pending) else c["speed_mps"]
        x, v = advance(x, v, cmd, c)
        n += 1
    return entry - n * dt


def controller(policy, c):
    """The closure uses ego, map and dynamics only. No pedestrian trajectory inputs."""
    if policy not in POLICIES:
        raise ValueError(policy)
    settings = dict(BRAKE_ONLY, margin_m=reserve(policy, c))

    @lru_cache(maxsize=4096)
    def hidden(x, v, pending):
        if policy in ("go", "dual", "guarded") and x < c["bus_front_m"]:
            bound = 5.0 if policy == "guarded" else BRAKE_ONLY["max_walk_mps"]
            slack = go_slack(x, v, pending, c, bound)
            if slack is not None and slack > 1e-9:
                return c["speed_mps"], slack
        return predict(x, v, pending, None, c, settings), None

    def action(x, v, pending, obs, committed):
        if committed:
            return c["speed_mps"], None
        if obs is not None:
            return decide("react", False, obs, c), None
        return hidden(x, v, pending)
    return action


def swept(x, v, new_v, y, walk, c):
    """Intersect the lateral overlap interval with monotone longitudinal motion."""
    dt = c["step_s"]
    pad = c["person_half_size_m"]
    width = c["half_width_m"] + pad
    start = max(0., (y - width) / walk)
    end = min(dt, (y + width) / walk)
    if end < start:
        return False

    def front(t):
        return x + v*t + (new_v - v)*t*t/(2*dt)
    return front(end) >= -pad and front(start) <= c["length_m"] + pad


def simulate(c, action, walk=None, shift=None, control=None, trace=False):
    dt = c["step_s"]
    lag = round(c["reaction_s"] / dt)
    if not isclose(lag * dt, c["reaction_s"]):
        raise ValueError("Invalid delay")
    x, v = c["start_m"], c["speed_mps"]
    pending = (v,) * lag
    sensor = Geometry(c)
    first = commit = slack = closest = None
    limit = round(c["timeout_s"] / dt)
    history, log = [], []
    interval_hit = False
    for i in range(limit + 1):
        t = i * dt
        y = None if shift is None else c["pedestrian_start_m"] - walk * (t - shift)
        obs = y if y is not None and not sensor.blocked(x, y) else None
        if obs is not None and first is None:
            first = t
        gap = clearance(x, y, c)
        if gap is not None and (closest is None or gap < closest):
            closest = gap
        cmd, new_slack = action(x, v, pending, obs, commit is not None)
        if new_slack is not None:
            commit, slack = t, new_slack
        queue = pending + (cmd,)
        applied, pending = queue[0], queue[1:]
        if shift is None:
            history.append((x, v, cmd, applied))
        elif first is None and control is not None and (
                i >= len(control) or control[i] != (x, v, cmd, applied)):
            raise AssertionError("Unseen input changed the control history")
        if trace:
            log.append([round(t, 6), round(x, 6), round(v, 6),
                        None if y is None else round(y, 6), int(obs is not None),
                        cmd, applied, int(commit is not None)])
        if gap == 0 or x >= c["finish_m"] or i == limit:
            status = "contact" if gap == 0 else "complete" if x >= c["finish_m"] else "timeout"
            break
        nx, nv = advance(x, v, applied, c)
        if y is not None and swept(x, v, nv, y, walk, c):
            interval_hit = True
        x, v = nx, nv

    def number(value):
        return None if value is None else round(value, 6)

    return dict(status=status, end_s=number(t), min_gap_m=number(closest),
                first_seen_s=number(first), commit_s=number(commit), slack_s=number(slack),
                swept_contact=int(interval_hit or status == "contact")), history, log
