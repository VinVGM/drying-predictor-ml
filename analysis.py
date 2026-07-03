"""
analysis.py
-----------
Exploratory data analysis for the drying-predictor dataset.

Produces the following plots (saved to ./plots/):
  1. wetness_curves.png     — normalized wetness over time for all sessions
  2. environment_plots.png  — temperature and humidity over time per session
  3. feature_correlation.png — heatmap of feature correlations (complete sessions)
  4. gap_map.png             — visualizes which elapsed_min values are missing per session
  5. augmented_curves.png   — augmented wetness curves vs real sessions

Run:
    python analysis.py
"""

import os
import matplotlib
matplotlib.use("Agg")  # headless rendering
import matplotlib.pyplot as plt
import matplotlib.cm as cm
import numpy as np
import pandas as pd
import seaborn as sns

from preprocess import load_sessions, COMPLETE_SESSIONS, INCOMPLETE_SESSIONS, session_report
from augment import generate_augmented_sessions

PLOT_DIR = "plots"
os.makedirs(PLOT_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _colors_for(keys):
    cmap = cm.get_cmap("tab10", len(keys))
    return {k: cmap(i) for i, k in enumerate(keys)}


# ---------------------------------------------------------------------------
# Plot 1: Wetness curves
# ---------------------------------------------------------------------------

def plot_wetness_curves(sessions: dict, filename="wetness_curves.png"):
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    colors = _colors_for(list(sessions.keys()))

    for ax, norm in zip(axes, [False, True]):
        for sid, df in sessions.items():
            col = "wetness_norm" if norm else "wetness"
            label = f"{'[C]' if sid in COMPLETE_SESSIONS else '[I]'} {sid}"
            ls = "-" if sid in COMPLETE_SESSIONS else "--"
            ax.plot(df["elapsed_min"], df[col], label=label,
                    color=colors[sid], linestyle=ls, linewidth=1.2, alpha=0.85)
        ax.set_xlabel("Elapsed time (min)")
        ax.set_ylabel("Wetness (norm)" if norm else "Wetness (raw ADC)")
        ax.set_title(f"Wetness curves ({'normalized' if norm else 'raw'})")
        ax.legend(fontsize=7, loc="lower right")
        ax.grid(True, alpha=0.3)

    axes[0].axhline(4095, color="green", linestyle=":", linewidth=1, label="Dry threshold")
    fig.tight_layout()
    path = os.path.join(PLOT_DIR, filename)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"Saved: {path}")


# ---------------------------------------------------------------------------
# Plot 2: Environment (temperature + humidity) over time
# ---------------------------------------------------------------------------

def plot_environment(sessions: dict, filename="environment_plots.png"):
    n = len(sessions)
    fig, axes = plt.subplots(n, 2, figsize=(12, 2.5 * n), sharex=False)
    if n == 1:
        axes = [axes]

    for i, (sid, df) in enumerate(sessions.items()):
        axes[i][0].plot(df["elapsed_min"], df["temperature"], color="tab:red", linewidth=1)
        axes[i][0].set_ylabel("Temp (°C)", fontsize=8)
        axes[i][0].set_title(f"Session {sid} — Temperature", fontsize=8)
        axes[i][0].grid(True, alpha=0.3)

        axes[i][1].plot(df["elapsed_min"], df["humidity"], color="tab:blue", linewidth=1)
        axes[i][1].set_ylabel("Humidity (%)", fontsize=8)
        axes[i][1].set_title(f"Session {sid} — Humidity", fontsize=8)
        axes[i][1].grid(True, alpha=0.3)

        # Mark WET→DRY transition
        for ax in axes[i]:
            dry = df[df["state"] == "DRY"]
            if len(dry) > 0:
                t_dry = dry["elapsed_min"].min()
                ax.axvline(t_dry, color="green", linestyle="--", linewidth=0.8, alpha=0.7)
            ax.set_xlabel("Elapsed (min)", fontsize=8)

    fig.tight_layout()
    path = os.path.join(PLOT_DIR, filename)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"Saved: {path}")


# ---------------------------------------------------------------------------
# Plot 3: Feature correlation heatmap
# ---------------------------------------------------------------------------

def plot_feature_correlation(sessions: dict, filename="feature_correlation.png"):
    feature_cols = [
        "wetness_norm", "drying_rate", "temp_humidity_ratio",
        "wetness_trend_5min", "humidity_trend_5min", "temperature", "humidity"
    ]
    complete = {s: d for s, d in sessions.items() if s in COMPLETE_SESSIONS}
    combined = pd.concat(list(complete.values()), ignore_index=True)[feature_cols].dropna()

    corr = combined.corr()
    fig, ax = plt.subplots(figsize=(8, 6))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="coolwarm", center=0,
                ax=ax, square=True, linewidths=0.5, annot_kws={"size": 8})
    ax.set_title("Feature correlation — all complete sessions")
    fig.tight_layout()
    path = os.path.join(PLOT_DIR, filename)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"Saved: {path}")


