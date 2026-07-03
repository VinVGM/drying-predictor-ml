"""
iot_client.py
-------------
AWS IoT Core MQTT subscriber using awsiotsdk.

Connects with mutual TLS (x.509 certificates) and calls on_message()
for every JSON payload received on the configured topic.
"""

import json
import logging
from typing import Callable

from awscrt import mqtt
from awsiot import mqtt_connection_builder

from config import (
    AWS_IOT_ENDPOINT,
    AWS_IOT_TOPIC,
    CERT_PATH,
    KEY_PATH,
    CA_PATH,
    CLIENT_ID,
)

logger = logging.getLogger(__name__)


class IoTClient:
    """
    Subscribes to AWS_IOT_TOPIC and forwards parsed JSON messages to on_message.

    Usage:
        client = IoTClient(on_message=session_manager.handle_reading)
        client.start()
        ...
        client.stop()
    """

    def __init__(self, on_message: Callable[[dict], None]):
        self._on_message = on_message
        self._connection = None
        self._connected = False

    def start(self):
        """Connect to AWS IoT Core and subscribe to the topic."""
        self._connection = mqtt_connection_builder.mtls_from_path(
            endpoint=AWS_IOT_ENDPOINT,
            cert_filepath=CERT_PATH,
            pri_key_filepath=KEY_PATH,
            ca_filepath=CA_PATH,
            client_id=CLIENT_ID,
            clean_session=True,
            keep_alive_secs=30,
            on_connection_interrupted=self._on_interrupted,
            on_connection_resumed=self._on_resumed,
        )

        logger.info("Connecting to AWS IoT Core: %s", AWS_IOT_ENDPOINT)
        connect_future = self._connection.connect()
        connect_future.result()   # blocks until connected
        self._connected = True
        logger.info("Connected. Subscribing to topic: %s", AWS_IOT_TOPIC)

        subscribe_future, _ = self._connection.subscribe(
            topic=AWS_IOT_TOPIC,
            qos=mqtt.QoS.AT_LEAST_ONCE,
            callback=self._on_mqtt_message,
        )
        subscribe_future.result()
        logger.info("Subscribed to %s", AWS_IOT_TOPIC)

    def stop(self):
        """Disconnect cleanly."""
        if self._connection and self._connected:
            logger.info("Disconnecting from AWS IoT Core...")
            disconnect_future = self._connection.disconnect()
            disconnect_future.result()
            self._connected = False
            logger.info("Disconnected.")

    @property
    def is_connected(self) -> bool:
        return self._connected

    # ------------------------------------------------------------------
    # Internal callbacks
    # ------------------------------------------------------------------

    def _on_mqtt_message(self, topic: str, payload: bytes, **kwargs):
        try:
            msg = json.loads(payload.decode("utf-8"))
            self._on_message(msg)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            logger.warning("Failed to parse MQTT payload: %s — %s", payload, exc)

    def _on_interrupted(self, connection, error, **kwargs):
        self._connected = False
        logger.warning("MQTT connection interrupted: %s", error)

    def _on_resumed(self, connection, return_code, session_present, **kwargs):
        self._connected = True
        logger.info("MQTT connection resumed (return_code=%s)", return_code)
