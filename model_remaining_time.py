"""
model_remaining_time.py
-----------------------
Task 2: Estimate remaining drying time at any point during an ongoing session.

Sensor behaviour observation
-----------------------------
The resistive wetness sensor stays nearly flat (low ADC) during most of the
drying process, then rapidly climbs to 4095 in the final 20–30 minutes.
This S-curve (logistic) shape means:

  * Exponential models fitted to early data diverge wildly.
  * Meaningful extrapolation only becomes possible once the rapid-rise phase
    starts (~wetness_norm > 0.15 AND drying_rate > 0.01/min).

Three-stage prediction strategy
---------------------------------
Stage 1  EARLY  (rate < RATE_THRESHOLD):
    The cloth is still very wet and no drying signal is visible yet.
    Return the Task-1 environmental estimate if available, or None.

Stage 2  ACTIVE  (rate >= RATE_THRESHOLD):
    Rolling-rate linear extrapolation:
        remaining_wetness = 1.0 - wetness_norm_now
        rate = mean drying rate over last RATE_WINDOW minutes
        estimated_remaining = remaining_wetness / rate
    Optionally smoothed with a fitted logistic curve when enough points exist.

Stage 3  LATE  (wetness_norm >= 0.85):
    Plain linear extrapolation from the last two observations.

Usage:
    from model_remaining_time import predict_remaining_time, train_fallback_model
    from preprocess import load_sessions

    sessions = load_sessions()
    fallback = train_fallback_model(sessions)

    df = sessions["94"]
    for t in range(10, 91, 5):
        partial = df[df["elapsed_min"] <= t]
        total_time = df[df["state"] == "DRY"]["elapsed_min"].min()
        pred, method = predict_remaining_time(partial, fallback)
        true_rem = total_time - t
        print(f"t={t:3d} | remaining pred={pred:.0f} true={true_rem:.0f} [{method}]")
"""

import warnings
import numpy as np
import pandas as pd
from scipy.optimize import curve_fit, OptimizeWarning
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline

from preprocess import load_sessions, COMPLETE_SESSIONS

# Minimum drying rate (per minute) before we trust a rate-based prediction
RATE_THRESHOLD = 0.008
# Window (minutes) for computing rolling drying rate
RATE_WINDOW = 10
# Wetness_norm threshold to switch to Stage 3 (nearly dry)
LATE_STAGE_THRESHOLD = 0.85
# Minimum observations before any prediction
MIN_OBS = 5


# ---------------------------------------------------------------------------
# Stage 2: Rolling-rate linear extrapolation
# ---------------------------------------------------------------------------

def _rate_based_prediction(
    elapsed: np.ndarray,
    wetness_norm: np.ndarray,
    window: int = RATE_WINDOW,
) -> float | None:
    """
    Predict remaining drying time using the mean drying rate over the last
    `window` minutes.  Returns None if the rate is too small to be meaningful.
    """
    current_wn = wetness_norm[-1]
    remaining_wetness = 1.0 - current_wn
    if remaining_wetness <= 0:
        return 0.0

    current_t = elapsed[-1]
    mask = elapsed >= (current_t - window)
    if mask.sum() < 2:
        return None

    # Linear slope over the window (per minute)
    t_win = elapsed[mask]
    wn_win = wetness_norm[mask]
    coeffs = np.polyfit(t_win, wn_win, 1)
    rate = coeffs[0]  # slope [wetness_norm / minute]

    if rate < RATE_THRESHOLD:
        return None

    return remaining_wetness / rate


# ---------------------------------------------------------------------------
# Stage 2 refinement: Logistic (sigmoid) curve fit
# ---------------------------------------------------------------------------

def _logistic(t, k, t_mid):
    """Logistic growth: 1 / (1 + exp(-k*(t - t_mid)))"""
    return 1.0 / (1.0 + np.exp(-k * (t - t_mid)))


