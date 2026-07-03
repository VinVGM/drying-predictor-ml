"""
augment.py
----------
Augments the small set of complete drying sessions to expand training data.

IMPORTANT — fabric classes must stay separate:
  Handkerchief sessions (58-91 min) and the t-shirt session (667 min) reflect
  different physics (fabric mass, water absorption).  Scaling a t-shirt session
  down to 60 min does NOT simulate a handkerchief.  Each class is augmented
  independently using only same-class sessions as templates.

Augmentation strategies:
  1. time_scale_session()  — vary the time axis to simulate different drying
                             speeds caused by environmental differences
                             (temperature, humidity, airflow).
  2. add_sensor_noise()    — add Gaussian noise to temperature and humidity.

Target dataset size: ~30 sessions per fabric class, so the model has enough
variety to learn environmental-condition effects within each class.

Usage:
    from augment import generate_augmented_sessions
    hk = generate_augmented_sessions("handkerchief")   # ~30 sessions
    ts = generate_augmented_sessions("tshirt")          # ~30 sessions
    all_aug = generate_augmented_sessions()             # both combined
"""

import numpy as np
import pandas as pd
from preprocess import load_sessions, COMPLETE_SESSIONS, FABRIC_TYPE

# Wetness ADC ceiling
WETNESS_DRY_THRESHOLD = 4095

# Gaussian noise standard deviations
TEMP_NOISE_STD = 0.5      # degrees C
HUMIDITY_NOISE_STD = 0.5  # percent

# ---------------------------------------------------------------------------
# Scale factor grids — chosen so augmented drying times cover a realistic
# spread around each class's actual drying times, without crossing into the
# other class's regime.
#
# Handkerchief real drying times: 58–91 min
#   Scale range 0.4–2.5 → synthetic drying times ~23–227 min
#   (25 evenly-spaced steps × 3 source sessions = 75 sessions max,
#    we use 10 steps to get ~30)
#
# T-shirt real drying time: 667 min
#   Scale range 0.4–2.0 → synthetic drying times ~267–1334 min
#   (30 steps × 1 source session = 30 sessions)
# ---------------------------------------------------------------------------
HANDKERCHIEF_SCALES = list(np.round(np.linspace(0.4, 2.5, 10), 3))
TSHIRT_SCALES = list(np.round(np.linspace(0.4, 2.0, 30), 3))


def time_scale_session(
    df: pd.DataFrame,
    scale: float,
    rng: np.random.Generator,
    noise_seed_offset: int = 0,
) -> pd.DataFrame:
    """
    Return a new session DataFrame with the time axis scaled by `scale`.

    Physical interpretation: scale < 1.0 = faster drying (hotter / less humid
    / more airflow), scale > 1.0 = slower drying.

    Parameters
    ----------
    df    : preprocessed session DataFrame
    scale : time-axis multiplier
    rng   : numpy random Generator
    """
    src = df.sort_values("elapsed_min").copy()
    scaled_elapsed = src["elapsed_min"] * scale

    # Re-sample onto 1-minute integer grid
    t_new = np.arange(0, int(scaled_elapsed.max()) + 1, dtype=float)
    result = pd.DataFrame({"elapsed_min": t_new})

    for col in ["wetness_norm", "temperature", "humidity", "wetness"]:
        if col in src.columns:
            vals = src[col].values.astype(float)
            result[col] = np.interp(t_new, scaled_elapsed.values, vals)

    # Clamp raw wetness to valid ADC range
    if "wetness" in result.columns:
        result["wetness"] = result["wetness"].clip(0, WETNESS_DRY_THRESHOLD)

    # State: DRY once wetness_norm >= 1.0
    result["state"] = np.where(result["wetness_norm"] >= 1.0, "DRY", "WET")

    # Propagate metadata
    fabric = src["fabric_type"].iloc[0] if "fabric_type" in src.columns else "unknown"
    sid = src["session_id"].iloc[0]
    result["session_id"] = f"{sid}_scale{scale:.3f}"
    result["fabric_type"] = fabric
    result["device_id"] = src["device_id"].iloc[0] if "device_id" in src.columns else "augmented"

    # Recompute engineered features
    result["temp_humidity_ratio"] = result["temperature"] / result["humidity"]
    result["drying_rate"] = (
        result["wetness_norm"]
        .rolling(window=5, min_periods=2)
        .apply(lambda x: np.polyfit(range(len(x)), x, 1)[0], raw=True)
    )
    result["wetness_trend_5min"] = result["wetness_norm"].diff().rolling(5, min_periods=2).mean()
    result["humidity_trend_5min"] = result["humidity"].diff().rolling(5, min_periods=2).mean()

    return result


def add_sensor_noise(
    df: pd.DataFrame,
    rng: np.random.Generator,
    temp_std: float = TEMP_NOISE_STD,
    humidity_std: float = HUMIDITY_NOISE_STD,
) -> pd.DataFrame:
    """Add Gaussian noise to temperature and humidity."""
    out = df.copy()
    n = len(out)
    out["temperature"] = out["temperature"] + rng.normal(0, temp_std, n)
    out["humidity"] = (out["humidity"] + rng.normal(0, humidity_std, n)).clip(0, 100)
    out["temp_humidity_ratio"] = out["temperature"] / out["humidity"]
    return out


def generate_augmented_sessions(
    fabric: str | None = None,
    add_noise: bool = True,
    seed: int = 42,
) -> list[pd.DataFrame]:
    """
    Generate augmented sessions.

    Parameters
    ----------
    fabric : "handkerchief", "tshirt", or None (= both classes)
    add_noise : whether to add sensor noise to each augmented session
    seed : random seed for reproducibility

    Returns
    -------
    List of augmented DataFrames. Original sessions are NOT included.
    Each DataFrame has a `fabric_type` column to keep classes identifiable.
    """
    rng = np.random.default_rng(seed)
    complete = load_sessions(complete_only=True)

    scale_map = {
        "handkerchief": HANDKERCHIEF_SCALES,
        "tshirt": TSHIRT_SCALES,
    }

    augmented = []
    for sid, df in complete.items():
        session_fabric = FABRIC_TYPE.get(sid, "unknown")

        # Filter by requested fabric class
        if fabric is not None and session_fabric != fabric:
            continue

        scales = scale_map.get(session_fabric, HANDKERCHIEF_SCALES)

        for scale in scales:
            scaled = time_scale_session(df, scale, rng)
            if add_noise:
                scaled = add_sensor_noise(scaled, rng)
            augmented.append(scaled)

    return augmented


def augmented_summary(augmented: list[pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for df in augmented:
        dry = df[df["state"] == "DRY"]
        rows.append({
            "session_id": df["session_id"].iloc[0],
            "fabric_type": df["fabric_type"].iloc[0],
            "total_rows": len(df),
            "drying_time_min": dry["elapsed_min"].min() if len(dry) > 0 else None,
            "temp_mean": df["temperature"].mean(),
            "humidity_mean": df["humidity"].mean(),
        })
    return pd.DataFrame(rows)


if __name__ == "__main__":
    for fabric in ("handkerchief", "tshirt"):
        aug = generate_augmented_sessions(fabric)
        summary = augmented_summary(aug)
        dry_times = summary["drying_time_min"].dropna()
        print(f"\n{fabric.upper()} — {len(aug)} augmented sessions")
        print(f"  Drying time range: {dry_times.min():.0f} to {dry_times.max():.0f} min")
        print(f"  Temp range:        {summary['temp_mean'].min():.1f} to {summary['temp_mean'].max():.1f} C")
