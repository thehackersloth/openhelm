"""
Tests for OpenHelm Signal K client.

These tests cover the Signal K client functionality including:
- Path helpers
- REST API calls
- WebSocket streaming
"""

import json
import time
from unittest.mock import MagicMock, patch, AsyncMock

import pytest

from openhelm.signalk import SignalKClient, SignalKPaths, SignalKValue, _parse_timestamp
from openhelm.config import SignalKConfig


class TestSignalKPaths:
    """Tests for SignalKPaths helper class."""

    def test_navigation_paths(self):
        """Test navigation path constants."""
        assert SignalKPaths.POSITION == "navigation.position"
        assert SignalKPaths.COURSE_OVER_GROUND == "navigation.courseOverGroundTrue"
        assert SignalKPaths.SPEED_OVER_GROUND == "navigation.speedOverGround"
        assert SignalKPaths.HEADING_TRUE == "navigation.headingTrue"
        assert SignalKPaths.HEADING_MAGNETIC == "navigation.headingMagnetic"
        assert SignalKPaths.DEPTH == "environment.depth.belowTransducer"
        assert SignalKPaths.SPEED_THROUGH_WATER == "navigation.speedThroughWater"

    def test_environment_paths(self):
        """Test environment path constants."""
        assert SignalKPaths.WIND_SPEED_APPARENT == "environment.wind.speedApparent"
        assert SignalKPaths.WIND_ANGLE_APPARENT == "environment.wind.angleApparent"
        assert SignalKPaths.WIND_SPEED_TRUE == "environment.wind.speedTrue"
        assert SignalKPaths.WATER_TEMPERATURE == "environment.water.temperature"
        assert SignalKPaths.AIR_TEMPERATURE == "environment.outside.temperature"
        assert SignalKPaths.PRESSURE == "environment.outside.pressure"
        assert SignalKPaths.HUMIDITY == "environment.outside.humidity"

    def test_battery_voltage_path(self):
        """Test battery voltage path builder."""
        path = SignalKPaths.battery_voltage("house")
        assert path == "electrical.batteries.house.voltage"

    def test_battery_current_path(self):
        """Test battery current path builder."""
        path = SignalKPaths.battery_current("house")
        assert path == "electrical.batteries.house.current"

    def test_battery_soc_path(self):
        """Test battery state of charge path builder."""
        path = SignalKPaths.battery_state_of_charge("house")
        assert path == "electrical.batteries.house.capacity.stateOfCharge"

    def test_solar_current_path(self):
        """Test solar charger current path builder."""
        path = SignalKPaths.solar_current("mppt1")
        assert path == "electrical.solar.mppt1.current"

    def test_engine_rpm_path(self):
        """Test engine RPM path builder."""
        path = SignalKPaths.engine_rpm("main")
        assert path == "propulsion.main.revolutions"

    def test_engine_temperature_path(self):
        """Test engine temperature path builder."""
        path = SignalKPaths.engine_temperature("main")
        assert path == "propulsion.main.temperature"

    def test_fuel_level_path(self):
        """Test fuel tank level path builder."""
        path = SignalKPaths.fuel_level("main")
        assert path == "tanks.fuel.main.currentLevel"

    def test_tank_level_path(self):
        """Test generic tank level path builder."""
        path = SignalKPaths.tank_level("water", "port")
        assert path == "tanks.water.port.currentLevel"


class TestSignalKValue:
    """Tests for SignalKValue dataclass."""

    def test_value_creation(self):
        """Test creating a SignalKValue."""
        value = SignalKValue(
            path="navigation.position",
            value={"latitude": 41.5236, "longitude": -70.6711},
            timestamp=1705329600.0,
            source="gps.internal",
        )
        assert value.path == "navigation.position"
        assert value.value["latitude"] == 41.5236
        assert value.timestamp == 1705329600.0
        assert value.source == "gps.internal"

    def test_value_defaults(self):
        """Test SignalKValue default values."""
        value = SignalKValue(
            path="test.path",
            value=42,
            timestamp=1705329600.0,
        )
        assert value.source is None


