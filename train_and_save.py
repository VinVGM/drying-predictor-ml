"""
train_and_save.py
-----------------
Trains all production models and saves them to server/models/.

Run this once before starting the server:
    python train_and_save.py

Saves:
    server/models/model_handkerchief.joblib  — Task 1, Gradient Boosting
    server/models/model_tshirt.joblib        — Task 1, Gradient Boosting
    server/models/fallback_model.joblib      — Task 2 fallback (Ridge regression)
"""

import os
import sys
import joblib

# Ensure we can import from the repo root
sys.path.insert(0, os.path.dirname(__file__))

from preprocess import load_sessions
from model_total_time import train_final_models
from model_remaining_time import train_fallback_model

MODELS_DIR = os.path.join(os.path.dirname(__file__), "server", "models")


def main():
    os.makedirs(MODELS_DIR, exist_ok=True)

    print("Loading sessions (real + synthetic)...")
    sessions = load_sessions(include_synthetic=False)
    print(f"  Loaded {len(sessions)} real sessions.")

    print("\nTraining Task 1 models (Gradient Boosting, per fabric class)...")
    task1_models = train_final_models(sessions, model_name="Gradient Boosting")

    hk_path = os.path.join(MODELS_DIR, "model_handkerchief.joblib")
    ts_path  = os.path.join(MODELS_DIR, "model_tshirt.joblib")
    joblib.dump(task1_models["handkerchief"], hk_path)
    joblib.dump(task1_models["tshirt"],       ts_path)
    print(f"  Saved: {hk_path}")
    print(f"  Saved: {ts_path}")

    print("\nTraining Task 2 fallback model (Ridge regression)...")
    fallback = train_fallback_model(sessions)
    fb_path = os.path.join(MODELS_DIR, "fallback_model.joblib")
    joblib.dump(fallback, fb_path)
    print(f"  Saved: {fb_path}")

    print("\nAll models saved successfully.")
    print("You can now start the server:  cd server && uvicorn app:app --reload")


if __name__ == "__main__":
    main()
