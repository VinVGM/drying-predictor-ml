"""
generate_regression_plots.py
---------------------------
Generate regression-focused visualizations:
1. Residual plots (predicted vs actual with error margins)
2. Error distribution by model (histogram + box plots)
"""

import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error

from preprocess import load_sessions, COMPLETE_SESSIONS, FABRIC_TYPE
from model_total_time import (
    loocv_all_classes,
    build_dataset,
    extract_early_features,
    get_drying_time,
    get_models,
    HANDKERCHIEF_SESSIONS,
    TSHIRT_SESSIONS,
)

PLOT_DIR = "plots"
os.makedirs(PLOT_DIR, exist_ok=True)


# ============================================================================
# Chart 1: Residual Plot (Predicted vs Actual with Error Distribution)
# ============================================================================

def plot_residuals_by_model(sessions: dict):
    """
    Plot residuals (predicted - actual) vs actual drying time, colored by model.
    Shows how each model's errors vary across the range of drying times.
    """
    results_df = loocv_all_classes(sessions)
    
    if results_df is None or len(results_df) == 0:
        print("No results to plot.")
        return
    
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    
    # Process each fabric class separately
    for ax_idx, fabric in enumerate(["handkerchief", "tshirt"]):
        ax = axes[ax_idx]
        sub = results_df[results_df["fabric"] == fabric]
        
        if len(sub) == 0:
            continue
        
        models = sub["model"].unique()
        colors = plt.cm.tab10(np.linspace(0, 1, len(models)))
        
        # Plot each model as a separate scatter series
        for model, color in zip(models, colors):
            m = sub[sub["model"] == model]
            ax.scatter(m["true"], m["error"], label=model, color=color, s=80, alpha=0.7, edgecolors='black', linewidth=0.5)
        
        # Reference lines
        ax.axhline(y=0, color='black', linestyle='--', linewidth=1, alpha=0.5, label='Perfect (zero error)')
        ax.axhline(y=10, color='red', linestyle=':', linewidth=0.8, alpha=0.4, label='±10 min tolerance')
        ax.axhline(y=-10, color='red', linestyle=':', linewidth=0.8, alpha=0.4)
        
        # Formatting
        ax.set_xlabel('Actual Drying Time (min)', fontsize=11, fontweight='bold')
        ax.set_ylabel('Prediction Error (min)', fontsize=11, fontweight='bold')
        ax.set_title(f'Residual Plot — {fabric.upper()}', fontsize=12, fontweight='bold')
        ax.legend(fontsize=7, loc='best')
        ax.grid(True, alpha=0.3)
        ax.set_ylim([-150, 150])
    
    fig.suptitle('Regression Residuals: Error Distribution Across Models', fontsize=13, fontweight='bold', y=1.00)
    fig.tight_layout()
    
    path = os.path.join(PLOT_DIR, "residual_analysis.png")
    fig.savefig(path, dpi=150, bbox_inches='tight')
    plt.close(fig)
    print(f"✓ Saved: {path}")


# ============================================================================
# Chart 2: Error Distribution by Model (Box Plot + Histogram)
# ============================================================================

