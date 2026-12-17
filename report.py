"""Offline report with full server-side or analytic sight-line history."""
import json
from pathlib import Path


def render(out, info, config, summary, logs):
    template = Path(__file__).with_name("template.html").read_text(encoding="utf-8")
    fields = ("t_s", "front_m", "speed_mps", "person_y_m", "curb_blocked", "visible")
    track = {k: [[r[f] for f in fields] for r in rows] for k, rows in logs.items()}
    payload = json.dumps([info, config, summary, track], separators=(",", ":")).replace("<", "\\u003c")
    (out / "report.html").write_text(template.replace("__PAYLOAD__", payload), encoding="utf-8")
