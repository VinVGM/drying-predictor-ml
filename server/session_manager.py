"""
session_manager.py
------------------
Thread-safe session buffer.

Accumulates MQTT readings for the current session and triggers a prediction
after every new reading (once MIN_READINGS_FOR_PREDICTION is reached).

When a new session_id is detected (= previous session ended), the completed
session is persisted to the DataStore and, if it meets quality criteria,
a background retrain is triggered via the Retrainer.
"""

import threading
from datetime import datetime, timezone

from config import DEFAULT_FABRIC, MIN_READINGS_FOR_PREDICTION


class SessionManager:
    """
    Holds the current drying session state.

    Expected MQTT message format (JSON fields after parsing):
        session_id    : str
        elapsed_min   : int | float
        wetness       : int | float
        temperature   : float
        humidity      : float
        state         : "WET" | "DRY"
        (any extra fields are kept but ignored by the predictor)
    """

    def __init__(self, predictor, data_store=None, retrainer=None):
        """
        Parameters
        ----------
        predictor   : Predictor instance (must already have .load() called)
        data_store  : DataStore instance, or None to disable persistence
        retrainer   : Retrainer instance, or None to disable auto-retraining
        """
        self._predictor = predictor
        self._data_store = data_store
        self._retrainer = retrainer
        self._lock = threading.Lock()

        self._session_id: str | None = None
        self._fabric_type: str = DEFAULT_FABRIC
        self._readings: list[dict] = []
        self._last_prediction: dict | None = None
        self._last_updated: datetime | None = None

    # ------------------------------------------------------------------
    # Public API — called from MQTT callback (background thread)
    # ------------------------------------------------------------------

    def handle_reading(self, msg: dict):
        """
        Process one incoming MQTT message.

        If the session_id changes, the buffer is cleared and a new session
        begins (fabric type is preserved unless reset via set_fabric_type).
        When a session boundary is detected, the completed session is
        persisted and a background retrain may be triggered.
        """
        incoming_sid = str(msg.get("session_id", ""))
        completed_sid = None

        with self._lock:
            if incoming_sid and incoming_sid != self._session_id:
                # Session boundary: capture previous session id for post-lock handling
                completed_sid = self._session_id
                self._session_id = incoming_sid
                self._readings = []
                self._last_prediction = None

            current_sid = self._session_id
            current_fabric = self._fabric_type
            self._readings.append(msg)

            if len(self._readings) >= MIN_READINGS_FOR_PREDICTION:
                prediction = self._predictor.predict(self._readings, self._fabric_type)
                self._last_prediction = prediction
                self._last_updated = datetime.now(timezone.utc)

        # Persist reading outside the lock (I/O should not block predictions)
        if self._data_store and current_sid:
            try:
                self._data_store.insert_reading(current_sid, current_fabric, msg)
            except Exception:
                pass  # never let storage errors affect live predictions

        # Trigger retrain for the session that just ended
        if completed_sid and self._retrainer:
            self._retrainer.trigger(completed_sid)

    # ------------------------------------------------------------------
    # Public API — called from FastAPI endpoints (main thread)
    # ------------------------------------------------------------------

    def set_fabric_type(self, fabric_type: str):
        """Set the fabric type for the current (or upcoming) session."""
        with self._lock:
            self._fabric_type = fabric_type

    def reset_session(self):
        """Force-clear the session buffer (e.g. for testing)."""
        with self._lock:
            self._session_id = None
            self._readings = []
            self._last_prediction = None
            self._last_updated = None

    def get_prediction(self) -> dict | None:
        with self._lock:
            return dict(self._last_prediction) if self._last_prediction else None

    def get_current_session(self) -> dict:
        """Return session metadata and the last 10 readings."""
        with self._lock:
            latest = self._readings[-10:] if self._readings else []
            # Find current state from latest reading
            current_state = None
            current_wetness = None
            if self._readings:
                last = self._readings[-1]
                current_state   = last.get("state")
                current_wetness = last.get("wetness")
            return {
                "session_id":      self._session_id,
                "fabric_type":     self._fabric_type,
                "readings_count":  len(self._readings),
                "current_state":   current_state,
                "current_wetness": current_wetness,
                "latest_readings": latest,
            }

    def get_status(self) -> dict:
        with self._lock:
            return {
                "session_id":     self._session_id,
                "readings_count": len(self._readings),
                "last_updated":   (
                    self._last_updated.strftime("%Y-%m-%dT%H:%M:%SZ")
                    if self._last_updated else None
                ),
            }