def plot_error_distribution_by_model(sessions: dict):
    """
    Compare error distributions across all models.
    Uses box plots for statistical summary and a violin plot overlay for density.
    """
    results_df = loocv_all_classes(sessions)
    
    if results_df is None or len(results_df) == 0:
        print("No results to plot.")
        return
    
    # Prepare data: absolute error per model
    results_df['abs_error'] = results_df['error'].abs()
    
    fig, axes = plt.subplots(2, 1, figsize=(12, 10))
    
    # ---- Top Plot: Box Plot by Model ----
    ax_box = axes[0]
    
    models = results_df['model'].unique()
    model_order = sorted(models)  # Alphabetical order
    
    # Separate by fabric for side-by-side comparison
    hk_data = []
    ts_data = []
    hk_labels = []
    ts_labels = []
    
    for model in model_order:
        hk = results_df[(results_df['model'] == model) & (results_df['fabric'] == 'handkerchief')]['abs_error']
        ts = results_df[(results_df['model'] == model) & (results_df['fabric'] == 'tshirt')]['abs_error']
        
        if len(hk) > 0:
            hk_data.append(hk)
            hk_labels.append(model)
        if len(ts) > 0:
            ts_data.append(ts)
            ts_labels.append(model)
    
    # Plot positions
    positions_hk = np.arange(len(hk_labels)) * 2.5
    positions_ts = positions_hk + 1.0
    
    bp_hk = ax_box.boxplot(hk_data, positions=positions_hk, widths=0.6, patch_artist=True,
                             showmeans=True)
    bp_ts = ax_box.boxplot(ts_data, positions=positions_ts, widths=0.6, patch_artist=True,
                             showmeans=True)
    
    # Color coding
    for patch in bp_hk['boxes']:
        patch.set_facecolor('lightblue')
        patch.set_alpha(0.7)
    for patch in bp_ts['boxes']:
        patch.set_facecolor('lightcoral')
        patch.set_alpha(0.7)
    
    # Add legend proxy
    from matplotlib.patches import Patch
    legend_elements = [Patch(facecolor='lightblue', alpha=0.7, label='Handkerchief'),
                      Patch(facecolor='lightcoral', alpha=0.7, label='T-Shirt')]
    ax_box.legend(handles=legend_elements, fontsize=10, loc='upper right')
    
    ax_box.set_ylabel('Absolute Error (min)', fontsize=11, fontweight='bold')
    ax_box.set_title('Error Distribution by Model (Box Plot Comparison)', fontsize=12, fontweight='bold')
    ax_box.grid(True, alpha=0.3, axis='y')
    
    # Set x-axis ticks and labels
    all_positions = np.concatenate([positions_hk, positions_ts])
    all_labels = []
    for i, model in enumerate(hk_labels):
        all_labels.append(model)
        all_labels.append('')
    ax_box.set_xticks(positions_hk)
    ax_box.set_xticklabels(hk_labels, rotation=45, ha='right')
    
    # ---- Bottom Plot: MAE and RMSE Summary ----
    ax_bar = axes[1]
    
    # Calculate MAE and RMSE per model per fabric
    summary_data = []
    for fabric in ['handkerchief', 'tshirt']:
        for model in model_order:
            subset = results_df[(results_df['model'] == model) & (results_df['fabric'] == fabric)]
            if len(subset) > 0:
                mae = subset['abs_error'].mean()
                rmse = np.sqrt((subset['error'] ** 2).mean())
                summary_data.append({
                    'model': model,
                    'fabric': fabric,
                    'mae': mae,
                    'rmse': rmse,
                })
    
    summary_df = pd.DataFrame(summary_data)
    
    # Create grouped bar chart
    x = np.arange(len(model_order))
    width = 0.35
    
    hk_mae = [summary_df[(summary_df['model'] == m) & (summary_df['fabric'] == 'handkerchief')]['mae'].values[0] 
              if len(summary_df[(summary_df['model'] == m) & (summary_df['fabric'] == 'handkerchief')]) > 0 else 0 
              for m in model_order]
    ts_mae = [summary_df[(summary_df['model'] == m) & (summary_df['fabric'] == 'tshirt')]['mae'].values[0]
              if len(summary_df[(summary_df['model'] == m) & (summary_df['fabric'] == 'tshirt')]) > 0 else 0 
              for m in model_order]
    
    bars1 = ax_bar.bar(x - width/2, hk_mae, width, label='Handkerchief MAE', color='steelblue', alpha=0.8)
    bars2 = ax_bar.bar(x + width/2, ts_mae, width, label='T-Shirt MAE', color='coral', alpha=0.8)
    
    # Add value labels on bars
    for bars in [bars1, bars2]:
        for bar in bars:
            height = bar.get_height()
            if height > 0:
                ax_bar.text(bar.get_x() + bar.get_width()/2., height,
                           f'{height:.1f}', ha='center', va='bottom', fontsize=8)
    
    ax_bar.set_ylabel('Mean Absolute Error (min)', fontsize=11, fontweight='bold')
    ax_bar.set_title('MAE Comparison: Handkerchief vs T-Shirt', fontsize=12, fontweight='bold')
    ax_bar.set_xticks(x)
    ax_bar.set_xticklabels(model_order, rotation=45, ha='right')
    ax_bar.legend(fontsize=10)
    ax_bar.grid(True, alpha=0.3, axis='y')
    
    fig.suptitle('Regression Error Distribution Analysis', fontsize=13, fontweight='bold', y=0.995)
    fig.tight_layout()
    
    path = os.path.join(PLOT_DIR, "error_distribution.png")
    fig.savefig(path, dpi=150, bbox_inches='tight')
    plt.close(fig)
    print(f"✓ Saved: {path}")


# ============================================================================
# Main
# ============================================================================

if __name__ == "__main__":
    print("Loading sessions...")
    sessions = load_sessions()
    
    print("\nGenerating Chart 1: Residual Analysis")
    plot_residuals_by_model(sessions)
    
    print("\nGenerating Chart 2: Error Distribution by Model")
    plot_error_distribution_by_model(sessions)
    
    print("\n✓ All regression visualization charts generated.")
