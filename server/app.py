"""
app.py
------
FastAPI application for the drying predictor server.

Endpoints:
    GET  /status             — server health + connection state
    GET  /prediction         — latest prediction for the current session
    GET  /session/current    — session metadata + last 10 raw readings
    POST /session/fabric     — set fabric type ("handkerchief" | "tshirt")

Run:
    cd server
    uvicorn app:app --host 0.0.0.0 --port 8000 --reload
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from predictor import Predictor
from session_manager import SessionManager
from iot_client import IoTClient
from data_store import DataStore
from retrainer import Retrainer
from config import AUTO_RETRAIN

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Global singletons (created once, shared across requests)
# ---------------------------------------------------------------------------

predictor = Predictor()
session_manager: SessionManager | None = None
iot_client: IoTClient | None = None
data_store: DataStore | None = None
retrainer: Retrainer | None = None


# ---------------------------------------------------------------------------
# Lifespan — startup / shutdown
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    global session_manager, iot_client, data_store, retrainer

    # Startup
    logger.info("Loading ML models...")
    predictor.load()
    logger.info("Models loaded.")

    logger.info("Initialising data store...")
    data_store = DataStore()
    logger.info("Data store ready.")

    active_retrainer = None
    if AUTO_RETRAIN:
        active_retrainer = Retrainer(data_store, predictor)
        retrainer = active_retrainer
        logger.info("Auto-retraining enabled.")
    else:
        logger.info("Auto-retraining disabled (AUTO_RETRAIN=False in config).")

    session_manager = SessionManager(predictor, data_store=data_store, retrainer=active_retrainer)

    iot_client = IoTClient(on_message=session_manager.handle_reading)
    try:
        iot_client.start()
    except Exception as exc:
        logger.error("Failed to connect to AWS IoT Core: %s", exc)
        logger.warning("Server running WITHOUT MQTT connection — predictions will not update.")

    yield  # ← server is running

    # Shutdown
    if iot_client:
        iot_client.stop()


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Drying Predictor API",
    description="Real-time cloth drying time prediction from ESP32 sensor data.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # restrict to frontend origin in production
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------

class FabricRequest(BaseModel):
    fabric_type: str   # "handkerchief" | "tshirt"


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/status")
def get_status():
    """Server health check."""
    sm_status = session_manager.get_status() if session_manager else {}
    return {
        "status":          "ok",
        "mqtt_connected":  iot_client.is_connected if iot_client else False,
        "model_loaded":    predictor.is_loaded,
        "session_id":      sm_status.get("session_id"),
        "readings_count":  sm_status.get("readings_count", 0),
        "last_updated":    sm_status.get("last_updated"),
    }


@app.get("/prediction")
def get_prediction():
    """Latest prediction for the current drying session."""
    if session_manager is None:
        raise HTTPException(status_code=503, detail="Server not fully initialised.")

    session = session_manager.get_current_session()
    prediction = session_manager.get_prediction()

    return {
        "session_id":      session["session_id"],
        "fabric_type":     session["fabric_type"],
        "elapsed_min":     prediction.get("elapsed_min") if prediction else None,
        "current_wetness": session["current_wetness"],
        "current_state":   session["current_state"],
        "prediction":      prediction,
        "readings_count":  session["readings_count"],
        "last_updated":    (
            session_manager.get_status().get("last_updated")
        ),
    }


@app.get("/session/current")
def get_current_session():
    """Session metadata and the last 10 raw sensor readings."""
    if session_manager is None:
        raise HTTPException(status_code=503, detail="Server not fully initialised.")
    return session_manager.get_current_session()


@app.get("/retrain/status")
def get_retrain_status():
    """Continuous learning status: last retrain time, session count, MAE."""
    if retrainer is None:
        return {
            "auto_retrain": False,
            "retrain_in_progress": False,
            "last_retrain_at": None,
            "last_retrain_session": None,
            "last_mae": None,
            "last_error": None,
            "sessions_in_db": data_store.count_complete_sessions() if data_store else 0,
        }
    status = retrainer.get_status()
    status["auto_retrain"] = True
    return status


@app.post("/session/fabric")
def set_fabric(body: FabricRequest):
    """Set the fabric type for the current (or next) session."""
    allowed = {"handkerchief", "tshirt"}
    if body.fabric_type not in allowed:
        raise HTTPException(
            status_code=422,
            detail=f"fabric_type must be one of {sorted(allowed)}",
        )
    if session_manager is None:
        raise HTTPException(status_code=503, detail="Server not fully initialised.")
    session_manager.set_fabric_type(body.fabric_type)
    return {"status": "ok", "fabric_type": body.fabric_type}