class TestSignalKClientInit:
    """Tests for SignalKClient initialization."""

    def test_default_init(self):
        """Test default initialization."""
        client = SignalKClient()
        assert client.host == "localhost"
        assert client.port == 3000
        assert client.use_ssl is False
        assert client.token is None
        assert client.self_id == "vessels.self"

    def test_custom_init(self):
        """Test custom initialization."""
        client = SignalKClient(
            host="signalk.boat.local",
            port=3443,
            use_ssl=True,
            token="my-token",
        )
        assert client.host == "signalk.boat.local"
        assert client.port == 3443
        assert client.use_ssl is True
        assert client.token == "my-token"

    def test_config_init(self):
        """Test initialization from config."""
        config = SignalKConfig(
            host="sk.local",
            port=3001,
            use_ssl=False,
            token="config-token",
            self_id="vessels.urn:mrn:signalk:uuid:test",
        )
        client = SignalKClient(config=config)
        assert client.host == "sk.local"
        assert client.port == 3001
        assert client.token == "config-token"
        assert client.self_id == "vessels.urn:mrn:signalk:uuid:test"

    def test_url_properties(self):
        """Test URL property generation."""
        client = SignalKClient(host="localhost", port=3000, use_ssl=False)
        assert client.base_url == "http://localhost:3000"
        assert client.ws_url == "ws://localhost:3000/signalk/v1/stream"
        assert client.api_url == "http://localhost:3000/signalk/v1/api"

    def test_ssl_url_properties(self):
        """Test SSL URL property generation."""
        client = SignalKClient(host="localhost", port=3443, use_ssl=True)
        assert client.base_url == "https://localhost:3443"
        assert client.ws_url == "wss://localhost:3443/signalk/v1/stream"


class TestSignalKClientREST:
    """Tests for SignalKClient REST API calls."""

    @patch("openhelm.signalk.httpx.Client")
    def test_get_self(self, mock_httpx_client):
        """Test getting self vessel data."""
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "name": "Test Vessel",
            "mmsi": "123456789",
        }
        mock_response.raise_for_status = MagicMock()

        mock_client_instance = MagicMock()
        mock_client_instance.__enter__ = MagicMock(return_value=mock_client_instance)
        mock_client_instance.__exit__ = MagicMock(return_value=False)
        mock_client_instance.get.return_value = mock_response
        mock_httpx_client.return_value = mock_client_instance

        client = SignalKClient()
        result = client.get_self()

        assert result == {"name": "Test Vessel", "mmsi": "123456789"}
        mock_client_instance.get.assert_called_once()

    @patch("openhelm.signalk.httpx.Client")
    def test_get_path(self, mock_httpx_client):
        """Test getting data at specific path."""
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "value": {"latitude": 41.5236, "longitude": -70.6711},
            "timestamp": "2024-01-15T14:30:00Z",
        }
        mock_response.raise_for_status = MagicMock()

        mock_client_instance = MagicMock()
        mock_client_instance.__enter__ = MagicMock(return_value=mock_client_instance)
        mock_client_instance.__exit__ = MagicMock(return_value=False)
        mock_client_instance.get.return_value = mock_response
        mock_httpx_client.return_value = mock_client_instance

        client = SignalKClient()
        result = client.get("navigation.position")

        assert result is not None
        assert "value" in result

    @patch("openhelm.signalk.httpx.Client")
    def test_get_value(self, mock_httpx_client):
        """Test getting a SignalKValue."""
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "value": 12.8,
            "timestamp": "2024-01-15T14:30:00Z",
            "$source": "power.victron",
        }
        mock_response.raise_for_status = MagicMock()

        mock_client_instance = MagicMock()
        mock_client_instance.__enter__ = MagicMock(return_value=mock_client_instance)
        mock_client_instance.__exit__ = MagicMock(return_value=False)
        mock_client_instance.get.return_value = mock_response
        mock_httpx_client.return_value = mock_client_instance

        client = SignalKClient()
        result = client.get_value("electrical.batteries.house.voltage")

        assert result is not None
        assert isinstance(result, SignalKValue)
        assert result.value == 12.8
        assert result.source == "power.victron"

    @patch("openhelm.signalk.httpx.Client")
    def test_get_position(self, mock_httpx_client):
        """Test getting current position."""
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "value": {"latitude": 41.5236, "longitude": -70.6711},
            "timestamp": "2024-01-15T14:30:00Z",
        }
        mock_response.raise_for_status = MagicMock()

        mock_client_instance = MagicMock()
        mock_client_instance.__enter__ = MagicMock(return_value=mock_client_instance)
        mock_client_instance.__exit__ = MagicMock(return_value=False)
        mock_client_instance.get.return_value = mock_response
        mock_httpx_client.return_value = mock_client_instance

        client = SignalKClient()
        result = client.get_position()

        assert result is not None
        assert result["latitude"] == 41.5236
        assert result["longitude"] == -70.6711

    @patch("openhelm.signalk.httpx.Client")
    def test_put_value(self, mock_httpx_client):
        """Test putting a value via REST API."""
        mock_response = MagicMock()
        mock_response.status_code = 200

        mock_client_instance = MagicMock()
        mock_client_instance.__enter__ = MagicMock(return_value=mock_client_instance)
        mock_client_instance.__exit__ = MagicMock(return_value=False)
        mock_client_instance.put.return_value = mock_response
        mock_httpx_client.return_value = mock_client_instance

        client = SignalKClient()
        result = client.put("steering.autopilot.state", "enabled")

        assert result is True

    @patch("openhelm.signalk.httpx.Client")
    def test_get_error_handling(self, mock_httpx_client):
        """Test error handling in GET requests."""
        mock_client_instance = MagicMock()
        mock_client_instance.__enter__ = MagicMock(return_value=mock_client_instance)
        mock_client_instance.__exit__ = MagicMock(return_value=False)
        mock_client_instance.get.side_effect = Exception("Connection failed")
        mock_httpx_client.return_value = mock_client_instance

        client = SignalKClient()
        result = client.get("navigation.position")

        assert result is None

    def test_get_headers_without_token(self):
        """Test headers without authentication token."""
        client = SignalKClient()
        headers = client._get_headers()
        assert headers == {"Content-Type": "application/json"}

    def test_get_headers_with_token(self):
        """Test headers with authentication token."""
        client = SignalKClient(token="my-token")
        headers = client._get_headers()
        assert headers["Authorization"] == "Bearer my-token"


