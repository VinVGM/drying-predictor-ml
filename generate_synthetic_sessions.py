"""
generate_synthetic_sessions.py
-------------------------------
Generates physically-grounded synthetic drying sessions from scratch.

How the wetness sensor works (resistive rain sensor on cloth):
  - Cloth fully wet  → high conductance → LOW ADC value  (~1000-2000)
  - Cloth fully dry  → zero conductance → ADC saturates  → 4095
  - The ADC reading climbs slowly while the cloth is wet, then spikes
    rapidly to 4095 in the last phase of drying (S-curve / logistic shape)

Drying curve shape observed in real data:
  - Phase 1 (plateau):  cloth is saturated; sensor reading rises slowly
                        with noise. Can last 60-90% of total drying time.
  - Phase 2 (rapid rise): water mostly evaporated; sensor spikes 1500→4095
                          over ~15-30 minutes.

Two fabric classes are generated separately:
  - Handkerchief: 30 sessions, drying time 40-150 min
  - T-shirt:      30 sessions, drying time 300-900 min

Environmental model:
  - Temperature and drying time are negatively correlated
    (higher temp → faster evaporation → shorter drying time)
  - Humidity and drying time are positively correlated
    (higher humidity slows evaporation)
  - Drying time ∝ humidity^2 / temperature  (rough approximation)

Output: synthetic_sessions.csv (same column format as dataset.csv)

Run:
    python generate_synthetic_sessions.py
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta

RNG_SEED = 2026
WETNESS_DRY_ADC = 4095   # ADC saturation = fully dry

# ---------------------------------------------------------------------------
# Physics helpers
# ---------------------------------------------------------------------------

def _drying_time_from_env(temp: float, humidity: float, base_time: float) -> float:
    """
    Estimate drying time given temperature (°C) and relative humidity (%).
    Based on a simple evaporation-rate model:
        rate ∝ temp / humidity^1.5
    Calibrated so that (temp=26, humidity=75) → base_time.
    """
    ref_temp, ref_hum = 26.0, 75.0
    rate_ratio = (temp / ref_temp) / ((humidity / ref_hum) ** 1.5)
    return base_time / rate_ratio


def _logistic(t, k, t_mid):
    """Logistic sigmoid [0, 1]."""
    # Clip to avoid overflow
    x = np.clip(-k * (t - t_mid), -500, 500)
    return 1.0 / (1.0 + np.exp(x))


def _wetness_curve(
    t: np.ndarray,
    w_wet: float,       # ADC value when fully wet (start of session)
    total_time: float,  # time (min) when sensor should reach 4090
    rise_width: float,  # duration (min) of the rapid rise phase
    rng: np.random.Generator,
    noise_std: float = 40.0,
) -> np.ndarray:
    """
    Generate a realistic wetness ADC curve.

    Uses a single logistic from w_wet → 4095 with t_mid anchored so that
    the curve is guaranteed to reach 4090 (dry threshold) at exactly
    `total_time`, regardless of rise_width.

    Anchor formula:
        logistic(total_time) = 0.999
        => total_time - t_mid = log(999) / k   (≈ 6.91 / k)
        => t_mid = total_time - 6.91 / k

    This produces a flat plateau for most of the session (while the logistic
    is near 0) followed by a rapid rise in the last `rise_width` minutes —
    matching the S-curve shape observed in real sensor data.

    Parameters
    ----------
    t          : time array in minutes
    w_wet      : initial wetness ADC (fully soaked cloth)
    total_time : when the sensor should reach 4090 (dry threshold)
    rise_width : duration (min) of the rapid-rise phase — controls steepness
    rng        : numpy random Generator
    noise_std  : sensor noise std dev in ADC units
    """
    k = 8.0 / rise_width                       # steepness
    t_mid = total_time - np.log(999.0) / k     # anchored so curve hits 4090 at total_time

    # Ensure the plateau is visible: t_mid >= 30% of total_time
    t_mid = max(t_mid, total_time * 0.30)

    # Base curve: logistic from w_wet → 4095
    base = w_wet + (WETNESS_DRY_ADC - w_wet) * _logistic(t, k, t_mid)

    # Sensor noise: larger during wet phase, quieter near saturation
    dryness = np.clip((base - w_wet) / (WETNESS_DRY_ADC - w_wet), 0.0, 1.0)
    noise = rng.normal(0, noise_std, len(t)) * (1.0 - 0.8 * dryness)

    wetness = np.clip(base + noise, 0, WETNESS_DRY_ADC).round().astype(int)

    # Once any reading hits 4090+, keep it at 4095 (ADC saturation)
    for i in range(1, len(wetness)):
        if wetness[i - 1] >= WETNESS_DRY_ADC - 5:
            wetness[i:] = WETNESS_DRY_ADC
            break

    return wetness


def _temperature_series(
    t: np.ndarray,
    mean_temp: float,
    rng: np.random.Generator,
    variation: float = 0.4,  # std dev of slow drift
) -> np.ndarray:
    """Realistic indoor temperature: slow random walk around mean."""
    steps = rng.normal(0, 0.05, len(t))
    drift = np.cumsum(steps)
    # Pull back toward mean (Ornstein-Uhlenbeck style)
    drift = drift - drift.mean()
    drift = np.clip(drift, -variation * 3, variation * 3)
    temp = mean_temp + drift
    return np.round(temp, 1)


def _humidity_series(
    t: np.ndarray,
    mean_humidity: float,
    rng: np.random.Generator,
    drying_effect: float = -0.003,  # humidity drops slightly as cloth dries
    variation: float = 0.5,
) -> np.ndarray:
    """Indoor humidity: slow decline as water evaporates, with noise."""
    trend = mean_humidity + drying_effect * t
    steps = rng.normal(0, 0.08, len(t))
    drift = np.cumsum(steps)
    drift = drift - drift.mean()
    drift = np.clip(drift, -variation * 3, variation * 3)
    humidity = trend + drift
    humidity = np.clip(humidity, 30.0, 99.0)
    return np.round(humidity, 1)


# ---------------------------------------------------------------------------
# Session generator
# ---------------------------------------------------------------------------

def generate_session(
    session_id: str,
    fabric_type: str,
    total_drying_time: int,   # minutes
    mean_temp: float,
    mean_humidity: float,
    w_wet: float,             # initial wetness ADC
    rise_width: float,        # duration of rapid rise (minutes)
    rng: np.random.Generator,
    start_date: datetime,
) -> pd.DataFrame:
    """Build one synthetic session DataFrame in dataset.csv format."""

    # Run a bit beyond dry state so the session has DRY rows
    n_minutes = total_drying_time + rng.integers(5, 20)
    t = np.arange(0, n_minutes + 1)

    wetness = _wetness_curve(t, w_wet, total_drying_time, rise_width, rng)
    temperature = _temperature_series(t, mean_temp, rng)
    humidity = _humidity_series(t, mean_humidity, rng)

    # State: DRY once wetness is at saturation
    state = np.where(wetness >= WETNESS_DRY_ADC - 5, "DRY", "WET")
    # Once DRY, stays DRY
    first_dry = np.argmax(state == "DRY")
    if first_dry > 0:
        state[first_dry:] = "DRY"
    else:
        state[:] = "WET"  # never went dry (shouldn't happen)

    dry_state = state == "DRY"

    # Timestamps
    timestamps = [int((start_date + timedelta(minutes=int(m))).timestamp()) for m in t]
    iso_times = [(start_date + timedelta(minutes=int(m))).strftime("%Y-%m-%dT%H:%M:%S") for m in t]

    return pd.DataFrame({
        "device_id":   "esp32_indoor_drying_data_collection",
        "timestamp":   timestamps,
        "dry_state":   dry_state,
        "elapsed_min": t.astype(int),
        "humidity":    humidity,
        "iso_time":    iso_times,
        "session_id":  session_id,
        "state":       state,
        "temperature": temperature,
        "time_valid":  True,
        "wetness":     wetness,
    })


# ---------------------------------------------------------------------------
# Batch generators per fabric class
# ---------------------------------------------------------------------------

def generate_handkerchief_sessions(n: int = 30, rng: np.random.Generator = None) -> list[pd.DataFrame]:
    """
    Generate n synthetic handkerchief drying sessions.

    Parameter ranges based on real sessions (94, 1772878398, 1772884657):
      - Real drying times: 58-91 min
      - Real temperatures: 24.7-29.5°C
      - Real humidity: 69-83%
      - Real initial wetness: 1382-1921 ADC

    We extend the range slightly to give the model more variety.
    """
    if rng is None:
        rng = np.random.default_rng(RNG_SEED)

    sessions = []
    base_date = datetime(2026, 4, 1, 8, 0, 0)

    for i in range(n):
        # Sample environment
        mean_temp = rng.uniform(22.0, 34.0)
        mean_humidity = rng.uniform(55.0, 90.0)

        # Drying time: physically derived from env conditions
        # calibrated so (26°C, 75%) → ~75 min (midpoint of real sessions)
        base_time = _drying_time_from_env(mean_temp, mean_humidity, base_time=75.0)
        # Add ±20% natural variation (fabric thickness, initial wetness distribution)
        base_time *= rng.uniform(0.80, 1.20)
        total_drying_time = int(np.clip(base_time, 50, 160))

        # Initial wetness: handkerchief starts 1200-2000 ADC
        w_wet = rng.uniform(1200.0, 2000.0)

        # Rapid rise takes 15-30 min (matches real sessions: ~20 min)
        rise_width = rng.uniform(15.0, 30.0)

        sid = f"syn_hk_{i+1:03d}"
        start_date = base_date + timedelta(days=i)

        df = generate_session(
            session_id=sid,
            fabric_type="handkerchief",
            total_drying_time=total_drying_time,
            mean_temp=mean_temp,
            mean_humidity=mean_humidity,
            w_wet=w_wet,
            rise_width=rise_width,
            rng=rng,
            start_date=start_date,
        )
        df["fabric_type"] = "handkerchief"
        sessions.append(df)

    return sessions


def generate_tshirt_sessions(n: int = 30, rng: np.random.Generator = None) -> list[pd.DataFrame]:
    """
    Generate n synthetic t-shirt drying sessions.

    Based on the one real session (1772908908):
      - Real drying time: 667 min
      - Real temperature: 24.6°C avg (22-26°C)
      - Real humidity: 79.3% avg (76-81%)
      - Real initial wetness: 1265 ADC (min), around 2000-2500 at t=0

    T-shirts hold more water (heavier fabric) → longer drying time.
    Extended range: 250-900 min, covering indoor conditions.
    """
    if rng is None:
        rng = np.random.default_rng(RNG_SEED + 1)

    sessions = []
    base_date = datetime(2026, 5, 1, 8, 0, 0)

    for i in range(n):
        # T-shirt: typically cooler/more humid conditions (worn indoors)
        mean_temp = rng.uniform(21.0, 31.0)
        mean_humidity = rng.uniform(65.0, 92.0)

        # T-shirt base drying time longer than handkerchief.
        # Calibrated so (24.6°C, 79.3%) → ~580 min  (close to real session)
        base_time = _drying_time_from_env(mean_temp, mean_humidity, base_time=580.0)
        # ±25% variation for different fabric weight, initial water content
        base_time *= rng.uniform(0.75, 1.25)
        total_drying_time = int(np.clip(base_time, 200, 950))

        # T-shirt starts wetter: lower ADC (more conductive)
        w_wet = rng.uniform(900.0, 2500.0)

        # Rise width longer for t-shirt (more water to evaporate): 40-80 min
        rise_width = rng.uniform(40.0, 80.0)

        sid = f"syn_ts_{i+1:03d}"
        start_date = base_date + timedelta(days=i // 2)  # 2 sessions per day

        df = generate_session(
            session_id=sid,
            fabric_type="tshirt",
            total_drying_time=total_drying_time,
            mean_temp=mean_temp,
            mean_humidity=mean_humidity,
            w_wet=w_wet,
            rise_width=rise_width,
            rng=rng,
            start_date=start_date,
        )
        df["fabric_type"] = "tshirt"
        sessions.append(df)

    return sessions


# ---------------------------------------------------------------------------
# Save and inspect
# ---------------------------------------------------------------------------

def save_synthetic_sessions(sessions: list[pd.DataFrame], path: str = "synthetic_sessions.csv"):
    combined = pd.concat(sessions, ignore_index=True)
    combined.to_csv(path, index=False)
    print(f"Saved {len(sessions)} sessions ({len(combined)} rows) to {path}")
    return combined


def print_summary(sessions: list[pd.DataFrame], label: str):
    print(f"\n=== {label} ({len(sessions)} sessions) ===")
    print(f"  {'session_id':<18} {'drying_min':>10} {'temp_mean':>10} {'hum_mean':>10} {'w_wet':>8}")
    for df in sessions:
        dry = df[df["state"] == "DRY"]
        t_dry = dry["elapsed_min"].min() if len(dry) > 0 else "?"
        w_wet = df["wetness"].iloc[0]
        print(
            f"  {df['session_id'].iloc[0]:<18} "
            f"{str(t_dry):>10} "
            f"{df['temperature'].mean():>10.1f} "
            f"{df['humidity'].mean():>10.1f} "
            f"{w_wet:>8}"
        )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    rng = np.random.default_rng(RNG_SEED)

    print("Generating synthetic handkerchief sessions...")
    hk_sessions = generate_handkerchief_sessions(n=30, rng=rng)

    print("Generating synthetic t-shirt sessions...")
    ts_sessions = generate_tshirt_sessions(n=30, rng=rng)

    print_summary(hk_sessions, "HANDKERCHIEF")
    print_summary(ts_sessions, "T-SHIRT")

    save_synthetic_sessions(hk_sessions + ts_sessions, "synthetic_sessions.csv")

    # Quick validation plot
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import os

    os.makedirs("plots", exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    for ax, sessions, label, color in [
        (axes[0], hk_sessions, "Handkerchief (synthetic)", "steelblue"),
        (axes[1], ts_sessions, "T-shirt (synthetic)", "tomato"),
    ]:
        for df in sessions:
            ax.plot(df["elapsed_min"], df["wetness"], color=color, alpha=0.25, linewidth=0.8)
        ax.axhline(4095, color="green", linestyle="--", linewidth=1, label="Dry threshold")
        ax.set_title(label)
        ax.set_xlabel("Elapsed (min)")
        ax.set_ylabel("Wetness (ADC)")
        ax.legend()
        ax.grid(True, alpha=0.3)

    fig.suptitle("Synthetic drying curves", fontsize=12)
    fig.tight_layout()
    fig.savefig("plots/synthetic_curves.png", dpi=150)
    plt.close(fig)
    print("Saved: plots/synthetic_curves.png")
