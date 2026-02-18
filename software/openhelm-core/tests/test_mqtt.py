"""
Tests for OpenHelm MQTT client.

These tests cover the MQTT client wrapper functionality including:
- Topic building
- Message encoding/decoding
- Connection handling
"""

import json
import time
from unittest.mock import MagicMock, patch

import pytest

from openhelm.mqtt import MQTTClient, TopicBuilder, Message
from openhelm.config import MQTTConfig


class TestTopicBuilder:
    """Tests for TopicBuilder class."""

    def test_default_prefix(self):
        """Test default topic prefix."""
        builder = TopicBuilder()
        assert builder.prefix == "openhelm"

    def test_custom_prefix(self):
        """Test custom topic prefix."""
        builder = TopicBuilder("myboat")
        assert builder.prefix == "myboat"

    def test_node_topic(self):
        """Test node topic building."""
        builder = TopicBuilder("openhelm")
        topic = builder.node("nav-node-1")
        assert topic == "openhelm/nodes/nav-node-1"

    def test_sensor_topic(self):
        """Test sensor topic building."""
        builder = TopicBuilder("openhelm")
        topic = builder.sensor("nav-node-1", "temperature", "cabin-temp")
        assert topic == "openhelm/nodes/nav-node-1/sensors/temperature/cabin-temp"

    def test_status_topic(self):
        """Test status topic building."""
        builder = TopicBuilder("openhelm")
        topic = builder.status("nav-node-1")
        assert topic == "openhelm/nodes/nav-node-1/status"

    def test_command_topic(self):
        """Test command topic building."""
        builder = TopicBuilder("openhelm")
        topic = builder.command("nav-node-1")
        assert topic == "openhelm/nodes/nav-node-1/command"

    def test_event_topic(self):
        """Test event topic building."""
        builder = TopicBuilder("openhelm")
        topic = builder.event("anchor_alarm")
        assert topic == "openhelm/events/anchor_alarm"

    def test_power_topic(self):
        """Test power topic building."""
        builder = TopicBuilder("openhelm")
        topic = builder.power("power-node", "battery_main")
        assert topic == "openhelm/nodes/power-node/power/battery_main"

    def test_nmea_topic(self):
        """Test NMEA topic building."""
        builder = TopicBuilder("openhelm")
        topic = builder.nmea("GGA")
        assert topic == "openhelm/nmea/GGA"

    def test_signalk_topic(self):
        """Test Signal K topic building."""
        builder = TopicBuilder("openhelm")
        topic = builder.signalk("navigation.position.latitude")
        assert topic == "openhelm/signalk/navigation/position/latitude"


class TestMessage:
    """Tests for Message dataclass."""

    def test_message_creation(self):
        """Test creating a message."""
        msg = Message(
            topic="test/topic",
            payload={"value": 42},
            qos=1,
            retain=True,
        )
        assert msg.topic == "test/topic"
        assert msg.payload == {"value": 42}
        assert msg.qos == 1
        assert msg.retain is True
        assert msg.timestamp > 0

    def test_message_defaults(self):
        """Test message default values."""
        msg = Message(topic="test/topic", payload="data")
        assert msg.qos == 0
        assert msg.retain is False


class TestMQTTClientInit:
    """Tests for MQTTClient initialization."""

    def test_default_init(self):
        """Test default initialization."""
        client = MQTTClient()
        assert client.host == "localhost"
        assert client.port == 1883
        assert client.client_id.startswith("openhelm-")
        assert client.topic_prefix == "openhelm"

    def test_custom_init(self):
        """Test custom initialization."""
        client = MQTTClient(
            host="mqtt.example.com",
            port=8883,
            client_id="my-client",
            topic_prefix="myboat",
        )
        assert client.host == "mqtt.example.com"
        assert client.port == 8883
        assert client.client_id == "my-client"
        assert client.topic_prefix == "myboat"

    def test_config_init(self):
        """Test initialization from config."""
        config = MQTTConfig(
            host="broker.local",
            port=1884,
            username="user",
            password="pass",
            topic_prefix="vessel",
        )
        client = MQTTClient(config=config)
        assert client.host == "broker.local"
        assert client.port == 1884
        assert client.username == "user"
        assert client.password == "pass"
        assert client.topic_prefix == "vessel"

    def test_topics_builder_available(self):
        """Test that topics builder is available."""
        client = MQTTClient(topic_prefix="myboat")
        assert client.topics.prefix == "myboat"
        assert client.topics.sensor("n1", "temp", "s1") == "myboat/nodes/n1/sensors/temp/s1"