class TestSignalKClientStreaming:
    """Tests for SignalKClient WebSocket streaming."""

    def test_subscribe(self):
        """Test subscribing to a path."""
        client = SignalKClient()
        callback = MagicMock()

        client.subscribe("navigation.position", callback)

        assert "navigation.position" in client._subscriptions
        assert callback in client._subscriptions["navigation.position"]

    def test_subscribe_multiple_callbacks(self):
        """Test subscribing multiple callbacks to same path."""
        client = SignalKClient()
        callback1 = MagicMock()
        callback2 = MagicMock()

        client.subscribe("navigation.position", callback1)
        client.subscribe("navigation.position", callback2)

        assert len(client._subscriptions["navigation.position"]) == 2

    def test_unsubscribe_specific_callback(self):
        """Test unsubscribing a specific callback."""
        client = SignalKClient()
        callback1 = MagicMock()
        callback2 = MagicMock()

        client.subscribe("navigation.position", callback1)
        client.subscribe("navigation.position", callback2)
        client.unsubscribe("navigation.position", callback1)

        assert callback1 not in client._subscriptions["navigation.position"]
        assert callback2 in client._subscriptions["navigation.position"]

    def test_unsubscribe_all(self):
        """Test unsubscribing all callbacks from a path."""
        client = SignalKClient()
        callback1 = MagicMock()
        callback2 = MagicMock()

        client.subscribe("navigation.position", callback1)
        client.subscribe("navigation.position", callback2)
        client.unsubscribe("navigation.position")

        assert "navigation.position" not in client._subscriptions

    def test_process_ws_message_delta(self):
        """Test processing WebSocket delta message."""
        client = SignalKClient()
        callback = MagicMock()
        client.subscribe("navigation.position", callback)

        message = json.dumps({
            "context": "vessels.self",
            "updates": [{
                "timestamp": "2024-01-15T14:30:00Z",
                "source": {"label": "gps"},
                "values": [{
                    "path": "navigation.position",
                    "value": {"latitude": 41.5236, "longitude": -70.6711},
                }],
            }],
        })

        client._process_ws_message(message)

        callback.assert_called_once()
        call_args = callback.call_args[0]
        assert call_args[0] == "navigation.position"
        assert call_args[1]["latitude"] == 41.5236

    def test_process_ws_message_invalid_json(self):
        """Test processing invalid JSON message."""
        client = SignalKClient()
        callback = MagicMock()
        client.subscribe("navigation.position", callback)

        # Should not raise, just log warning
        client._process_ws_message("not valid json")

        callback.assert_not_called()


class TestTimestampParsing:
    """Tests for timestamp parsing utility."""

    def test_parse_iso_timestamp(self):
        """Test parsing ISO 8601 timestamp."""
        ts = _parse_timestamp("2024-01-15T14:30:00Z")
        assert ts > 0
        assert isinstance(ts, float)

    def test_parse_iso_timestamp_with_tz(self):
        """Test parsing ISO 8601 timestamp with timezone."""
        ts = _parse_timestamp("2024-01-15T14:30:00+00:00")
        assert ts > 0

    def test_parse_empty_timestamp(self):
        """Test parsing empty timestamp returns current time."""
        before = time.time()
        ts = _parse_timestamp("")
        after = time.time()
        assert before <= ts <= after

    def test_parse_invalid_timestamp(self):
        """Test parsing invalid timestamp returns current time."""
        before = time.time()
        ts = _parse_timestamp("not a timestamp")
        after = time.time()
        assert before <= ts <= after


class TestSignalKClientContextManager:
    """Tests for context manager functionality."""

    def test_context_manager_entry(self):
        """Test context manager entry."""
        with SignalKClient() as client:
            assert client is not None
            assert isinstance(client, SignalKClient)

    @patch.object(SignalKClient, "stop_streaming")
    def test_context_manager_exit(self, mock_stop):
        """Test context manager exit calls stop_streaming."""
        with SignalKClient() as client:
            client._running = True

        mock_stop.assert_called_once()
