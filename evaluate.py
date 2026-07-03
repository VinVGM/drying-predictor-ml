"""
evaluate.py
-----------
End-to-end evaluation of both prediction tasks.

Task 1  — Total drying time prediction (from first 15 min), per fabric class.
Task 2  — Remaining time prediction at mid-session checkpoints.

Outputs
-------
- Console report with MAE / RMSE tables
- plots/task1_loocv.png        — predicted vs actual per fabric class
- plots/task2_mid_session.png  — remaining-time predictions over time per session

Run:
    python evaluate.py
"""

import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from preprocess import load_sessions, COMPLETE_SESSIONS, FABRIC_TYPE
from model_total_time import (
    loocv_all_classes,
    train_final_models,
    print_loocv_summary,
    generate_augmented_sessions,
    build_dataset,
    WINDOW_MIN,
    HANDKERCHIEF_SESSIONS,
    TSHIRT_SESSIONS,
)
from model_remaining_time import (
    predict_remaining_time,
    train_fallback_model,
    evaluate_mid_session,
)

PLOT_DIR = "plots"
os.makedirs(PLOT_DIR, exist_ok=True)

CHECKPOINTS = [5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 70, 80]


# ---------------------------------------------------------------------------
# Task 1 plot
# ---------------------------------------------------------------------------

def plot_task1_loocv(results: pd.DataFrame, filename="task1_loocv.png"):
    if results is None or len(results) == 0:
        return

    fabrics = results["fabric"].unique()
    fig, axes = plt.subplots(1, len(fabrics), figsize=(6 * len(fabrics), 5))
    if len(fabrics) == 1:
        axes = [axes]

    for ax, fabric in zip(axes, fabrics):
        sub = results[results["fabric"] == fabric]
        models = sub["model"].unique()
        colors = plt.cm.tab10(np.linspace(0, 1, len(models)))

        for model, color in zip(models, colors):
            m = sub[sub["model"] == model]
            ax.scatter(m["true"], m["pred"], label=model, color=color, s=60, zorder=3)

        all_vals = pd.concat([sub["true"], sub["pred"]])
        lim = all_vals.max() * 1.15
        ax.plot([0, lim], [0, lim], "k--", linewidth=0.8, alpha=0.5, label="Perfect")
        ax.set_xlabel("True drying time (min)")
        ax.set_ylabel("Predicted drying time (min)")
        ax.set_title(f"Task 1 LOOCV — {fabric}")
        ax.legend(fontsize=7)
        ax.grid(True, alpha=0.3)

        # Annotate MAE per model
        y_pos = lim * 0.05
        for i, (model, color) in enumerate(zip(models, colors)):
            m = sub[sub["model"] == model]
            mae = m["error"].abs().mean()
            ax.text(0.02, 0.98 - i * 0.08, f"{model}: MAE={mae:.0f} min",
                    transform=ax.transAxes, fontsize=7, color=color,
                    verticalalignment="top")

    fig.tight_layout()
    path = os.path.join(PLOT_DIR, filename)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"Saved: {path}")


# ---------------------------------------------------------------------------
# Task 2 plot
# ---------------------------------------------------------------------------

