"""
preprocess.py
-------------
Loads dataset.csv, classifies sessions, interpolates small gaps,
normalizes wetness, and engineers features.

Usage:
    from preprocess import load_sessions, COMPLETE_SESSIONS, INCOMPLETE_SESSIONS
    sessions = load_sessions()          # dict: session_id -> DataFrame
    complete = load_sessions(complete_only=True)
"""

import pandas as pd
import numpy as np

DATA_PATH = "dataset.csv"

# Session classification (determined by manual analysis)
COMPLETE_SESSIONS = {"94", "1772878398", "1772884657", "1772908908"}
INCOMPLETE_SESSIONS = {"1772129855", "1772821199"}

# Fabric type labels.
# Handkerchief sessions dry in 58-91 min; t-shirt session takes 667 min.
# These are physically distinct regimes — do NOT mix them in augmentation or training.
FABRIC_TYPE = {
    "94": "handkerchief",
    "1772878398": "handkerchief",
    "1772884657": "handkerchief",
    "1772908908": "tshirt",
    "1772129855": "handkerchief",   # incomplete — likely handkerchief based on timing
    "1772821199": "handkerchief",   # incomplete — likely handkerchief based on timing
}

DISCARD_SESSIONS = {
    "",                 # corrupted (no session_id)
    "1772152655",       # 1 row
    "1772472213",       # 10 rows, WET only, too short
    "1772499489",       # 1 row
    "1772500129",       # 1 row
    "1772561101",       # 1 row
}

# Wetness ADC maximum (ESP32 12-bit ADC ceiling = dry threshold)
WETNESS_DRY_THRESHOLD = 4095

# Gap interpolation limit: gaps <= this many minutes are interpolated
MAX_INTERP_GAP_MIN = 3


def load_raw() -> pd.DataFrame:
    """Load and lightly clean the raw CSV."""
    df = pd.read_csv(DATA_PATH)
    # session_id is stored as a float in CSV (e.g., 94.0, 1772908908.0)
    # Convert to clean integer string, or "" for missing values
    def _clean_sid(val):
        try:
            f = float(val)
            return str(int(f))
        except (ValueError, TypeError):
            return ""
    df["session_id"] = df["session_id"].apply(_clean_sid)
    df["elapsed_min"] = pd.to_numeric(df["elapsed_min"], errors="coerce")
    df["wetness"] = pd.to_numeric(df["wetness"], errors="coerce")
    df["temperature"] = pd.to_numeric(df["temperature"], errors="coerce")
    df["humidity"] = pd.to_numeric(df["humidity"], errors="coerce")
    df["state"] = df["state"].astype(str).str.strip().str.upper()
    return df


def _normalize_wetness(series: pd.Series) -> pd.Series:
    """
    Min-max normalize wetness to [0, 1] where 1.0 = fully dry (4095).
    wetness_norm = (wetness - min_wetness) / (4095 - min_wetness)
    Uses the session minimum as the "fully wet" reference.
    """
    w_min = series.min()
    denom = WETNESS_DRY_THRESHOLD - w_min
    if denom == 0:
        return pd.Series(np.zeros(len(series)), index=series.index)
    return (series - w_min) / denom


def _interpolate_session(df: pd.DataFrame) -> pd.DataFrame:
    """
    Re-index session to a 1-minute grid and linearly interpolate small gaps
    (elapsed_min gaps <= MAX_INTERP_GAP_MIN).  Large gaps are left as NaN.
    """
    df = df.sort_values("elapsed_min").copy()

    # Build a full 1-minute index from 0 (or first observed minute) to last
    t_start = int(df["elapsed_min"].min())
    t_end = int(df["elapsed_min"].max())
    full_index = pd.RangeIndex(t_start, t_end + 1)

    df = df.set_index("elapsed_min")
    df = df[~df.index.duplicated(keep="first")]
    df = df.reindex(full_index)

    # Identify which positions are genuine gaps (original data missing)
    originally_present = pd.Series(False, index=full_index)
    originally_present[df.index.intersection(
        pd.Index([int(i) for i in df.index[df["wetness"].notna()]])
    )] = True

    # Forward-fill state and session_id (categorical, not numeric)
    for col in ["state", "session_id", "device_id"]:
        if col in df.columns:
            df[col] = df[col].ffill()

    # Interpolate numeric columns only within small gaps
    numeric_cols = ["wetness", "temperature", "humidity"]
    for col in numeric_cols:
        # Mark runs of NaNs that are longer than MAX_INTERP_GAP_MIN
        mask = df[col].isna()
        gap_lengths = mask.astype(int).groupby(
            (mask != mask.shift()).cumsum()
        ).transform("sum")
        interpolatable = mask & (gap_lengths <= MAX_INTERP_GAP_MIN)
        df[col] = df[col].interpolate(method="linear", limit_direction="forward")
        # Restore large gaps to NaN
        df.loc[mask & ~interpolatable, col] = np.nan

    df.index.name = "elapsed_min"
    df = df.reset_index()
    return df