class TestMQTTClientConnection:
    """Tests for MQTTClient connection handling."""

    @patch("openhelm.mqtt.mqtt.Client")
    def test_connect_success(self, mock_mqtt_client):
        """Test successful connection."""
        mock_instance = MagicMock()
        mock_mqtt_client.return_value = mock_instance

        client = MQTTClient()

        # Simulate successful connection callback
        def trigger_connect(*args, **kwargs):
            # Get the on_connect callback and call it
            on_connect = mock_instance.on_connect
            if on_connect:
                on_connect(mock_instance, None, {}, 0)

        mock_instance.connect.side_effect = trigger_connect
        mock_instance.loop_start.return_value = None

        result = client.connect(blocking=True, timeout=1.0)

        assert result is True
        mock_instance.connect.assert_called_once()
        mock_instance.loop_start.assert_called_once()

    @patch("openhelm.mqtt.mqtt.Client")
    def test_connect_timeout(self, mock_mqtt_client):
        """Test connection timeout."""
        mock_instance = MagicMock()
        mock_mqtt_client.return_value = mock_instance

        client = MQTTClient()

        # Don't trigger on_connect callback
        result = client.connect(blocking=True, timeout=0.1)

        assert result is False

    @patch("openhelm.mqtt.mqtt.Client")
    def test_disconnect(self, mock_mqtt_client):
        """Test disconnection."""
        mock_instance = MagicMock()
        mock_mqtt_client.return_value = mock_instance

        client = MQTTClient()
        client._client = mock_instance
        client._connected.set()

        client.disconnect()

        mock_instance.loop_stop.assert_called_once()
        mock_instance.disconnect.assert_called_once()


class TestMQTTClientPublish:
    """Tests for MQTTClient publish functionality."""

    @patch("openhelm.mqtt.mqtt.Client")
    def test_publish_json(self, mock_mqtt_client):
        """Test publishing JSON data."""
        mock_instance = MagicMock()
        mock_mqtt_client.return_value = mock_instance
        mock_instance.publish.return_value = MagicMock(rc=0)

        client = MQTTClient()
        client._client = mock_instance
        client._connected.set()

        data = {"temperature": 25.5, "humidity": 60}
        result = client.publish("test/topic", data)

        assert result is True
        mock_instance.publish.assert_called_once()
        call_args = mock_instance.publish.call_args
        assert call_args[0][0] == "test/topic"
        assert json.loads(call_args[0][1]) == data

    @patch("openhelm.mqtt.mqtt.Client")
    def test_publish_raw_string(self, mock_mqtt_client):
        """Test publishing raw string."""
        mock_instance = MagicMock()
        mock_mqtt_client.return_value = mock_instance
        mock_instance.publish.return_value = MagicMock(rc=0)

        client = MQTTClient()
        client._client = mock_instance
        client._connected.set()

        result = client.publish("test/topic", "raw data", encode_json=False)

        assert result is True
        call_args = mock_instance.publish.call_args
        assert call_args[0][1] == b"raw data"

    @patch("openhelm.mqtt.mqtt.Client")
    def test_publish_sensor_data(self, mock_mqtt_client):
        """Test publishing sensor data with helper."""
        mock_instance = MagicMock()
        mock_mqtt_client.return_value = mock_instance
        mock_instance.publish.return_value = MagicMock(rc=0)

        client = MQTTClient()
        client._client = mock_instance
        client._connected.set()

        result = client.publish_sensor(
            node_id="node1",
            sensor_type="temperature",
            sensor_id="cabin",
            value=22.5,
            unit="C",
            location="main_cabin",
        )

        assert result is True
        call_args = mock_instance.publish.call_args
        topic = call_args[0][0]
        payload = json.loads(call_args[0][1])

        assert topic == "openhelm/nodes/node1/sensors/temperature/cabin"
        assert payload["value"] == 22.5
        assert payload["unit"] == "C"
        assert payload["sensor_type"] == "temperature"
        assert payload["sensor_id"] == "cabin"
        assert payload["location"] == "main_cabin"
        assert "timestamp" in payload

    @patch("openhelm.mqtt.mqtt.Client")
    def test_publish_status(self, mock_mqtt_client):
        """Test publishing node status."""
        mock_instance = MagicMock()
        mock_mqtt_client.return_value = mock_instance
        mock_instance.publish.return_value = MagicMock(rc=0)

        client = MQTTClient()
        client._client = mock_instance
        client._connected.set()

        result = client.publish_status(
            node_id="node1",
            status="online",
            uptime=3600,
        )

        assert result is True
        call_args = mock_instance.publish.call_args
        topic = call_args[0][0]
        payload = json.loads(call_args[0][1])

        assert topic == "openhelm/nodes/node1/status"
        assert payload["status"] == "online"
        assert payload["uptime"] == 3600
        assert "timestamp" in payload
        assert call_args[1]["retain"] is True

    def test_publish_not_connected(self):
        """Test publishing when not connected."""
        client = MQTTClient()
        result = client.publish("test/topic", {"data": 1})
        assert result is False


