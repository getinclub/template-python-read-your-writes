"""CI grader — validates Read-Your-Writes routing in db_router.py."""

import time

import pytest

from db_router import MockRequest, get_db_connection, primary_db, read_replicas
from timeline_simulator import simulate_user_flow


def test_fresh_session_get_routes_to_replica():
    session = {"user_id": 1, "last_write_timestamp": 0}
    req = MockRequest("GET", session)
    db = get_db_connection(req)
    assert db in read_replicas, (
        "Fresh session GET should route to a read replica to preserve scale."
    )


def test_old_write_get_routes_to_replica():
    current_time = time.time()
    session = {"user_id": 2, "last_write_timestamp": current_time - 5}
    req = MockRequest("GET", session)
    db = get_db_connection(req)
    assert db in read_replicas, (
        "GET request 5 seconds after a write should route to a read replica "
        "(replication lag has passed)."
    )


def test_recent_write_get_routes_to_primary():
    current_time = time.time()
    session = {"user_id": 3, "last_write_timestamp": current_time - 1}
    req = MockRequest("GET", session)
    db = get_db_connection(req)
    assert db == primary_db, (
        "GET request within 2 seconds of a write MUST route to the primary DB "
        "to avoid stale data!"
    )


def test_post_always_routes_to_primary():
    session = {"user_id": 1, "last_write_timestamp": 0}
    req = MockRequest("POST", session)
    db = get_db_connection(req)
    assert db == primary_db, (
        "All write operations (POST) must always route to the primary DB."
    )


def test_put_and_delete_route_to_primary():
    session = {"user_id": 1, "last_write_timestamp": 0}
    assert get_db_connection(MockRequest("PUT", session)) == primary_db
    assert get_db_connection(MockRequest("DELETE", session)) == primary_db


def test_write_at_lag_boundary_routes_to_replica():
    """Exactly at REPLICATION_LAG_SECONDS, replica should be safe."""
    current_time = time.time()
    session = {"user_id": 4, "last_write_timestamp": current_time - 2.0}
    req = MockRequest("GET", session)
    db = get_db_connection(req)
    assert db in read_replicas, (
        "GET at or beyond the replication lag window should use read replicas again."
    )


def test_timeline_simulation_passes():
    result = simulate_user_flow(get_db_connection, base_time=1_700_000_000.0)
    assert result.success, f"Timeline simulation failed.\n\n{result.report}"


def test_timeline_report_on_pass():
    result = simulate_user_flow(get_db_connection, base_time=1_700_000_000.0)
    assert "✅ USER EXPERIENCE SAVED" in result.report
    assert "❌ (STALE!" not in result.report
