"""
retrainer.py
------------
Background batch retrainer.

After each completed drying session, validates the session, then re-trains
Task 1 (Gradient Boosting per fabric class) and Task 2 (Ridge fallback) on
all complete sessions stored in SQLite.  New .joblib files are saved
atomically and the Predictor is hot-swapped in memory.

The training logic deliberately bypasses preprocess.COMPLETE_SESSIONS and
preprocess.FABRIC_TYPE (which hard-code the original four sessions) and
instead uses fabric_type stored alongside each reading in the database.
"""

import logging
import os
import sys
import threading
import warnings
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

_REPO_ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, _REPO_ROOT)

from model_total_time import build_dataset, get_models, WINDOW_MIN
from preprocess import _load_synthetic

logger = logging.getLogger(__name__)

_MODELS_DIR = os.path.join(os.path.dirname(__file__), "models")


class Retrainer:
    """
    Manages background retraining state and execution.

    Usage
    -----
    retrainer = Retrainer(data_store, predictor)
    retrainer.trigger(session_id)   # non-blocking; ignored if already running
    status = retrainer.get_status()
    """

    def __init__(self, data_store, predictor):
        self._data_store = data_store
        self._predictor = predictor
        self._lock = threading.Lock()

        self._in_progress = False
        self._last_retrain_at: str | None = None
        self._last_session: str | None = None
        self._last_mae: dict | None = None
        self._last_error: str | None = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def trigger(self, session_id: str):
        """
        Validate `session_id` and, if it qualifies, kick off a background
        retrain.  Returns immediately; the retrain runs in a daemon thread.

        Does nothing if a retrain is already in progress.
        """
        with self._lock:
            if self._in_progress:
                logger.info("Retrainer: retrain already in progress, skipping trigger for %s", session_id)
                return

        if not self._data_store.is_valid_for_training(session_id):
            logger.info("Retrainer: session %s does not meet training criteria, skipping.", session_id)
            return

        with self._lock:
            self._in_progress = True

        t = threading.Thread(target=self._run, args=(session_id,), daemon=True)
        t.start()

    def get_status(self) -> dict:
        with self._lock:
            return {
                "retrain_in_progress": self._in_progress,
                "last_retrain_at": self._last_retrain_at,
                "last_retrain_session": self._last_session,
                "last_mae": self._last_mae,
                "last_error": self._last_error,
                "sessions_in_db": self._data_store.count_complete_sessions(),
            }

    # ------------------------------------------------------------------
    # Internal — runs in background thread
    # ------------------------------------------------------------------

    def _run(self, session_id: str):
        try:
            logger.info("Retrainer: starting retrain triggered by session %s", session_id)
            mae = _retrain(self._data_store, _MODELS_DIR)
            with self._lock:
                self._last_retrain_at = _utcnow()
                self._last_session = session_id
                self._last_mae = mae
                self._last_error = None
            self._predictor.reload()
            logger.info("Retrainer: retrain complete. MAE: %s", mae)
        except Exception as exc:
            logger.exception("Retrainer: retrain failed: %s", exc)
            with self._lock:
                self._last_error = str(exc)
        finally:
            with self._lock:
                self._in_progress = False


# ---------------------------------------------------------------------------
# Core retrain logic (pure function — easier to test)
# ---------------------------------------------------------------------------

