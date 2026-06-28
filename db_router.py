"""
The Read-Your-Writes Illusion — fix DB routing so users see their own writes.

Edit get_db_connection() only. Do not modify mock infrastructure below.
"""

import random
import time

# ── Mock infrastructure (DO NOT MODIFY) ──────────────────────────────────────

primary_db = "Primary_DB"
read_replicas = ["Replica_1", "Replica_2", "Replica_3"]
REPLICATION_LAG_SECONDS = 2.0


class MockRequest:
    def __init__(self, method: str, session: dict):
        self.method = method
        self.session = session  # includes user_id, last_write_timestamp


# ── YOUR FIX ─────────────────────────────────────────────────────────────────


def get_db_connection(request: MockRequest) -> str:
    """
    Routes the request to the appropriate database based on the HTTP method.
    """
    if request.method in ["POST", "PUT", "DELETE"]:
        return primary_db

    # 🚨 BUG: Blindly routes all GETs to replicas!
    # Ignores the fact that the user might have JUST written data.
    return random.choice(read_replicas)
