# Challenge: The Read-Your-Writes Illusion

Welcome to your GetIn Club Sandbox!

## BUG REPORT — `INTERMITTENT_DATA_LOSS`

**QA Team:** ~20% of the time, users update profile settings, refresh immediately, and see **old** data. Logs confirm `POST /settings` succeeded.

**The mystery:** Writes hit the primary. Reads go to replicas. Replication lag is **2 seconds**.

---

## The architecture

| Component | Role |
|-----------|------|
| **Primary DB** | All `POST` / `PUT` / `DELETE` writes |
| **3 Read Replicas** | Scale `GET` traffic |
| **Replication lag** | 2 seconds primary → replicas |

---

## The trap

```python
def get_db_connection(request):
    if request.method in ['POST', 'PUT', 'DELETE']:
        return primary_db
    return random.choice(read_replicas)  # 🚨 ignores recent writes!
```

User saves at T+1s, refreshes at T+2s → replica still has old data → **stale read**.

---

## Your task

Edit **`get_db_connection()`** in `db_router.py`:

1. Keep routing **all writes** to `primary_db`.
2. For **GET** requests, check `session['last_write_timestamp']`.
3. If the user wrote within the last **`REPLICATION_LAG_SECONDS`** (2s), route to **`primary_db`**.
4. Otherwise route to a **read replica** (preserve scale).

**Hint:**

```python
if request.method == "GET":
    last_write = request.session.get("last_write_timestamp", 0)
    if last_write and (time.time() - last_write) < REPLICATION_LAG_SECONDS:
        return primary_db
```

Do **not** modify `MockRequest`, `primary_db`, `read_replicas`, or `REPLICATION_LAG_SECONDS`.

---

## Expected timeline (after fix)

```text
[T+2s] GET /profile (Immediate Refresh)
       -> Routed to: Primary_DB ✅
       -> Data shown: "New Avatar" ✅

[T+5s] GET /profile (Refresh after lag window)
       -> Routed to: Replica_2 ✅
       -> Data shown: "New Avatar" ✅

✅ USER EXPERIENCE SAVED
```

---

## Local setup

```bash
pip install -r requirements.txt
pytest -v
```

---

## Workflow

1. Fix `get_db_connection()` in `db_router.py`.
2. Run `pytest -v`.
3. Commit, push, open a PR against `main`.

## Push as GitHub template

Repo name: **`template-python-read-your-writes`**

Enable **Settings → Template repository** after pushing to your org.

---

## Book vs Prod

| Book | Prod |
|------|------|
| Read replicas scale reads instantly | Replication lag — route recent readers to primary temporarily |

## Want the full sprint?

Step up to **Distributed Systems & Data Consistency** — quorum writes, multi-region conflict resolution, and primary failover.