def _retrain(data_store, models_dir: str) -> dict:
    """
    Load all complete sessions from the database, combine with synthetic data,
    retrain Task 1 and Task 2 models, and save new .joblib files atomically.

    Returns a dict: fabric -> MAE (or None if not enough data).
    """
    os.makedirs(models_dir, exist_ok=True)

    # --- Load real sessions from SQLite ---
    db_sessions = data_store.get_all_complete_sessions()
    if not db_sessions:
        raise ValueError("No complete sessions in database — cannot retrain.")

    logger.info("Retrainer: loaded %d complete sessions from DB.", len(db_sessions))

    # --- Load synthetic sessions (may be absent on first run) ---
    # _load_synthetic() uses the cwd-relative path "synthetic_sessions.csv",
    # so we temporarily change to repo root.
    orig_dir = os.getcwd()
    try:
        os.chdir(_REPO_ROOT)
        synthetic = _load_synthetic()
    finally:
        os.chdir(orig_dir)

    logger.info("Retrainer: loaded %d synthetic sessions.", len(synthetic))

    mae_results = {}

    # --- Task 1: one Gradient Boosting model per fabric class ---
    task1_paths = {
        "handkerchief": os.path.join(models_dir, "model_handkerchief.joblib"),
        "tshirt":        os.path.join(models_dir, "model_tshirt.joblib"),
    }

    for fabric in ("handkerchief", "tshirt"):
        fabric_real = {
            sid: df for sid, df in db_sessions.items()
            if _get_fabric(df) == fabric
        }
        fabric_synth = {
            sid: df for sid, df in synthetic.items()
            if _get_fabric(df) == fabric
        }
        all_sessions = {**fabric_real, **fabric_synth}

        if not fabric_real:
            logger.warning("Retrainer: no real sessions for fabric '%s' — skipping Task 1.", fabric)
            mae_results[fabric] = None
            continue

        X, y, sids = build_dataset(all_sessions, window=WINDOW_MIN)
        if len(X) == 0:
            logger.warning("Retrainer: build_dataset returned empty for fabric '%s'.", fabric)
            mae_results[fabric] = None
            continue

        model = get_models()["Gradient Boosting"]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model.fit(X, y)

        # Quick in-sample MAE (LOOCV would need >= 2 real sessions; skip if only 1)
        mae = None
        if len(fabric_real) >= 2:
            mae = _loocv_mae(fabric_real, fabric_synth, fabric)
        mae_results[fabric] = round(mae, 1) if mae is not None else None

        # Atomic save: write to .tmp then rename
        tmp = task1_paths[fabric] + ".tmp"
        joblib.dump(model, tmp)
        os.replace(tmp, task1_paths[fabric])
        logger.info("Retrainer: saved %s (n=%d, MAE=%s)", task1_paths[fabric], len(X), mae_results[fabric])

    # --- Task 2 fallback: Ridge on all complete sessions ---
    fallback = _train_fallback(db_sessions)
    if fallback is not None:
        fb_path = os.path.join(models_dir, "fallback_model.joblib")
        tmp = fb_path + ".tmp"
        joblib.dump(fallback, tmp)
        os.replace(tmp, fb_path)
        logger.info("Retrainer: saved %s", fb_path)

    return mae_results


def _get_fabric(df: pd.DataFrame) -> str | None:
    """Extract fabric_type from a session DataFrame."""
    if "fabric_type" in df.columns:
        val = df["fabric_type"].dropna()
        if len(val) > 0:
            return str(val.iloc[0])
    return None


def _train_fallback(sessions: dict) -> Pipeline | None:
    """
    Train a Ridge regression fallback from all complete sessions.
    Mirrors model_remaining_time.train_fallback_model() but without the
    COMPLETE_SESSIONS filter (we know every session in `sessions` is complete).
    """
    X_rows, y_rows = [], []

    for sid, df in sessions.items():
        dry = df[df["state"] == "DRY"]
        if len(dry) == 0:
            continue
        total_time = dry["elapsed_min"].min()

        sub = df[["elapsed_min", "wetness_norm", "drying_rate", "temp_humidity_ratio"]].dropna()
        sub = sub[sub["elapsed_min"] < total_time]
        if len(sub) < 3:
            continue

        remaining_frac = (total_time - sub["elapsed_min"]) / total_time
        X_rows.append(sub[["wetness_norm", "drying_rate", "temp_humidity_ratio"]])
        y_rows.append(remaining_frac)

    if not X_rows:
        return None

    X = pd.concat(X_rows, ignore_index=True)
    y = pd.concat(y_rows, ignore_index=True)

    model = Pipeline([
        ("scaler", StandardScaler()),
        ("ridge",  Ridge(alpha=1.0)),
    ])
    model.fit(X, y)
    return model


def _loocv_mae(real_sessions: dict, synthetic_sessions: dict, fabric: str) -> float | None:
    """
    Leave-one-out cross-validation MAE across real sessions for `fabric`.
    Each real session is held out; training uses remaining real + all synthetic.
    """
    from sklearn.metrics import mean_absolute_error
    errors = []
    real_sids = list(real_sessions.keys())

    for held_out in real_sids:
        train_real = {s: d for s, d in real_sessions.items() if s != held_out}
        train_all = {**train_real, **synthetic_sessions}

        X_train, y_train, _ = build_dataset(train_all, window=WINDOW_MIN)
        if len(X_train) == 0:
            continue

        held_df = real_sessions[held_out]
        from model_total_time import extract_early_features, get_drying_time
        drying_time = get_drying_time(held_df)
        feats = extract_early_features(held_df, WINDOW_MIN)
        if drying_time is None or feats is None:
            continue

        X_test = pd.DataFrame([feats])

        model = get_models()["Gradient Boosting"]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model.fit(X_train, y_train)

        pred = model.predict(X_test)[0]
        errors.append(abs(pred - drying_time))

    return float(np.mean(errors)) if errors else None


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