def _engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add derived feature columns to a single session DataFrame."""
    df = df.sort_values("elapsed_min").copy()

    # Normalized wetness [0, 1]
    df["wetness_norm"] = _normalize_wetness(df["wetness"])

    # Evaporative potential proxy
    df["temp_humidity_ratio"] = df["temperature"] / df["humidity"]

    # Rolling 5-min drying rate (slope of wetness_norm per minute)
    df["drying_rate"] = (
        df["wetness_norm"]
        .rolling(window=5, min_periods=2)
        .apply(lambda x: np.polyfit(range(len(x)), x, 1)[0], raw=True)
    )

    # Rolling 5-min trends
    df["wetness_trend_5min"] = df["wetness_norm"].diff().rolling(5, min_periods=2).mean()
    df["humidity_trend_5min"] = df["humidity"].diff().rolling(5, min_periods=2).mean()

    return df


def _session_summary(df: pd.DataFrame) -> dict:
    """Return key statistics for a session."""
    total_rows = len(df)
    wet_rows = (df["state"] == "WET").sum()
    dry_rows = (df["state"] == "DRY").sum()
    elapsed_max = df["elapsed_min"].max()

    dry_start = None
    if dry_rows > 0:
        dry_start = df.loc[df["state"] == "DRY", "elapsed_min"].min()

    return {
        "total_rows": total_rows,
        "wet_rows": int(wet_rows),
        "dry_rows": int(dry_rows),
        "elapsed_max": elapsed_max,
        "drying_time_min": dry_start,
        "wetness_min": df["wetness"].min(),
        "wetness_max": df["wetness"].max(),
        "temp_mean": df["temperature"].mean(),
        "humidity_mean": df["humidity"].mean(),
    }


def _load_synthetic(synthetic_path: str = "synthetic_sessions.csv") -> dict:
    """
    Load synthetic sessions from synthetic_sessions.csv (generated by
    generate_synthetic_sessions.py).  Each row already has correct column
    types; we just need to engineer features and return the same format as
    load_sessions().
    """
    import os
    if not os.path.exists(synthetic_path):
        return {}

    raw = pd.read_csv(synthetic_path)
    raw["session_id"] = raw["session_id"].astype(str)
    raw["elapsed_min"] = pd.to_numeric(raw["elapsed_min"], errors="coerce")
    raw["wetness"] = pd.to_numeric(raw["wetness"], errors="coerce")
    raw["temperature"] = pd.to_numeric(raw["temperature"], errors="coerce")
    raw["humidity"] = pd.to_numeric(raw["humidity"], errors="coerce")
    raw["state"] = raw["state"].astype(str).str.upper()

    result = {}
    for sid, group in raw.groupby("session_id"):
        df = group.sort_values("elapsed_min").copy()
        df = _engineer_features(df)
        df["session_id"] = sid
        result[sid] = df

    return result


def load_sessions(
    complete_only: bool = False,
    include_synthetic: bool = False,
) -> dict:
    """
    Load and preprocess all usable sessions.

    Parameters
    ----------
    complete_only      : if True, return only sessions with a WET→DRY transition
    include_synthetic  : if True, also load synthetic_sessions.csv

    Returns
    -------
    dict mapping session_id (str) → preprocessed DataFrame with features.
    """
    raw = load_raw()
    result = {}

    keep_ids = COMPLETE_SESSIONS if complete_only else COMPLETE_SESSIONS | INCOMPLETE_SESSIONS

    for sid, group in raw.groupby("session_id"):
        if sid in DISCARD_SESSIONS:
            continue
        if sid not in keep_ids:
            continue

        df = _interpolate_session(group)
        df = _engineer_features(df)
        df["session_id"] = sid
        df["fabric_type"] = FABRIC_TYPE.get(sid, "unknown")
        result[sid] = df

    if include_synthetic:
        result.update(_load_synthetic())

    return result


def session_report(sessions: dict | None = None) -> pd.DataFrame:
    """Print and return a summary DataFrame of all loaded sessions."""
    if sessions is None:
        sessions = load_sessions()

    rows = []
    for sid, df in sessions.items():
        summary = _session_summary(df)
        summary["session_id"] = sid
        category = (
            "complete" if sid in COMPLETE_SESSIONS else "incomplete"
        )
        summary["category"] = category
        rows.append(summary)

    report = pd.DataFrame(rows).set_index("session_id")
    cols = ["category", "total_rows", "wet_rows", "dry_rows",
            "elapsed_max", "drying_time_min",
            "wetness_min", "wetness_max", "temp_mean", "humidity_mean"]
    return report[cols]


if __name__ == "__main__":
    sessions = load_sessions()
    report = session_report(sessions)
    print("\n=== Session Report ===")
    print(report.to_string())
    print(f"\nTotal sessions loaded: {len(sessions)}")
    print(f"Complete sessions: {[s for s in sessions if s in COMPLETE_SESSIONS]}")
    print(f"Incomplete sessions: {[s for s in sessions if s in INCOMPLETE_SESSIONS]}")

    # Verify feature columns exist
    sample = next(iter(sessions.values()))
    print(f"\nFeature columns: {list(sample.columns)}")
