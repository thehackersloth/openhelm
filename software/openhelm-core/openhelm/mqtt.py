"""
MQTT client wrapper for OpenHelm.

Provides a simplified interface for MQTT operations with:
- Connection management
- Publish/subscribe helpers
- Topic builders
- JSON encoding/decoding
"""

import json
import logging
import ssl
import threading
import time
import uuid
from typing import Any, Callable, Dict, List, Optional, Union
from dataclasses import dataclass, field

import paho.mqtt.client as mqtt

from openhelm.config import MQTTConfig

logger = logging.getLogger(__name__)

# Type aliases
MessageCallback = Callable[[str, Any], None]
RawMessageCallback = Callable[[str, bytes], None]


@dataclass
class Message:
    """MQTT message container."""
    topic: str
    payload: Any
    qos: int = 0
    retain: bool = False
    timestamp: float = field(default_factory=time.time)


class TopicBuilder:
    """Helper for building MQTT topics."""

    def __init__(self, prefix: str = "openhelm"):
        self.prefix = prefix

    def node(self, node_id: str) -> str:
        """Build topic for a specific node."""
        return f"{self.prefix}/nodes/{node_id}"

    def sensor(self, node_id: str, sensor_type: str, sensor_id: str) -> str:
        """Build topic for sensor data."""
        return f"{self.prefix}/nodes/{node_id}/sensors/{sensor_type}/{sensor_id}"

    def status(self, node_id: str) -> str:
        """Build topic for node status."""
        return f"{self.prefix}/nodes/{node_id}/status"

    def command(self, node_id: str) -> str:
        """Build topic for commands to a node."""
        return f"{self.prefix}/nodes/{node_id}/command"

    def event(self, event_type: str) -> str:
        """Build topic for system events."""
        return f"{self.prefix}/events/{event_type}"

    def power(self, node_id: str, channel: str) -> str:
        """Build topic for power monitoring data."""
        return f"{self.prefix}/nodes/{node_id}/power/{channel}"

    def nmea(self, sentence_type: str) -> str:
        """Build topic for NMEA sentences."""
        return f"{self.prefix}/nmea/{sentence_type}"

    def signalk(self, path: str) -> str:
        """Build topic for Signal K data."""
        # Convert Signal K path to MQTT topic
        topic_path = path.replace(".", "/")
        return f"{self.prefix}/signalk/{topic_path}"


