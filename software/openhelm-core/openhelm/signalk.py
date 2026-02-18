"""
Signal K client for OpenHelm.

Provides integration with Signal K servers via:
- REST API calls
- WebSocket streaming
- Path helpers
"""

import asyncio
import json
import logging
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Union
from dataclasses import dataclass
from urllib.parse import urljoin

import httpx
import websockets

from openhelm.config import SignalKConfig

logger = logging.getLogger(__name__)

# Type aliases
PathCallback = Callable[[str, Any, float], None]


@dataclass
class SignalKValue:
    """Container for a Signal K value."""
    path: str
    value: Any
    timestamp: float
    source: Optional[str] = None


class SignalKPaths:
    """
    Helper class for Signal K path construction.

    Signal K uses dot-notation paths like:
    - navigation.position.latitude
    - environment.water.temperature
    - electrical.batteries.house.voltage
    """

    # Navigation paths
    POSITION = "navigation.position"
    COURSE_OVER_GROUND = "navigation.courseOverGroundTrue"
    SPEED_OVER_GROUND = "navigation.speedOverGround"
    HEADING_TRUE = "navigation.headingTrue"
    HEADING_MAGNETIC = "navigation.headingMagnetic"
    DEPTH = "environment.depth.belowTransducer"
    SPEED_THROUGH_WATER = "navigation.speedThroughWater"

    # Environment paths
    WIND_SPEED_APPARENT = "environment.wind.speedApparent"
    WIND_ANGLE_APPARENT = "environment.wind.angleApparent"
    WIND_SPEED_TRUE = "environment.wind.speedTrue"
    WIND_ANGLE_TRUE = "environment.wind.angleTrueWater"
    WATER_TEMPERATURE = "environment.water.temperature"
    AIR_TEMPERATURE = "environment.outside.temperature"
    PRESSURE = "environment.outside.pressure"
    HUMIDITY = "environment.outside.humidity"

    # Electrical paths
    @staticmethod
    def battery_voltage(battery_id: str) -> str:
        """Get battery voltage path."""
        return f"electrical.batteries.{battery_id}.voltage"

    @staticmethod
    def battery_current(battery_id: str) -> str:
        """Get battery current path."""
        return f"electrical.batteries.{battery_id}.current"

    @staticmethod
    def battery_state_of_charge(battery_id: str) -> str:
        """Get battery state of charge path."""
        return f"electrical.batteries.{battery_id}.capacity.stateOfCharge"

    @staticmethod
    def solar_current(charger_id: str) -> str:
        """Get solar charger current path."""
        return f"electrical.solar.{charger_id}.current"

    # Propulsion paths
    @staticmethod
    def engine_rpm(engine_id: str) -> str:
        """Get engine RPM path."""
        return f"propulsion.{engine_id}.revolutions"

    @staticmethod
    def engine_temperature(engine_id: str) -> str:
        """Get engine temperature path."""
        return f"propulsion.{engine_id}.temperature"

    @staticmethod
    def fuel_level(tank_id: str) -> str:
        """Get fuel tank level path."""
        return f"tanks.fuel.{tank_id}.currentLevel"

    # Tank paths
    @staticmethod
    def tank_level(tank_type: str, tank_id: str) -> str:
        """Get tank level path."""
        return f"tanks.{tank_type}.{tank_id}.currentLevel"


