# CareerWave Database Schema and Integrity Audit

**Engine:** SQLite (`WAL` journal mode, `PRAGMA foreign_keys=ON` per connection)  
**Verified via:** `scripts/audit_backend.py` against `database.py:init_db()`

---

## 1. Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o| profiles : "has (CASCADE)"
    users ||--o{ counselor_history : "has (CASCADE)"
    users ||--o{ recommendation_feedback : "submits (SET NULL)"
    users {
        INTEGER id PK
        TEXT email UK
        TEXT password
        TEXT session_token UK
        TEXT session_expires_at
        TEXT reset_token
        TEXT reset_token_expiry
        INTEGER is_admin
        TEXT created_at
    }
    profiles {
        INTEGER id PK
        INTEGER user_id UK,FK
        TEXT full_name
        REAL marks_10th
        REAL marks_12th
        TEXT last_career
        TEXT updated_at
    }
    counselor_history {
        INTEGER id PK
        INTEGER user_id FK
        TEXT role
        TEXT content
        TEXT created_at
    }
    recommendation_feedback {
        INTEGER id PK
        INTEGER user_id FK
        TEXT category
        TEXT career
        INTEGER rating
        TEXT feature_snapshot
        TEXT created_at
    }
    otp_codes {
        INTEGER id PK
        TEXT email
        TEXT otp_hash
        TEXT expires_at
        TEXT created_at
    }
    failed_logins {
        TEXT email PK
        INTEGER attempts
        TEXT locked_until
    }
    guardrail_events {
        INTEGER id PK
        INTEGER user_id
        TEXT category
        TEXT raw_prediction
        TEXT overridden_prediction
        TEXT reason
        TEXT created_at
    }
    dashboard_snapshots {
        TEXT snapshot_key PK
        TEXT snapshot_json
        TEXT created_at
    }
```

---

## 2. Integrity & Concurrency Findings
- **Parameterized Queries:** Database queries use `?` placeholders (no string-interpolated SQL injection in `database.py` CRUD).
- **Connection Lifecycle & Locking:** `get_db()` opens a new `sqlite3.connect(str(DB_PATH))` per call without `timeout=` (default 5s) and several helpers lack `try/finally: conn.close()` on error.
- **Missing Indexes & Legacy Columns:** `counselor_history(user_id)`, `recommendation_feedback(user_id)`, `otp_codes(email)`, and `guardrail_events(created_at)` lack explicit indexes; `users` retains legacy `reset_token`/`reset_token_expiry` columns.
- **Render Free-Tier Persistence Risk:** Default `careerwave.db` on ephemeral container filesystem is lost on redeploy unless mounted on persistent storage or migrated to managed PostgreSQL (Phase 5).
