"""
config.py
---------
AWS IoT and server configuration.

Fill in your AWS values before running the server.
Cert files go in server/certs/ (gitignored).
"""

import os

# ---------------------------------------------------------------------------
# AWS IoT Core
# ---------------------------------------------------------------------------

# Find your endpoint: AWS IoT Console -> Settings -> Device data endpoint
AWS_IOT_ENDPOINT = "YOUR_AWS_IOT_ENDPOINT"

# The MQTT topic your ESP32 publishes to
AWS_IOT_TOPIC = "indoor/drying/data"

# Paths to TLS certificate files (relative to server/ directory)
_HERE = os.path.dirname(__file__)
CERT_PATH = os.path.join(_HERE, "certs", "device.pem.crt")
KEY_PATH  = os.path.join(_HERE, "certs", "private.pem.key")
CA_PATH   = os.path.join(_HERE, "certs", "root-CA.pem")

# MQTT client ID (must be unique per connection)
CLIENT_ID = "drying-predictor-server"

# ---------------------------------------------------------------------------
# Prediction settings
# ---------------------------------------------------------------------------

# Minimum readings before any prediction is attempted
MIN_READINGS_FOR_PREDICTION = 5

# Readings needed before Task 1 (total-time) prediction is attempted
WINDOW_MIN = 15

# Default fabric type if user has not called POST /session/fabric
DEFAULT_FABRIC = "handkerchief"   # "handkerchief" | "tshirt"

# ---------------------------------------------------------------------------
# Continuous learning
# ---------------------------------------------------------------------------

# Path to the SQLite database for persisting session readings
import os as _os
SQLITE_PATH = _os.path.join(_os.path.dirname(__file__), "sessions.db")

# Set to False to disable automatic retraining after each completed session
AUTO_RETRAIN = True

# A session must be at least this long (minutes) to be used for retraining
MIN_SESSION_DURATION_MIN = 30

# ---------------------------------------------------------------------------
# Server
# ---------------------------------------------------------------------------

SERVER_PORT = 8000
