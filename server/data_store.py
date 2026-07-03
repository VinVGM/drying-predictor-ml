"""
data_store.py
-------------
SQLite-backed persistence for MQTT sensor readings.

All completed drying sessions are stored here so the retrainer can use them
to improve models over time without needing manual CSV management.

Schema
------
readings
    session_id   TEXT
    elapsed_min  REAL
    wetness      REAL
    temperature  REAL
    humidity     REAL
    state        TEXT   ('WET' | 'DRY')
    device_id    TEXT
    fabric_type  TEXT   ('handkerchief' | 'tshirt')
    recorded_at  TEXT   (ISO 8601 UTC)
"""

import sqlite3
import threading
import sys
import os
from datetime import datetime, timezone

import pandas as pd

_REPO_ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, _REPO_ROOT)
from preprocess import _engineer_features

from config import SQLITE_PATH, MIN_SESSION_DURATION_MIN

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS readings (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id   TEXT    NOT NULL,
    elapsed_min  REAL    NOT NULL,
    wetness      REAL,
    temperature  REAL,
    humidity     REAL,
    state        TEXT,
    device_id    TEXT,
    fabric_type  TEXT,
    recorded_at  TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_readings_session ON readings (session_id);
"""


class DataStore:
    """
    Thread-safe SQLite store for drying session readings.

    One connection per thread is used via threading.local to avoid sharing
    sqlite3 connections across threads (sqlite3 connections are not thread-safe
    when used concurrently).
    """

    def __init__(self, db_path: str = SQLITE_PATH):
        self._db_path = db_path
        self._local = threading.local()
        self._init_lock = threading.Lock()
        self._ensure_schema()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _conn(self) -> sqlite3.Connection:
        """Return a per-thread SQLite connection, creating it if needed."""
        if not hasattr(self._local, "conn") or self._local.conn is None:
            conn = sqlite3.connect(self._db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            self._local.conn = conn
        return self._local.conn

    def _ensure_schema(self):
        with self._init_lock:
            conn = sqlite3.connect(self._db_path)
            conn.executescript(_CREATE_TABLE)
            conn.commit()
            conn.close()

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------

    def insert_reading(self, session_id: str, fabric_type: str, msg: dict):
        """
        Persist one MQTT reading.

        Parameters
        ----------
        session_id  : normalised session id string
        fabric_type : 'handkerchief' | 'tshirt'
        msg         : raw MQTT message dict
        """
        conn = self._conn()
        conn.execute(
            """
            INSERT INTO readings
                (session_id, elapsed_min, wetness, temperature, humidity,
                 state, device_id, fabric_type, recorded_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                msg.get("elapsed_min"),
                msg.get("wetness"),
                msg.get("temperature"),
                msg.get("humidity"),
                str(msg.get("state", "")).upper(),
                msg.get("device_id", ""),
                fabric_type,
                datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            ),
        )
        conn.commit()

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    def get_session_summary(self, session_id: str) -> dict:
        """
        Return basic statistics for a stored session.

        Returns a dict with keys:
            row_count, has_dry, duration_min, fabric_type
        """
        conn = self._conn()
        rows = conn.execute(
            """
            SELECT COUNT(*) AS row_count,
                   SUM(CASE WHEN state = 'DRY' THEN 1 ELSE 0 END) AS dry_count,
                   MAX(elapsed_min) - MIN(elapsed_min) AS duration_min,
                   fabric_type
            FROM readings
            WHERE session_id = ?
            GROUP BY session_id
            """,
            (session_id,),
        ).fetchone()

        if rows is None:
            return {"row_count": 0, "has_dry": False, "duration_min": 0.0, "fabric_type": None}

        return {
            "row_count": rows["row_count"],
            "has_dry": (rows["dry_count"] or 0) > 0,
            "duration_min": rows["duration_min"] or 0.0,
            "fabric_type": rows["fabric_type"],
        }

    def is_valid_for_training(self, session_id: str) -> bool:
        """
        Return True if the session meets the minimum quality bar for retraining:
        - fabric_type is set (not None/empty)
        - duration >= MIN_SESSION_DURATION_MIN
        - contains at least one DRY reading (session completed)
        - at least 30 rows (enough for rolling windows)
        """
        s = self.get_session_summary(session_id)
        if not s["fabric_type"]:
            return False
        if not s["has_dry"]:
            return False
        if s["duration_min"] < MIN_SESSION_DURATION_MIN:
            return False
        if s["row_count"] < 30:
            return False
        return True

    def get_all_complete_sessions(self) -> dict[str, pd.DataFrame]:
        """
        Return all sessions that pass the training quality bar, as a dict of
        session_id -> preprocessed DataFrame (with engineered features).

        This mirrors the format returned by preprocess.load_sessions().
        """
        conn = self._conn()
        # Fetch all session_ids that qualify
        valid_ids_rows = conn.execute(
            """
            SELECT session_id
            FROM readings
            GROUP BY session_id
            HAVING
                SUM(CASE WHEN state = 'DRY' THEN 1 ELSE 0 END) > 0
                AND (MAX(elapsed_min) - MIN(elapsed_min)) >= ?
                AND COUNT(*) >= 30
                AND fabric_type IS NOT NULL
                AND fabric_type != ''
            """,
            (MIN_SESSION_DURATION_MIN,),
        ).fetchall()

        if not valid_ids_rows:
            return {}

        valid_ids = [r["session_id"] for r in valid_ids_rows]
        placeholders = ",".join("?" * len(valid_ids))
        raw = pd.read_sql_query(
            f"SELECT * FROM readings WHERE session_id IN ({placeholders}) ORDER BY session_id, elapsed_min",
            conn,
            params=valid_ids,
        )

        result = {}
        for sid, group in raw.groupby("session_id"):
            df = group.sort_values("elapsed_min").copy().reset_index(drop=True)
            df["elapsed_min"] = pd.to_numeric(df["elapsed_min"], errors="coerce")
            df["wetness"] = pd.to_numeric(df["wetness"], errors="coerce")
            df["temperature"] = pd.to_numeric(df["temperature"], errors="coerce")
            df["humidity"] = pd.to_numeric(df["humidity"], errors="coerce")
            df["state"] = df["state"].astype(str).str.upper()
            df = _engineer_features(df)
            result[str(sid)] = df

        return result

    def count_complete_sessions(self) -> int:
        """Return total number of training-quality sessions stored."""
        conn = self._conn()
        row = conn.execute(
            """
            SELECT COUNT(DISTINCT session_id) AS n
            FROM readings
            GROUP BY session_id
            HAVING
                SUM(CASE WHEN state = 'DRY' THEN 1 ELSE 0 END) > 0
                AND (MAX(elapsed_min) - MIN(elapsed_min)) >= ?
                AND COUNT(*) >= 30
                AND fabric_type IS NOT NULL
                AND fabric_type != ''
            """,
            (MIN_SESSION_DURATION_MIN,),
        ).fetchone()
        # The above query returns one row per qualifying session — count the rows
        # by doing a second query
        n = conn.execute(
            """
            SELECT COUNT(*) AS n FROM (
                SELECT session_id
                FROM readings
                GROUP BY session_id
                HAVING
                    SUM(CASE WHEN state = 'DRY' THEN 1 ELSE 0 END) > 0
                    AND (MAX(elapsed_min) - MIN(elapsed_min)) >= ?
                    AND COUNT(*) >= 30
                    AND fabric_type IS NOT NULL
                    AND fabric_type != ''
            )
            """,
            (MIN_SESSION_DURATION_MIN,),
        ).fetchone()
        return n["n"] if n else 0