class TestMQTTClientSubscribe:
    """Tests for MQTTClient subscribe functionality."""

    @patch("openhelm.mqtt.mqtt.Client")
    def test_subscribe_json(self, mock_mqtt_client):
        """Test subscribing with JSON decoding."""
        mock_instance = MagicMock()
        mock_mqtt_client.return_value = mock_instance
        mock_instance.subscribe.return_value = (0, 1)

        client = MQTTClient()
        client._client = mock_instance
        client._connected.set()

        callback = MagicMock()
        result = client.subscribe("test/+/data", callback)

        assert result is True
        assert "test/+/data" in client._subscriptions
        assert callback in client._subscriptions["test/+/data"]

    @patch("openhelm.mqtt.mqtt.Client")
    def test_unsubscribe(self, mock_mqtt_client):
        """Test unsubscribing from topic."""
        mock_instance = MagicMock()
        mock_mqtt_client.return_value = mock_instance
        mock_instance.unsubscribe.return_value = (0, 1)

        client = MQTTClient()
        client._client = mock_instance
        client._connected.set()
        client._subscriptions["test/topic"] = [MagicMock()]

        result = client.unsubscribe("test/topic")

        assert result is True
        assert "test/topic" not in client._subscriptions


class TestMQTTClientContextManager:
    """Tests for context manager functionality."""

    @patch("openhelm.mqtt.mqtt.Client")
    def test_context_manager(self, mock_mqtt_client):
        """Test using client as context manager."""
        mock_instance = MagicMock()
        mock_mqtt_client.return_value = mock_instance

        # Simulate successful connection
        def trigger_connect(*args, **kwargs):
            on_connect = mock_instance.on_connect
            if on_connect:
                on_connect(mock_instance, None, {}, 0)

        mock_instance.connect.side_effect = trigger_connect

        with MQTTClient() as client:
            assert client.is_connected() is True

        mock_instance.disconnect.assert_called()


class TestMQTTConfig:
    """Tests for MQTTConfig."""

    def test_default_config(self):
        """Test default configuration values."""
        config = MQTTConfig()
        assert config.host == "localhost"
        assert config.port == 1883
        assert config.username is None
        assert config.password is None
        assert config.keepalive == 60
        assert config.tls is False
        assert config.topic_prefix == "openhelm"

    def test_custom_config(self):
        """Test custom configuration."""
        config = MQTTConfig(
            host="mqtt.boat.local",
            port=8883,
            username="captain",
            password="secret",
            tls=True,
            topic_prefix="sv_adventure",
        )
        assert config.host == "mqtt.boat.local"
        assert config.port == 8883
        assert config.username == "captain"
        assert config.password == "secret"
        assert config.tls is True
        assert config.topic_prefix == "sv_adventure"
