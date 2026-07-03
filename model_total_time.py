"""
model_total_time.py
-------------------
Task 1: Predict total drying time from the first N minutes of a session.

Two fabric classes are handled independently (handkerchief vs t-shirt) because
they reflect different physics.  Each class gets its own trained model.

Multiple algorithms are compared per class:
  - Ridge (linear baseline)
  - Random Forest
  - Gradient Boosting
  - SVR (RBF kernel)
  - Gaussian Process Regression  <-- best for small datasets + gives uncertainty

Features (from first WINDOW_MIN minutes):
  - mean_THR            : mean temp/humidity ratio (evaporative potential)
  - initial_wetness_norm: wetness_norm at the first observation
  - mean_drying_rate    : mean rate of wetness change over the early window

Usage:
    python model_total_time.py
    python model_total_time.py --window 10
"""

import argparse
import warnings
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.svm import SVR
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import RBF, WhiteKernel, ConstantKernel
from sklearn.pipeline import Pipeline
from sklearn.metrics import mean_absolute_error

from preprocess import load_sessions, COMPLETE_SESSIONS, FABRIC_TYPE
from augment import generate_augmented_sessions

WINDOW_MIN = 15

# Sessions grouped by fabric type
HANDKERCHIEF_SESSIONS = {s for s, f in FABRIC_TYPE.items() if f == "handkerchief"} & COMPLETE_SESSIONS
TSHIRT_SESSIONS = {s for s, f in FABRIC_TYPE.items() if f == "tshirt"} & COMPLETE_SESSIONS


# ---------------------------------------------------------------------------
# Feature extraction
# ---------------------------------------------------------------------------

def extract_early_features(df: pd.DataFrame, window: int = WINDOW_MIN) -> dict | None:
    early = df[df["elapsed_min"] <= window].dropna(
        subset=["wetness_norm", "temperature", "humidity"]
    )
    if len(early) < 3:
        return None

    rate = early["drying_rate"].dropna().mean() if "drying_rate" in early.columns else 0.0
    if np.isnan(rate):
        rate = 0.0

    return {
        "mean_THR": early["temp_humidity_ratio"].mean(),
        "initial_wetness_norm": early["wetness_norm"].iloc[0],
        "mean_drying_rate": rate,
    }


def get_drying_time(df: pd.DataFrame) -> float | None:
    dry = df[df["state"] == "DRY"]
    return float(dry["elapsed_min"].min()) if len(dry) > 0 else None


def build_dataset(
    sessions: dict,
    augmented: list | None = None,
    window: int = WINDOW_MIN,
) -> tuple[pd.DataFrame, pd.Series, list]:
    rows, targets, sids = [], [], []
    all_dfs = list(sessions.items())
    if augmented:
        all_dfs += [(df["session_id"].iloc[0], df) for df in augmented]
    for sid, df in all_dfs:
        drying_time = get_drying_time(df)
        if drying_time is None:
            continue
        feats = extract_early_features(df, window)
        if feats is None:
            continue
        rows.append(feats)
        targets.append(drying_time)
        sids.append(sid)
    return pd.DataFrame(rows), pd.Series(targets, name="drying_time_min"), sids


# ---------------------------------------------------------------------------
# Model definitions
# ---------------------------------------------------------------------------

def get_models() -> dict:
    gp_kernel = ConstantKernel(1.0) * RBF(length_scale=1.0) + WhiteKernel(noise_level=1.0)
    return {
        "Ridge (linear)": Pipeline([
            ("scaler", StandardScaler()),
            ("model", Ridge(alpha=10.0)),
        ]),
        "Random Forest": Pipeline([
            ("scaler", StandardScaler()),
            ("model", RandomForestRegressor(
                n_estimators=300, max_depth=4, min_samples_leaf=3, random_state=42,
            )),
        ]),
        "Gradient Boosting": Pipeline([
            ("scaler", StandardScaler()),
            ("model", GradientBoostingRegressor(
                n_estimators=100, max_depth=2, learning_rate=0.1,
                min_samples_leaf=3, random_state=42,
            )),
        ]),
        "SVR (RBF)": Pipeline([
            ("scaler", StandardScaler()),
            ("model", SVR(kernel="rbf", C=50.0, epsilon=10.0, gamma="scale")),
        ]),
        "Gaussian Process": Pipeline([
            ("scaler", StandardScaler()),
            ("model", GaussianProcessRegressor(
                kernel=gp_kernel, n_restarts_optimizer=10,
                normalize_y=True, random_state=42,
            )),
        ]),
    }