def _logistic_fit_prediction(
    elapsed: np.ndarray,
    wetness_norm: np.ndarray,
) -> float | None:
    """
    Fit a logistic function and extrapolate to t_dry (wetness_norm = 0.995).
    Returns None if the fit fails or diverges.
    """
    if len(elapsed) < 12:
        return None

    current_wn = wetness_norm[-1]
    current_t = elapsed[-1]

    # Need some curvature visible in the data for logistic fit to work
    if current_wn < 0.1 or (wetness_norm.max() - wetness_norm.min()) < 0.05:
        return None

    # Initial guess for logistic parameters
    t_mid0 = elapsed[np.argmin(np.abs(wetness_norm - 0.5))] if current_wn >= 0.5 else current_t * 1.5
    t_mid0 = float(np.clip(t_mid0, elapsed[0], elapsed[-1] * 3))
    k0 = 0.1

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", OptimizeWarning)
            popt, _ = curve_fit(
                _logistic,
                elapsed,
                wetness_norm,
                p0=[k0, t_mid0],
                bounds=([0.001, 0.0], [2.0, elapsed[-1] * 5]),
                maxfev=10000,
            )
        k, t_mid = popt

        # Extrapolate: solve logistic = DRY_THRESH
        DRY_THRESH = 0.995
        # DRY_THRESH = 1 / (1 + exp(-k*(t_dry - t_mid)))
        # => exp(-k*(t_dry - t_mid)) = (1/DRY_THRESH) - 1
        arg = (1.0 / DRY_THRESH) - 1.0
        if arg <= 0:
            return None
        t_dry = t_mid - np.log(arg) / k

        if t_dry <= current_t or t_dry > current_t + 1000:
            return None

        return float(t_dry - current_t)

    except (RuntimeError, OptimizeWarning, ValueError, FloatingPointError):
        return None


# ---------------------------------------------------------------------------
# Stage 3: Late-stage linear extrapolation
# ---------------------------------------------------------------------------

def _late_stage_prediction(
    elapsed: np.ndarray,
    wetness_norm: np.ndarray,
) -> float | None:
    """
    When wetness_norm is already high (>0.85), simple linear extrapolation
    from the last 5 observations to wetness_norm = 1.0.
    """
    if len(elapsed) < 3:
        return None

    recent_t = elapsed[-5:]
    recent_wn = wetness_norm[-5:]
    coeffs = np.polyfit(recent_t, recent_wn, 1)
    rate = coeffs[0]

    if rate <= 0:
        return None

    current_wn = wetness_norm[-1]
    remaining = (1.0 - current_wn) / rate
    return max(0.0, remaining)


# ---------------------------------------------------------------------------
# Fallback linear model (trained on complete sessions)
# ---------------------------------------------------------------------------

def train_fallback_model(sessions: dict) -> Pipeline:
    """
    Train a Ridge regression fallback that predicts remaining_fraction
    from current [wetness_norm, drying_rate, temp_humidity_ratio].
    """
    X_rows, y_rows = [], []
    complete = {s: d for s, d in sessions.items() if s in COMPLETE_SESSIONS}

    for sid, df in complete.items():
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

    X = pd.concat(X_rows, ignore_index=True)
    y = pd.concat(y_rows, ignore_index=True)

    model = Pipeline([
        ("scaler", StandardScaler()),
        ("ridge", Ridge(alpha=1.0)),
    ])
    model.fit(X, y)
    return model


def _fallback_prediction(
    df: pd.DataFrame,
    fallback_model: Pipeline,
    total_time_hint: float | None = None,
) -> float | None:
    last = df.tail(1)[["wetness_norm", "drying_rate", "temp_humidity_ratio"]].dropna()
    if len(last) == 0:
        return None

    frac = float(np.clip(fallback_model.predict(last)[0], 0.0, 1.0))
    current_t = float(df["elapsed_min"].iloc[-1])
    current_wn = float(df["wetness_norm"].iloc[-1])

    if total_time_hint is not None:
        return frac * total_time_hint

    # Rough total-time estimate from current wetness and rate
    rate_series = df["drying_rate"].dropna()
    rate = float(rate_series.iloc[-1]) if len(rate_series) > 0 else 0.0
    if rate > RATE_THRESHOLD:
        rough_total = current_t + (1.0 - current_wn) / rate
    else:
        rough_total = current_t / max(current_wn, 0.01)
    rough_total = np.clip(rough_total, current_t, 2000.0)
    return frac * rough_total