class MQTTClient:
    """
    MQTT client wrapper for OpenHelm.

    Provides simplified publish/subscribe with JSON support and automatic
    reconnection.
    """

    def __init__(
        self,
        config: Optional[MQTTConfig] = None,
        host: str = "localhost",
        port: int = 1883,
        client_id: Optional[str] = None,
        topic_prefix: str = "openhelm",
    ):
        """
        Initialize MQTT client.

        Args:
            config: MQTTConfig object (overrides other parameters)
            host: MQTT broker host
            port: MQTT broker port
            client_id: MQTT client ID (auto-generated if not provided)
            topic_prefix: Prefix for all topics
        """
        if config:
            self.host = config.host
            self.port = config.port
            self.client_id = config.client_id or f"openhelm-{uuid.uuid4().hex[:8]}"
            self.username = config.username
            self.password = config.password
            self.keepalive = config.keepalive
            self.tls = config.tls
            self.tls_ca_certs = config.tls_ca_certs
            self.tls_certfile = config.tls_certfile
            self.tls_keyfile = config.tls_keyfile
            self.topic_prefix = config.topic_prefix
        else:
            self.host = host
            self.port = port
            self.client_id = client_id or f"openhelm-{uuid.uuid4().hex[:8]}"
            self.username = None
            self.password = None
            self.keepalive = 60
            self.tls = False
            self.tls_ca_certs = None
            self.tls_certfile = None
            self.tls_keyfile = None
            self.topic_prefix = topic_prefix

        self.topics = TopicBuilder(self.topic_prefix)
        self._client: Optional[mqtt.Client] = None
        self._connected = threading.Event()
        self._subscriptions: Dict[str, List[MessageCallback]] = {}
        self._raw_subscriptions: Dict[str, List[RawMessageCallback]] = {}
        self._lock = threading.Lock()

    def connect(self, blocking: bool = True, timeout: float = 10.0) -> bool:
        """
        Connect to MQTT broker.

        Args:
            blocking: Wait for connection to complete
            timeout: Connection timeout in seconds

        Returns:
            True if connected successfully
        """
        self._client = mqtt.Client(
            client_id=self.client_id,
            protocol=mqtt.MQTTv311,
        )

        # Set callbacks
        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect
        self._client.on_message = self._on_message

        # Authentication
        if self.username:
            self._client.username_pw_set(self.username, self.password)

        # TLS configuration
        if self.tls:
            self._client.tls_set(
                ca_certs=self.tls_ca_certs,
                certfile=self.tls_certfile,
                keyfile=self.tls_keyfile,
                cert_reqs=ssl.CERT_REQUIRED,
                tls_version=ssl.PROTOCOL_TLS,
            )

        # Set last will
        self._client.will_set(
            f"{self.topic_prefix}/clients/{self.client_id}/status",
            json.dumps({"status": "offline"}),
            qos=1,
            retain=True,
        )

        try:
            self._client.connect(self.host, self.port, self.keepalive)
            self._client.loop_start()

            if blocking:
                if not self._connected.wait(timeout):
                    logger.error("Connection timeout")
                    return False

            return self._connected.is_set()

        except Exception as e:
            logger.error(f"Failed to connect to MQTT broker: {e}")
            return False

    def disconnect(self) -> None:
        """Disconnect from MQTT broker."""
        if self._client:
            # Publish offline status
            self.publish(
                f"{self.topic_prefix}/clients/{self.client_id}/status",
                {"status": "offline"},
                retain=True,
            )
            self._client.loop_stop()
            self._client.disconnect()
            self._connected.clear()

    def is_connected(self) -> bool:
        """Check if connected to broker."""
        return self._connected.is_set()

    def publish(
        self,
        topic: str,
        payload: Any,
        qos: int = 0,
        retain: bool = False,
        encode_json: bool = True,
    ) -> bool:
        """
        Publish a message to a topic.

        Args:
            topic: MQTT topic
            payload: Message payload (will be JSON encoded if encode_json=True)
            qos: Quality of service (0, 1, or 2)
            retain: Retain message on broker
            encode_json: Encode payload as JSON

        Returns:
            True if published successfully
        """
        if not self._client or not self._connected.is_set():
            logger.warning("Not connected to MQTT broker")
            return False

        try:
            if encode_json and not isinstance(payload, (bytes, str)):
                payload = json.dumps(payload)
            elif isinstance(payload, str):
                payload = payload.encode("utf-8")

            result = self._client.publish(topic, payload, qos=qos, retain=retain)
            return result.rc == mqtt.MQTT_ERR_SUCCESS

        except Exception as e:
            logger.error(f"Failed to publish message: {e}")
            return False

    def subscribe(
        self,
        topic: str,
        callback: MessageCallback,
        qos: int = 0,
        decode_json: bool = True,
    ) -> bool:
        """
        Subscribe to a topic with JSON decoding.

        Args:
            topic: MQTT topic (supports wildcards)
            callback: Function to call with (topic, decoded_payload)
            qos: Quality of service
            decode_json: Decode payload as JSON

        Returns:
            True if subscribed successfully
        """
        if decode_json:
            with self._lock:
                if topic not in self._subscriptions:
                    self._subscriptions[topic] = []
                self._subscriptions[topic].append(callback)
        else:
            with self._lock:
                if topic not in self._raw_subscriptions:
                    self._raw_subscriptions[topic] = []
                self._raw_subscriptions[topic].append(callback)

        if self._client and self._connected.is_set():
            result, _ = self._client.subscribe(topic, qos)
            return result == mqtt.MQTT_ERR_SUCCESS

        return True  # Will subscribe when connected

    def unsubscribe(self, topic: str) -> bool:
        """
        Unsubscribe from a topic.

        Args:
            topic: MQTT topic

        Returns:
            True if unsubscribed successfully
        """
        with self._lock:
            self._subscriptions.pop(topic, None)
            self._raw_subscriptions.pop(topic, None)

        if self._client:
            result, _ = self._client.unsubscribe(topic)
            return result == mqtt.MQTT_ERR_SUCCESS

        return True

    def publish_sensor(
        self,
        node_id: str,
        sensor_type: str,
        sensor_id: str,
        value: Any,
        unit: Optional[str] = None,
        **extra: Any,
    ) -> bool:
        """
        Publish sensor data with standard format.

        Args:
            node_id: Node identifier
            sensor_type: Type of sensor (temperature, humidity, etc.)
            sensor_id: Sensor identifier
            value: Sensor value
            unit: Unit of measurement
            **extra: Additional metadata

        Returns:
            True if published successfully
        """
        topic = self.topics.sensor(node_id, sensor_type, sensor_id)
        payload = {
            "value": value,
            "timestamp": time.time(),
            "sensor_type": sensor_type,
            "sensor_id": sensor_id,
        }
        if unit:
            payload["unit"] = unit
        payload.update(extra)

        return self.publish(topic, payload)

    def publish_status(
        self,
        node_id: str,
        status: str,
        **extra: Any,
    ) -> bool:
        """
        Publish node status.

        Args:
            node_id: Node identifier
            status: Status string (online, offline, error, etc.)
            **extra: Additional status information

        Returns:
            True if published successfully
        """
        topic = self.topics.status(node_id)
        payload = {
            "status": status,
            "timestamp": time.time(),
        }
        payload.update(extra)

        return self.publish(topic, payload, retain=True)

    def _on_connect(
        self,
        client: mqtt.Client,
        userdata: Any,
        flags: Dict[str, Any],
        rc: int,
    ) -> None:
        """Handle connection callback."""
        if rc == 0:
            logger.info(f"Connected to MQTT broker at {self.host}:{self.port}")
            self._connected.set()

            # Publish online status
            self.publish(
                f"{self.topic_prefix}/clients/{self.client_id}/status",
                {"status": "online", "timestamp": time.time()},
                retain=True,
            )

            # Resubscribe to topics
            with self._lock:
                for topic in self._subscriptions:
                    client.subscribe(topic)
                for topic in self._raw_subscriptions:
                    client.subscribe(topic)
        else:
            logger.error(f"Failed to connect to MQTT broker: rc={rc}")

    def _on_disconnect(
        self,
        client: mqtt.Client,
        userdata: Any,
        rc: int,
    ) -> None:
        """Handle disconnection callback."""
        self._connected.clear()
        if rc != 0:
            logger.warning(f"Unexpected disconnection from MQTT broker: rc={rc}")

    def _on_message(
        self,
        client: mqtt.Client,
        userdata: Any,
        msg: mqtt.MQTTMessage,
    ) -> None:
        """Handle incoming message."""
        topic = msg.topic
        payload = msg.payload

        # Check raw subscriptions
        with self._lock:
            for pattern, callbacks in self._raw_subscriptions.items():
                if mqtt.topic_matches_sub(pattern, topic):
                    for callback in callbacks:
                        try:
                            callback(topic, payload)
                        except Exception as e:
                            logger.error(f"Error in raw message callback: {e}")

            # Check JSON subscriptions
            for pattern, callbacks in self._subscriptions.items():
                if mqtt.topic_matches_sub(pattern, topic):
                    try:
                        decoded = json.loads(payload.decode("utf-8"))
                    except (json.JSONDecodeError, UnicodeDecodeError):
                        decoded = payload.decode("utf-8", errors="replace")

                    for callback in callbacks:
                        try:
                            callback(topic, decoded)
                        except Exception as e:
                            logger.error(f"Error in message callback: {e}")

    def __enter__(self) -> "MQTTClient":
        """Context manager entry."""
        self.connect()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit."""
        self.disconnect()