# ---------------------------------------------------------------------------
# LOOCV — per fabric class
# ---------------------------------------------------------------------------

def loocv_for_class(
    sessions: dict,
    fabric: str,
    window: int = WINDOW_MIN,
) -> pd.DataFrame:
    """
    Run LOOCV for a single fabric class across all models.
    Training set = remaining real sessions + all synthetic sessions of the same class.
    """
    fabric_sids = {s for s, f in FABRIC_TYPE.items() if f == fabric} & COMPLETE_SESSIONS
    class_sessions = {s: d for s, d in sessions.items() if s in fabric_sids}

    if len(class_sessions) == 0:
        return pd.DataFrame()

    models = get_models()
    all_results = []

    for held_out in class_sessions:
        train_sessions = {s: d for s, d in class_sessions.items() if s != held_out}

        # Training set: remaining real sessions + all synthetic sessions of this class.
        # Synthetic sessions come from generate_synthetic_sessions.py and are
        # independent of the held-out real session (no time-scaling from it).
        from preprocess import _load_synthetic
        synthetic = _load_synthetic()
        synthetic_class = {s: d for s, d in synthetic.items()
                           if d["fabric_type"].iloc[0] == fabric}
        all_train = {**train_sessions, **synthetic_class}

        X_train, y_train, _ = build_dataset(all_train, None, window)
        X_test, y_test, _ = build_dataset({held_out: class_sessions[held_out]}, None, window)

        if len(X_train) < 3 or len(X_test) == 0:
            continue

        y_true = float(y_test.iloc[0])

        for name, model in models.items():
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    model.fit(X_train, y_train)
                y_pred = float(model.predict(X_test)[0])

                std = None
                if "Gaussian Process" in name:
                    X_scaled = model.named_steps["scaler"].transform(X_test)
                    _, std_arr = model.named_steps["model"].predict(X_scaled, return_std=True)
                    std = float(std_arr[0])

                all_results.append({
                    "fabric": fabric,
                    "model": name,
                    "session": held_out,
                    "true": y_true,
                    "pred": y_pred,
                    "error": y_pred - y_true,
                    "std": std,
                })
            except Exception as e:
                print(f"  [{name}] failed on {held_out}: {e}")

    return pd.DataFrame(all_results)


def loocv_all_classes(sessions: dict, window: int = WINDOW_MIN) -> pd.DataFrame:
    """Run LOOCV for both fabric classes and return combined results."""
    results = []
    for fabric in ("handkerchief", "tshirt"):
        print(f"\n--- {fabric.upper()} ---")
        r = loocv_for_class(sessions, fabric, window)
        if len(r) > 0:
            results.append(r)
    return pd.concat(results, ignore_index=True) if results else pd.DataFrame()