# ---------------------------------------------------------------------------
# Unified prediction interface
# ---------------------------------------------------------------------------

def predict_remaining_time(
    partial_df: pd.DataFrame,
    fallback_model: Pipeline | None = None,
    total_time_hint: float | None = None,
) -> tuple[float | None, str]:
    """
    Predict remaining drying time from a partial session DataFrame.

    Returns (remaining_minutes, method_used).
    method_used is one of:
        "late_linear"    — Stage 3, wetness near-dry
        "logistic_fit"   — Stage 2 refined
        "rate_based"     — Stage 2 rolling rate
        "fallback_linear"— trained Ridge fallback
        "insufficient_data"
    """
    df = partial_df.sort_values("elapsed_min").dropna(subset=["wetness_norm"])
    if len(df) < MIN_OBS:
        return None, "insufficient_data"

    elapsed = df["elapsed_min"].values.astype(float)
    wetness = df["wetness_norm"].values.astype(float)
    current_wn = wetness[-1]

    # Stage 3: nearly dry
    if current_wn >= LATE_STAGE_THRESHOLD:
        pred = _late_stage_prediction(elapsed, wetness)
        if pred is not None:
            return pred, "late_linear"

    # Stage 2: active drying — try logistic first, then rolling rate
    logistic_pred = _logistic_fit_prediction(elapsed, wetness)
    if logistic_pred is not None:
        return logistic_pred, "logistic_fit"

    rate_pred = _rate_based_prediction(elapsed, wetness)
    if rate_pred is not None:
        return rate_pred, "rate_based"

    # Fallback
    if fallback_model is not None:
        fb = _fallback_prediction(df, fallback_model, total_time_hint)
        if fb is not None:
            return max(0.0, fb), "fallback_linear"

    return None, "insufficient_data"


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------

def evaluate_mid_session(
    sessions: dict,
    checkpoints: list[int] | None = None,
    fallback: Pipeline | None = None,
):
    if checkpoints is None:
        checkpoints = [5, 10, 15, 20, 30, 45, 60]

    complete = {s: d for s, d in sessions.items() if s in COMPLETE_SESSIONS}
    all_rows = []

    for sid, df in complete.items():
        dry = df[df["state"] == "DRY"]
        if len(dry) == 0:
            continue
        total_time = dry["elapsed_min"].min()

        print(f"\n--- Session {sid} (total={total_time:.0f} min) ---")
        for t in checkpoints:
            if t >= total_time:
                continue
            partial = df[df["elapsed_min"] <= t]
            pred_rem, method = predict_remaining_time(partial, fallback)
            true_rem = total_time - t

            if pred_rem is None:
                print(f"  t={t:4d} | true={true_rem:5.0f} | pred=   N/A | [{method}]")
            else:
                err = pred_rem - true_rem
                print(
                    f"  t={t:4d} | true={true_rem:5.0f} | pred={pred_rem:6.0f} | "
                    f"error={err:+6.0f} min | [{method}]"
                )
            all_rows.append({
                "session": sid,
                "elapsed_min": t,
                "total_time": total_time,
                "true_remaining": true_rem,
                "pred_remaining": pred_rem,
                "method": method,
            })

    df_res = pd.DataFrame(all_rows)
    valid = df_res.dropna(subset=["pred_remaining"])
    if len(valid) > 0:
        errors = (valid["pred_remaining"] - valid["true_remaining"]).abs()
        print(f"\n=== Summary ===")
        print(f"  N predictions : {len(valid)} / {len(df_res)}")
        print(f"  MAE           : {errors.mean():.1f} min")
        print(f"  RMSE          : {np.sqrt((errors**2).mean()):.1f} min")
        by_method = valid.groupby("method").apply(
            lambda g: (g["pred_remaining"] - g["true_remaining"]).abs().mean()
        )
        print(f"\n  MAE by method:\n{by_method.to_string()}")
    return df_res


if __name__ == "__main__":
    sessions = load_sessions()
    print("Training fallback linear model...")
    fallback = train_fallback_model(sessions)
    results = evaluate_mid_session(sessions, fallback=fallback)