def plot_task2_mid_session(sessions: dict, fallback, filename="task2_mid_session.png"):
    complete = {s: d for s, d in sessions.items() if s in COMPLETE_SESSIONS}
    n = len(complete)
    ncols = 2
    nrows = (n + 1) // 2
    fig, axes = plt.subplots(nrows, ncols, figsize=(13, 4.5 * nrows))
    axes = axes.flatten()

    METHOD_COLORS = {
        "logistic_fit": "steelblue",
        "rate_based": "darkorange",
        "late_linear": "green",
        "fallback_linear": "tomato",
        "insufficient_data": None,
    }

    for i, (sid, df) in enumerate(complete.items()):
        ax = axes[i]
        dry = df[df["state"] == "DRY"]
        if len(dry) == 0:
            continue
        total_time = dry["elapsed_min"].min()
        fabric = df["fabric_type"].iloc[0] if "fabric_type" in df.columns else "?"

        chk = [t for t in CHECKPOINTS if t < total_time]
        trues, preds, methods = [], [], []
        for t in chk:
            partial = df[df["elapsed_min"] <= t]
            pred, method = predict_remaining_time(partial, fallback)
            trues.append(total_time - t)
            preds.append(pred)
            methods.append(method)

        ax.plot(chk, trues, "k-", linewidth=2, label="True remaining")
        for t, p, m in zip(chk, preds, methods):
            if p is None:
                continue
            c = METHOD_COLORS.get(m, "grey")
            ax.scatter(t, p, color=c, s=40, zorder=3)
        for m, c in METHOD_COLORS.items():
            if c and m in methods:
                ax.scatter([], [], color=c, s=30, label=m)

        ax.set_title(f"Session {sid} [{fabric}] (total={total_time:.0f} min)", fontsize=9)
        ax.set_xlabel("Elapsed (min)")
        ax.set_ylabel("Remaining (min)")
        ax.legend(fontsize=6, loc="upper right")
        ax.grid(True, alpha=0.3)

    for j in range(i + 1, len(axes)):
        axes[j].set_visible(False)

    fig.suptitle("Task 2 — Mid-session remaining time predictions", fontsize=11)
    fig.tight_layout()
    path = os.path.join(PLOT_DIR, filename)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    print(f"Saved: {path}")


# ---------------------------------------------------------------------------
# Summary printers
# ---------------------------------------------------------------------------

def print_task2_summary(results_df: pd.DataFrame):
    valid = results_df.dropna(subset=["pred_remaining"])
    hk = valid[valid["session"].isin(HANDKERCHIEF_SESSIONS)]
    ts = valid[valid["session"].isin(TSHIRT_SESSIONS)]

    def _stats(g, label):
        if len(g) == 0:
            return
        errors = (g["pred_remaining"] - g["true_remaining"]).abs()
        print(f"  {label:<16}: MAE={errors.mean():.1f} min  RMSE={np.sqrt((errors**2).mean()):.1f} min  (N={len(g)})")

    print(f"\n{'='*60}")
    print("TASK 2 - Remaining time prediction")
    _stats(valid, "All sessions")
    _stats(hk, "Handkerchief")
    _stats(ts, "T-shirt")

    by_method = valid.groupby("method").apply(
        lambda g: (g["pred_remaining"] - g["true_remaining"]).abs().mean()
    ).sort_values()
    print(f"\n  MAE by method:")
    for m, v in by_method.items():
        print(f"    {m:<20}: {v:.1f} min")


def print_feasibility():
    print(f"\n{'='*60}")
    print("FEASIBILITY ASSESSMENT")
    print(f"{'='*60}")
    print("""
  HANDKERCHIEF:
    - 3 real + ~30 augmented sessions (all from same 3 sources)
    - Task 1 LOOCV: SVR MAE ~22 min, GP MAE ~27 min on 58-91 min targets
    - Task 2 (logistic fit): MAE ~20-50 min once active drying starts
    - Prototype quality: GOOD for academic demonstration

  T-SHIRT:
    - 1 real session only — LOOCV not possible
    - Task 1: model trained on augmented data; cannot validate generalization
    - Task 2: logistic curve fitting works self-adaptively per session
    - Needs at least 3 more real t-shirt sessions for Task 1 validation

  RECOMMENDATIONS FOR MORE DATA:
    - Handkerchief: 3-5 more sessions at different temp/humidity
      (e.g. near a fan, in sunlight, in a humid bathroom)
    - T-shirt: 3-5 more sessions minimum to enable LOOCV validation
    - Label each session with fabric type when collecting data
""")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    sessions = load_sessions()

    # Task 1
    print("=" * 60)
    print("TASK 1 - Total drying time LOOCV (per fabric class)")
    t1_results = loocv_all_classes(sessions)
    print_loocv_summary(t1_results)
    plot_task1_loocv(t1_results)

    # Task 2
    print("\n" + "=" * 60)
    print("TASK 2 - Mid-session remaining time")
    fallback = train_fallback_model(sessions)
    t2_results = evaluate_mid_session(sessions, checkpoints=CHECKPOINTS, fallback=fallback)
    print_task2_summary(t2_results)
    plot_task2_mid_session(sessions, fallback)

    print_feasibility()
    print(f"\nPlots saved to ./{PLOT_DIR}/")
