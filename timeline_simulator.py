"""
User Experience Timeline Simulator — mocks replication lag and profile reads.
Used by CI; no real database required.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable
from unittest.mock import patch

from db_router import REPLICATION_LAG_SECONDS, primary_db, read_replicas, MockRequest


@dataclass
class FlowStep:
    offset_seconds: float
    method: str
    session: dict
    routed_to: str
    data_shown: str
    fresh: bool


@dataclass
class FlowResult:
    steps: list[FlowStep]
    success: bool
    report: str


def _read_avatar(
    *,
    routed_to: str,
    last_write_at: float,
    now: float,
    avatar_after_write: str,
) -> tuple[str, bool]:
    """Return (data_shown, is_fresh). Replicas lag behind primary by REPLICATION_LAG_SECONDS."""
    if routed_to == primary_db:
        if last_write_at > 0:
            return avatar_after_write, True
        return "Old Avatar", True

    # Read replica
    if last_write_at > 0 and (now - last_write_at) < REPLICATION_LAG_SECONDS:
        return "Old Avatar", False
    if last_write_at > 0:
        return avatar_after_write, True
    return "Old Avatar", True


def simulate_user_flow(
    get_db_connection: Callable[[MockRequest], str],
    *,
    base_time: float | None = None,
    user_name: str = "Alice",
) -> FlowResult:
    """Simulate profile save + refresh with replication lag."""
    t0 = base_time if base_time is not None else time.time()
    session: dict = {"user_id": user_name, "last_write_timestamp": 0}
    avatar_after_write = "New Avatar"
    steps: list[FlowStep] = []

    def at_offset(offset: float) -> float:
        return t0 + offset

    def run_step(offset: float, method: str) -> None:
        now = at_offset(offset)
        req = MockRequest(method, session)
        with patch("db_router.time.time", return_value=now):
            routed = get_db_connection(req)
        if method in ("POST", "PUT", "DELETE"):
            session["last_write_timestamp"] = now
        data, fresh = _read_avatar(
            routed_to=routed,
            last_write_at=session.get("last_write_timestamp", 0),
            now=now,
            avatar_after_write=avatar_after_write,
        )
        steps.append(
            FlowStep(
                offset_seconds=offset,
                method=method,
                session=dict(session),
                routed_to=routed,
                data_shown=data,
                fresh=fresh,
            ),
        )

    run_step(0.0, "GET")
    run_step(1.0, "POST")
    run_step(2.0, "GET")
    run_step(5.0, "GET")

    refresh_step = steps[2]
    success = refresh_step.fresh and refresh_step.data_shown == avatar_after_write
    late_read = steps[3]
    if late_read.routed_to not in read_replicas:
        success = False
    if not late_read.fresh or late_read.data_shown != avatar_after_write:
        success = False

    report_lines = [f'🔍 Simulating User Flow: "{user_name}"', ""]
    for step in steps:
        label = {
            "GET": "GET /profile",
            "POST": "POST /profile (Updates Avatar)",
            "PUT": "PUT /profile",
            "DELETE": "DELETE /profile",
        }.get(step.method, step.method)
        if step.offset_seconds == 0.0 and step.method == "GET":
            label += " (No recent writes)"
        elif step.offset_seconds == 2.0 and step.method == "GET":
            label += " (Immediate Refresh)"
        elif step.offset_seconds == 5.0 and step.method == "GET":
            label += " (Refresh after lag window)"

        status = "✅" if step.fresh else "❌ (STALE! Replica hasn't caught up yet)"
        if step.method in ("POST", "PUT", "DELETE"):
            status = "Saved! Sets session.last_write_timestamp = now"

        report_lines.append(f"[T+{int(step.offset_seconds)}s] {label}")
        report_lines.append(f"       -> Routed to: {step.routed_to}")
        if step.method == "GET":
            report_lines.append(f"       -> Data shown: \"{step.data_shown}\" {status}")
        else:
            report_lines.append(f"       -> Action: {status}")
        report_lines.append("")

    if success:
        report_lines.append("✅ USER EXPERIENCE SAVED:")
        report_lines.append("Alice sees her new avatar immediately.")
        report_lines.append("Read replicas are still utilized for older, settled reads.")
    else:
        report_lines.append("❌ USER EXPERIENCE FAILED:")
        report_lines.append("Alice sees stale data immediately after saving.")
        report_lines.append("She thinks the app is broken and submits a support ticket.")

    return FlowResult(steps=steps, success=success, report="\n".join(report_lines))