def print_loocv_summary(results: pd.DataFrame):
    if results is None or len(results) == 0:
        print("No results.")
        return

    print(f"\n{'='*70}")
    print(f"{'Model':<22}  {'Fabric':<14}  {'MAE':>7}  {'RMSE':>7}  {'Per-session errors'}")
    print("-" * 70)

    for fabric in ("handkerchief", "tshirt"):
        for model_name, grp in results[results["fabric"] == fabric].groupby("model"):
            mae = grp["error"].abs().mean()
            rmse = np.sqrt((grp["error"] ** 2).mean())
            per_session = "  ".join(
                f"{row.session[-6:]}:{row.error:+.0f}" for _, row in grp.iterrows()
            )
            print(f"  {model_name:<20}  {fabric:<14}  {mae:>7.1f}  {rmse:>7.1f}  {per_session}")
        print()

    # Identify best model per class
    for fabric in ("handkerchief", "tshirt"):
        sub = results[results["fabric"] == fabric]
        if len(sub) == 0:
            continue
        best = sub.groupby("model")["error"].apply(lambda x: x.abs().mean()).idxmin()
        best_mae = sub[sub["model"] == best]["error"].abs().mean()
        print(f"  Best for {fabric:<14}: {best}  (MAE={best_mae:.1f} min)")


# ---------------------------------------------------------------------------
# Train final models
# ---------------------------------------------------------------------------

def train_final_models(
    sessions: dict,
    model_name: str = "Gaussian Process",
    window: int = WINDOW_MIN,
) -> dict:
    """
    Train one model per fabric class on all available data (real + augmented).
    Returns dict: fabric -> fitted Pipeline.
    """
    from preprocess import _load_synthetic
    synthetic = _load_synthetic()

    final_models = {}
    for fabric in ("handkerchief", "tshirt"):
        fabric_sids = {s for s, f in FABRIC_TYPE.items() if f == fabric} & COMPLETE_SESSIONS
        class_sessions = {s: d for s, d in sessions.items() if s in fabric_sids}
        synthetic_class = {s: d for s, d in synthetic.items()
                           if d["fabric_type"].iloc[0] == fabric}
        all_sessions = {**class_sessions, **synthetic_class}
        X, y, _ = build_dataset(all_sessions, None, window)
        model = get_models()[model_name]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model.fit(X, y)
        final_models[fabric] = model
        print(f"  Trained {model_name} for {fabric} on {len(X)} examples "
              f"(drying time {y.min():.0f}–{y.max():.0f} min)")
    return final_models


def predict_from_early_data(
    models: dict,
    df: pd.DataFrame,
    window: int = WINDOW_MIN,
) -> tuple[float | None, float | None]:
    """
    Predict total drying time using the first `window` minutes.

    Parameters
    ----------
    models : dict from train_final_models() — fabric -> Pipeline
    df     : session DataFrame (must have fabric_type column)

    Returns (prediction_minutes, std_dev_minutes) — std is None for non-GP models.
    """
    fabric = df["fabric_type"].iloc[0] if "fabric_type" in df.columns else "handkerchief"
    model = models.get(fabric)
    if model is None:
        return None, None

    feats = extract_early_features(df, window)
    if feats is None:
        return None, None

    X = pd.DataFrame([feats])
    pred = float(model.predict(X)[0])
    std = None
    if isinstance(model.named_steps.get("model"), GaussianProcessRegressor):
        X_scaled = model.named_steps["scaler"].transform(X)
        _, std_arr = model.named_steps["model"].predict(X_scaled, return_std=True)
        std = float(std_arr[0])
    return pred, std


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--window", type=int, default=WINDOW_MIN)
    args = parser.parse_args()

    sessions = load_sessions()

    # Show augmented dataset sizes
    for fabric in ("handkerchief", "tshirt"):
        aug = generate_augmented_sessions(fabric=fabric)
        fabric_sids = {s for s, f in FABRIC_TYPE.items() if f == fabric} & COMPLETE_SESSIONS
        class_sessions = {s: d for s, d in sessions.items() if s in fabric_sids}
        X, y, _ = build_dataset(class_sessions, aug, args.window)
        print(f"{fabric}: {len(class_sessions)} real + {len(aug)} augmented = "
              f"{len(X)} training examples  "
              f"(drying {y.min():.0f}–{y.max():.0f} min)")

    print()
    results = loocv_all_classes(sessions, window=args.window)
    print_loocv_summary(results)

    print("\n=== Training final models ===")
    final_models = train_final_models(sessions, "Gaussian Process", args.window)