class SignalKClient:
    """
    Signal K client for REST API and WebSocket communication.

    Supports both synchronous REST API calls and async WebSocket streaming.
    """

    def __init__(
        self,
        config: Optional[SignalKConfig] = None,
        host: str = "localhost",
        port: int = 3000,
        use_ssl: bool = False,
        token: Optional[str] = None,
    ):
        """
        Initialize Signal K client.

        Args:
            config: SignalKConfig object (overrides other parameters)
            host: Signal K server host
            port: Signal K server port
            use_ssl: Use HTTPS/WSS
            token: Authentication token
        """
        if config:
            self.host = config.host
            self.port = config.port
            self.use_ssl = config.use_ssl
            self.token = config.token
            self.self_id = config.self_id
        else:
            self.host = host
            self.port = port
            self.use_ssl = use_ssl
            self.token = token
            self.self_id = "vessels.self"

        self.paths = SignalKPaths()
        self._ws_client: Optional[websockets.WebSocketClientProtocol] = None
        self._subscriptions: Dict[str, List[PathCallback]] = {}
        self._running = False
        self._ws_thread: Optional[threading.Thread] = None

    @property
    def base_url(self) -> str:
        """Get base URL for REST API."""
        protocol = "https" if self.use_ssl else "http"
        return f"{protocol}://{self.host}:{self.port}"

    @property
    def ws_url(self) -> str:
        """Get WebSocket URL."""
        protocol = "wss" if self.use_ssl else "ws"
        return f"{protocol}://{self.host}:{self.port}/signalk/v1/stream"

    @property
    def api_url(self) -> str:
        """Get API base URL."""
        return f"{self.base_url}/signalk/v1/api"

    def _get_headers(self) -> Dict[str, str]:
        """Get HTTP headers with authentication."""
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def get_self(self) -> Optional[Dict[str, Any]]:
        """
        Get full vessel data for self.

        Returns:
            Vessel data dictionary or None on error
        """
        return self.get(self.self_id)

    def get(self, path: str = "") -> Optional[Any]:
        """
        Get data from Signal K REST API.

        Args:
            path: Signal K path (e.g., "vessels.self.navigation.position")

        Returns:
            Value at path or None on error
        """
        try:
            url = f"{self.api_url}/{path.replace('.', '/')}"
            with httpx.Client() as client:
                response = client.get(url, headers=self._get_headers(), timeout=10.0)
                response.raise_for_status()
                return response.json()
        except Exception as e:
            logger.error(f"Failed to get Signal K data: {e}")
            return None

    def get_value(self, path: str) -> Optional[SignalKValue]:
        """
        Get a specific value with metadata.

        Args:
            path: Signal K path

        Returns:
            SignalKValue object or None on error
        """
        data = self.get(f"{self.self_id}.{path}")
        if data and isinstance(data, dict):
            return SignalKValue(
                path=path,
                value=data.get("value"),
                timestamp=_parse_timestamp(data.get("timestamp", "")),
                source=data.get("$source"),
            )
        return None

    def put(self, path: str, value: Any) -> bool:
        """
        Send a PUT request to modify a value.

        Args:
            path: Signal K path
            value: Value to set

        Returns:
            True if successful
        """
        try:
            url = f"{self.api_url}/{self.self_id}/{path.replace('.', '/')}"
            payload = {"value": value}
            with httpx.Client() as client:
                response = client.put(
                    url,
                    json=payload,
                    headers=self._get_headers(),
                    timeout=10.0,
                )
                return response.status_code in (200, 202)
        except Exception as e:
            logger.error(f"Failed to put Signal K data: {e}")
            return False

    def get_position(self) -> Optional[Dict[str, float]]:
        """
        Get current position.

        Returns:
            Dict with latitude and longitude, or None
        """
        value = self.get_value(SignalKPaths.POSITION)
        if value and value.value:
            return {
                "latitude": value.value.get("latitude"),
                "longitude": value.value.get("longitude"),
            }
        return None

    def get_navigation(self) -> Dict[str, Optional[SignalKValue]]:
        """
        Get common navigation data.

        Returns:
            Dict with navigation values
        """
        paths = {
            "position": SignalKPaths.POSITION,
            "course_over_ground": SignalKPaths.COURSE_OVER_GROUND,
            "speed_over_ground": SignalKPaths.SPEED_OVER_GROUND,
            "heading": SignalKPaths.HEADING_TRUE,
            "depth": SignalKPaths.DEPTH,
            "speed_through_water": SignalKPaths.SPEED_THROUGH_WATER,
        }
        return {key: self.get_value(path) for key, path in paths.items()}

    def subscribe(self, path: str, callback: PathCallback) -> None:
        """
        Subscribe to path updates via WebSocket.

        Args:
            path: Signal K path to subscribe to
            callback: Function called with (path, value, timestamp)
        """
        if path not in self._subscriptions:
            self._subscriptions[path] = []
        self._subscriptions[path].append(callback)

    def unsubscribe(self, path: str, callback: Optional[PathCallback] = None) -> None:
        """
        Unsubscribe from path updates.

        Args:
            path: Signal K path
            callback: Specific callback to remove (removes all if None)
        """
        if path in self._subscriptions:
            if callback:
                self._subscriptions[path] = [
                    cb for cb in self._subscriptions[path] if cb != callback
                ]
            else:
                del self._subscriptions[path]

    def start_streaming(self) -> None:
        """Start WebSocket streaming in background thread."""
        if self._running:
            return

        self._running = True
        self._ws_thread = threading.Thread(target=self._run_ws_loop, daemon=True)
        self._ws_thread.start()

    def stop_streaming(self) -> None:
        """Stop WebSocket streaming."""
        self._running = False
        if self._ws_thread:
            self._ws_thread.join(timeout=5.0)
            self._ws_thread = None

    def _run_ws_loop(self) -> None:
        """Run WebSocket event loop in thread."""
        asyncio.run(self._ws_stream())

    async def _ws_stream(self) -> None:
        """WebSocket streaming coroutine."""
        while self._running:
            try:
                extra_headers = {}
                if self.token:
                    extra_headers["Authorization"] = f"Bearer {self.token}"

                async with websockets.connect(
                    self.ws_url,
                    extra_headers=extra_headers,
                ) as ws:
                    self._ws_client = ws
                    logger.info(f"Connected to Signal K WebSocket at {self.ws_url}")

                    # Send subscription request
                    if self._subscriptions:
                        subscribe_msg = {
                            "context": self.self_id,
                            "subscribe": [
                                {"path": path} for path in self._subscriptions
                            ],
                        }
                        await ws.send(json.dumps(subscribe_msg))

                    # Process messages
                    async for message in ws:
                        self._process_ws_message(message)

            except websockets.ConnectionClosed:
                logger.warning("WebSocket connection closed")
            except Exception as e:
                logger.error(f"WebSocket error: {e}")

            if self._running:
                logger.info("Reconnecting to Signal K WebSocket...")
                await asyncio.sleep(5)

        self._ws_client = None

    def _process_ws_message(self, message: str) -> None:
        """Process incoming WebSocket message."""
        try:
            data = json.loads(message)

            # Handle delta messages
            if "updates" in data:
                for update in data["updates"]:
                    timestamp = _parse_timestamp(update.get("timestamp", ""))
                    source = update.get("source", {}).get("label")

                    for value_obj in update.get("values", []):
                        path = value_obj.get("path")
                        value = value_obj.get("value")

                        if path in self._subscriptions:
                            for callback in self._subscriptions[path]:
                                try:
                                    callback(path, value, timestamp)
                                except Exception as e:
                                    logger.error(f"Error in subscription callback: {e}")

        except json.JSONDecodeError:
            logger.warning(f"Invalid JSON in WebSocket message: {message[:100]}")

    async def stream_async(
        self,
        paths: Optional[List[str]] = None,
    ):
        """
        Async generator for streaming Signal K data.

        Args:
            paths: List of paths to subscribe to (None for all)

        Yields:
            SignalKValue objects as they arrive
        """
        extra_headers = {}
        if self.token:
            extra_headers["Authorization"] = f"Bearer {self.token}"

        async with websockets.connect(
            self.ws_url,
            extra_headers=extra_headers,
        ) as ws:
            # Send subscription
            if paths:
                subscribe_msg = {
                    "context": self.self_id,
                    "subscribe": [{"path": path} for path in paths],
                }
                await ws.send(json.dumps(subscribe_msg))

            async for message in ws:
                try:
                    data = json.loads(message)
                    if "updates" in data:
                        for update in data["updates"]:
                            timestamp = _parse_timestamp(update.get("timestamp", ""))
                            for value_obj in update.get("values", []):
                                yield SignalKValue(
                                    path=value_obj.get("path"),
                                    value=value_obj.get("value"),
                                    timestamp=timestamp,
                                    source=update.get("source", {}).get("label"),
                                )
                except json.JSONDecodeError:
                    continue

    def __enter__(self) -> "SignalKClient":
        """Context manager entry."""
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit."""
        self.stop_streaming()


def _parse_timestamp(ts_str: str) -> float:
    """Parse ISO 8601 timestamp to Unix timestamp."""
    if not ts_str:
        return time.time()
    try:
        from datetime import datetime
        dt = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
        return dt.timestamp()
    except Exception:
        return time.time()