# ---------------------------------------------------------------------------
# Plot 4: Gap map
# ---------------------------------------------------------------------------

def plot_gap_map(sessions: dict, filename="gap_map.png"):
    """
    Visualize which elapsed_min indices have real data vs. were interpolated
    or are still missing in each session.
    """
    sids = list(sessions.keys())
    fig, ax = plt.subplots(figsize=(14, max(3, len(sids) * 0.6)))

    for i, (sid, df) in enumerate(sessions.items()):
        present = df["wetness"].notna()
        ax.scatter(
            df.loc[present, "elapsed_min"], [i] * present.sum(),
            marker="|", color="steelblue", s=10, linewidths=0.5, label="data" if i == 0 else ""
        )
        ax.scatter(
            df.loc[~present, "elapsed_min"], [i] * (~present).sum(),
            marker="|", color="red", s=10, linewidths=0.5, label="missing" if i == 0 else ""
        )

    ax.set_yticks(range(len(sids)))
    ax.set_yticklabels(sids, fontsize=8)
    ax.set_xlabel("Elapsed (min)")
    ax.set_title("Data coverage map (blue=data, red=missing)")
    ax.legend(loc="lower right")
    ax.grid(True, alpha=0.2, axis="x")
    fig.tight_layout()
    path = os.path.join(PLOT_DIR, filename)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"Saved: {path}")


# ---------------------------------------------------------------------------
# Plot 5: Augmented wetness curves
# ---------------------------------------------------------------------------

def plot_augmented_curves(sessions: dict, augmented: list, filename="augmented_curves.png"):
    complete = {s: d for s, d in sessions.items() if s in COMPLETE_SESSIONS}
    # Group augmented by source session
    source_ids = [s for s in complete if s != "1772908908"]

    fig, axes = plt.subplots(1, len(source_ids), figsize=(5 * len(source_ids), 4))
    if len(source_ids) == 1:
        axes = [axes]

    for ax, sid in zip(axes, source_ids):
        orig = complete[sid]
        ax.plot(orig["elapsed_min"], orig["wetness_norm"],
                color="black", linewidth=2, label="original")

        for aug_df in augmented:
            aug_sid = aug_df["session_id"].iloc[0]
            if not aug_sid.startswith(sid):
                continue
            scale = aug_sid.split("_scale")[-1]
            ax.plot(aug_df["elapsed_min"], aug_df["wetness_norm"],
                    linewidth=1, alpha=0.7, label=f"×{scale}")

        ax.set_title(f"Session {sid}", fontsize=9)
        ax.set_xlabel("Elapsed (min)")
        ax.set_ylabel("Wetness norm")
        ax.legend(fontsize=7)
        ax.grid(True, alpha=0.3)

    fig.suptitle("Original vs. time-scaled augmented sessions", fontsize=11)
    fig.tight_layout()
    path = os.path.join(PLOT_DIR, filename)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"Saved: {path}")


# ---------------------------------------------------------------------------
# Textual stats
# ---------------------------------------------------------------------------

def print_stats(sessions: dict):
    print("\n=== Dataset Summary ===")
    report = session_report(sessions)
    print(report.to_string())

    print("\n=== Drying time by environmental conditions (complete sessions) ===")
    complete = {s: d for s, d in sessions.items() if s in COMPLETE_SESSIONS}
    for sid, df in complete.items():
        dry = df[df["state"] == "DRY"]
        drying_time = dry["elapsed_min"].min() if len(dry) > 0 else "not reached"
        print(
            f"  Session {sid:>15s}: "
            f"dries at {str(drying_time):>6s} min | "
            f"temp {df['temperature'].mean():.1f}°C | "
            f"humidity {df['humidity'].mean():.1f}% | "
            f"wetness_0 = {df['wetness'].iloc[0]:.0f}"
        )

    # Drying rate correlation with environment
    rows = []
    for sid, df in complete.items():
        dry = df[df["state"] == "DRY"]
        if len(dry) == 0:
            continue
        drying_time = dry["elapsed_min"].min()
        rows.append({
            "session": sid,
            "drying_time_min": drying_time,
            "mean_temp": df["temperature"].mean(),
            "mean_humidity": df["humidity"].mean(),
            "mean_THR": df["temp_humidity_ratio"].mean(),  # temp/humidity ratio
        })
    env_df = pd.DataFrame(rows)
    print("\n=== Correlation: drying time vs environment ===")
    print(env_df.to_string(index=False))
    if len(env_df) > 1:
        corr = env_df[["drying_time_min", "mean_temp", "mean_humidity", "mean_THR"]].corr()
        print("\nCorrelation matrix:")
        print(corr.to_string())


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    sessions = load_sessions()
    augmented = generate_augmented_sessions()

    print_stats(sessions)
    plot_wetness_curves(sessions)
    plot_environment(sessions)
    plot_feature_correlation(sessions)
    plot_gap_map(sessions)
    plot_augmented_curves(sessions, augmented)

    print(f"\nAll plots saved to ./{PLOT_DIR}/")
