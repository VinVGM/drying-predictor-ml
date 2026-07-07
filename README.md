# IoT Cloth Drying Time Predictor

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=fff)](https://python.org)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikit-learn&logoColor=fff)](https://scikit-learn.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=fff)](https://fastapi.tiangolo.com)
[![Next.js](https://img.shields.io/badge/Next.js-000000?logo=next.js&logoColor=fff)](https://nextjs.org)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=fff)](https://typescriptlang.org)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?logo=tailwindcss&logoColor=fff)](https://tailwindcss.com)
[![AWS IoT](https://img.shields.io/badge/AWS_IoT-FF9900?logo=amazonwebservices&logoColor=fff)](https://aws.amazon.com/iot)
[![ESP32](https://img.shields.io/badge/ESP32-E7352C?logo=espressif&logoColor=fff)](https://espressif.com)
[![MQTT](https://img.shields.io/badge/MQTT-660066?logo=mqtt&logoColor=fff)](https://mqtt.org)
[![Pandas](https://img.shields.io/badge/Pandas-150458?logo=pandas&logoColor=fff)](https://pandas.pydata.org)

ML-powered system that predicts cloth drying time using an ESP32 sensor node, AWS IoT Core, and a Python FastAPI backend with a Next.js dashboard.

![Drying predictor overview](drying.jpeg)

## Architecture

```
ESP32 (DHT22 + wetness sensor, every 60s)
  → AWS IoT Core MQTT
    → FastAPI server → ML prediction
      → Next.js dashboard (SWR polling)
```

- **Task 1** — Predict total drying time from the first 15 minutes (Gradient Boosting)
- **Task 2** — Predict remaining time at any mid-session point (logistic curve / rate extrapolation / Ridge fallback)

## Project Structure

```
drying-predictor-ml/
├── preprocess.py                 # Data cleaning, interpolation, feature engineering
├── augment.py                    # Time-scale real sessions for data augmentation
├── generate_synthetic_sessions.py# Physics-based S-curve synthetic data generation
├── model_total_time.py           # Task 1: total drying time prediction
├── model_remaining_time.py       # Task 2: remaining time prediction
├── train_and_save.py             # Train and serialize production models
├── analysis.py                   # Exploratory data analysis
├── evaluate.py                   # LOOCV evaluation
├── dataset.csv                   # Real sensor readings
│
├── server/
│   ├── app.py                    # FastAPI endpoints
│   ├── config.py                 # AWS IoT & server configuration
│   ├── iot_client.py             # MQTT subscriber (mutual TLS)
│   ├── session_manager.py        # Thread-safe session buffer
│   ├── predictor.py              # ML model inference
│   ├── data_store.py             # SQLite persistence
│   └── retrainer.py              # Background auto-retraining
│
├── frontend/                     # Next.js 16 dashboard
│   └── app/page.tsx              # SWR-polled real-time UI
│
└── esp32/
    └── data_collector.ino        # ESP32 firmware
```

## Quick Start

### 1. Train ML models

```bash
pip install -r requirements.txt
python train_and_save.py
```

### 2. Configure and start the server

```bash
cd server
# Edit config.py with your AWS IoT endpoint
# Place TLS certs in server/certs/
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

### 3. Start the frontend

```bash
cd frontend
npm install
npm run dev   # http://localhost:3000
```

### 4. Flash the ESP32

Open `esp32/data_collector.ino` in Arduino IDE, fill in your WiFi credentials and AWS IoT certificate content, then upload.

## ML Approach

| Task | Target | Features | Model |
|------|--------|----------|-------|
| 1 | Total drying time | mean_THR, initial wetness, mean drying rate | Gradient Boosting (per fabric class) |
| 2 | Remaining time | wetness_norm, drying_rate, temp_humidity_ratio | 3-stage heuristic + Ridge fallback |

Fabric classes (handkerchief vs t-shirt) are trained independently.
