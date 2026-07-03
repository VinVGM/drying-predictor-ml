"""
predictor.py
------------
Loads the three saved .joblib models at startup and exposes a single
predict() method that runs both ML tasks on a live session DataFrame.
"""

import os
import sys
import threading
import joblib
import pandas as pd
from datetime import datetime, timezone

# Allow importing from repo root (preprocess, model_total_time, model_remaining_time)
_REPO_ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, _REPO_ROOT)

from preprocess import _engineer_features
from model_total_time import predict_from_early_data
from model_remaining_time import predict_remaining_time

from config import WINDOW_MIN, MIN_READINGS_FOR_PREDICTION

_MODELS_DIR = os.path.join(os.path.dirname(__file__), "models")


class Predictor:
    """
    Loads Gradient Boosting (HK + TS) and Ridge fallback from server/models/.
    Call predict() on every new reading to get up-to-date predictions.
    """

    def __init__(self):
        self._task1_models = {}   # fabric -> fitted Pipeline
        self._fallback = None
        self._loaded = False
        self._lock = threading.Lock()

    def load(self):
        """Load all three .joblib model files. Call once at server startup."""
        hk_path = os.path.join(_MODELS_DIR, "model_handkerchief.joblib")
        ts_path  = os.path.join(_MODELS_DIR, "model_tshirt.joblib")
        fb_path  = os.path.join(_MODELS_DIR, "fallback_model.joblib")

        for path in (hk_path, ts_path, fb_path):
            if not os.path.exists(path):
                raise FileNotFoundError(
                    f"Model file not found: {path}\n"
                    "Run python train_and_save.py from the repo root first."
                )

        self._task1_models = {
            "handkerchief": joblib.load(hk_path),
            "tshirt":        joblib.load(ts_path),
        }
        self._fallback = joblib.load(fb_path)
        self._loaded = True

    def reload(self):
        """
        Hot-swap models after retraining.  Thread-safe: predictions in
        progress will finish with the old models; subsequent calls use the new ones.
        """
        hk_path = os.path.join(_MODELS_DIR, "model_handkerchief.joblib")
        ts_path  = os.path.join(_MODELS_DIR, "model_tshirt.joblib")
        fb_path  = os.path.join(_MODELS_DIR, "fallback_model.joblib")

        new_task1 = {
            "handkerchief": joblib.load(hk_path),
            "tshirt":        joblib.load(ts_path),
        }
        new_fallback = joblib.load(fb_path)

        with self._lock:
            self._task1_models = new_task1
            self._fallback = new_fallback

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def predict(self, readings: list[dict], fabric_type: str) -> dict:
        """
        Run Task 1 and Task 2 on the current session buffer.

        Parameters
        ----------
        readings    : list of dicts, each row from the MQTT message
                      (must have: elapsed_min, wetness, temperature, humidity, state)
        fabric_type : "handkerchief" | "tshirt"

        Returns
        -------
        dict with keys:
            remaining_min   : float | None  — Task 2 estimate
            total_min       : float | None  — Task 1 estimate (after WINDOW_MIN readings)
            std_min         : float | None  — GP std dev (None for non-GP models)
            method          : str           — Task 2 method used
            predicted_at    : str           — ISO 8601 UTC timestamp
            elapsed_min     : int           — latest elapsed_min in buffer
        """
        if not self._loaded:
            raise RuntimeError("Models not loaded. Call predictor.load() first.")

        if len(readings) < MIN_READINGS_FOR_PREDICTION:
            return {
                "remaining_min": None,
                "total_min": None,
                "std_min": None,
                "method": "insufficient_data",
                "predicted_at": _utcnow(),
                "elapsed_min": readings[-1].get("elapsed_min") if readings else 0,
            }

        # Build DataFrame from buffer and engineer features
        df = pd.DataFrame(readings)
        df["elapsed_min"]  = pd.to_numeric(df["elapsed_min"],  errors="coerce")
        df["wetness"]      = pd.to_numeric(df["wetness"],       errors="coerce")
        df["temperature"]  = pd.to_numeric(df["temperature"],   errors="coerce")
        df["humidity"]     = pd.to_numeric(df["humidity"],      errors="coerce")
        df["state"]        = df["state"].astype(str).str.upper()
        df["fabric_type"]  = fabric_type
        df = df.sort_values("elapsed_min").reset_index(drop=True)
        df = _engineer_features(df)

        # Snapshot model references under lock so a concurrent reload() doesn't
        # swap them mid-prediction.
        with self._lock:
            task1_models = self._task1_models
            fallback = self._fallback

        # Task 2 — remaining time (always)
        remaining_min, method = predict_remaining_time(df, fallback)

        # Task 1 — total time (once enough early data exists)
        total_min, std_min = None, None
        if df["elapsed_min"].max() >= WINDOW_MIN:
            total_min, std_min = predict_from_early_data(
                task1_models, df, window=WINDOW_MIN
            )

        elapsed = float(df["elapsed_min"].max())

        # Sanity-check Task 2 against Task 1.
        # If the sensor is still in the flat plateau phase, the logistic/rate
        # methods can extrapolate wildly (e.g. 4h remaining when total is 1.5h).
        # When Task 1 has a valid estimate and Task 2 implies a total time more
        # than 50% higher than Task 1, fall back to (task1_total - elapsed).
        if (
            remaining_min is not None
            and total_min is not None
            and (elapsed + remaining_min) > total_min * 1.5
        ):
            remaining_min = max(0.0, total_min - elapsed)
            method = "task1_derived"

        return {
            "remaining_min": round(remaining_min, 1) if remaining_min is not None else None,
            "total_min":     round(total_min, 1)     if total_min     is not None else None,
            "std_min":       round(std_min, 1)       if std_min       is not None else None,
            "method":        method,
            "predicted_at":  _utcnow(),
            "elapsed_min":   int(elapsed),
        }


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
