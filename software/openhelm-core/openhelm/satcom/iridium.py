"""
Iridium GO Integration for OpenHelm.

Provides satellite communication via Iridium GO device:
- SMS send/receive
- Compressed email (XGate-style)
- Position reporting to tracking services
- Weather data requests
- SOS integration

Supports COMPLETELY OFFLINE operation with message queuing.
"""

import asyncio
import json
import logging
import re
import socket
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum, auto
from typing import Any, Callable, Dict, List, Optional, Tuple
import aiohttp

from .base import (
    SatcomProvider,
    ConnectionStatus,
    Message,
    MessageQueue,
    MessagePriority,
    MessageStatus,
    CompressionEngine,
    CostCalculator,
    generate_message_id,
)

logger = logging.getLogger(__name__)


class IridiumSignalStrength(Enum):
    """Iridium signal strength levels."""
    NONE = 0
    WEAK = 1
    FAIR = 2
    GOOD = 3
    STRONG = 4
    EXCELLENT = 5


@dataclass
class IridiumStatus:
    """Current Iridium GO device status."""
    connected: bool = False
    signal_strength: IridiumSignalStrength = IridiumSignalStrength.NONE
    battery_percent: int = 0
    charging: bool = False
    gps_fix: bool = False
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    registered: bool = False
    call_active: bool = False
    data_active: bool = False
    last_update: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "connected": self.connected,
            "signal_strength": self.signal_strength.value,
            "battery_percent": self.battery_percent,
            "charging": self.charging,
            "gps_fix": self.gps_fix,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "registered": self.registered,
            "call_active": self.call_active,
            "data_active": self.data_active,
            "last_update": self.last_update,
        }


@dataclass
class SOSConfig:
    """SOS emergency configuration."""
    enabled: bool = True
    contacts: List[str] = field(default_factory=list)  # Phone numbers
    message_template: str = "EMERGENCY SOS from {vessel}: Position {lat},{lon} at {time}. {custom_message}"
    include_position: bool = True
    auto_update_interval: int = 300  # Seconds between position updates during SOS


class IridiumGO(SatcomProvider):
    """
    Iridium GO satellite communication provider.

    Connects to Iridium GO device via its local WiFi network
    and provides SMS, email, and data services.
    """

    # Default Iridium GO IP when connected to its WiFi
    DEFAULT_HOST = "192.168.0.1"
    DEFAULT_PORT = 80

    # API endpoints (simulated - real device has web interface)
    API_STATUS = "/api/status"
    API_SMS_SEND = "/api/sms/send"
    API_SMS_INBOX = "/api/sms/inbox"
    API_POSITION = "/api/position"
    API_SOS = "/api/sos"

    def __init__(
        self,
        host: str = DEFAULT_HOST,
        port: int = DEFAULT_PORT,
        queue: Optional[MessageQueue] = None,
        sos_config: Optional[SOSConfig] = None,
    ):
        super().__init__(queue)
        self.host = host
        self.port = port
        self.sos_config = sos_config or SOSConfig()
        self._device_status = IridiumStatus()
        self._session: Optional[aiohttp.ClientSession] = None
        self._poll_task: Optional[asyncio.Task] = None
        self._sos_active = False
        self._sos_task: Optional[asyncio.Task] = None

        # Callback handlers
        self._sms_callbacks: List[Callable[[str, str], None]] = []

    @property
    def device_status(self) -> IridiumStatus:
        """Get current device status."""
        return self._device_status

    @property
    def signal_strength(self) -> IridiumSignalStrength:
        """Get current signal strength."""
        return self._device_status.signal_strength

    async def connect(self) -> bool:
        """
        Connect to Iridium GO device.

        Returns True if connected and device is registered on network.
        """
        try:
            self.status = ConnectionStatus.CONNECTING
            logger.info(f"Connecting to Iridium GO at {self.host}:{self.port}")

            self._session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30)
            )

            # Check device connectivity
            if await self._check_device():
                self.status = ConnectionStatus.CONNECTED
                # Start polling for status updates
                self._poll_task = asyncio.create_task(self._poll_status())
                logger.info("Connected to Iridium GO")
                return True
            else:
                self.status = ConnectionStatus.DISCONNECTED
                return False

        except Exception as e:
            logger.error(f"Failed to connect to Iridium GO: {e}")
            self.status = ConnectionStatus.ERROR
            return False

    async def disconnect(self) -> None:
        """Disconnect from Iridium GO device."""
        if self._poll_task:
            self._poll_task.cancel()
            try:
                await self._poll_task
            except asyncio.CancelledError:
                pass

        if self._sos_task:
            self._sos_task.cancel()

        if self._session:
            await self._session.close()
            self._session = None

        self.status = ConnectionStatus.DISCONNECTED
        logger.info("Disconnected from Iridium GO")

    async def _check_device(self) -> bool:
        """Check if Iridium GO device is accessible."""
        try:
            # Try to connect to the device
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.port),
                timeout=5.0
            )
            writer.close()
            await writer.wait_closed()
            return True
        except Exception as e:
            logger.debug(f"Device check failed: {e}")
            return False

    async def _poll_status(self):
        """Poll device status periodically."""
        while True:
            try:
                await self._update_status()
                await asyncio.sleep(10)  # Poll every 10 seconds
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Status poll error: {e}")
                await asyncio.sleep(30)

    async def _update_status(self):
        """
        Update device status.

        In real implementation, this would query the Iridium GO API.
        Here we simulate the response structure.
        """
        try:
            # Simulated status update - replace with actual API call
            # In real use: async with self._session.get(f"http://{self.host}{self.API_STATUS}") as resp:
            #     data = await resp.json()

            # For now, just verify connectivity
            connected = await self._check_device()

            if connected:
                self._device_status.connected = True
                self._device_status.last_update = time.time()

                # In real implementation, parse device response
                # self._device_status.signal_strength = IridiumSignalStrength(data.get("signal", 0))
                # etc.
            else:
                self._device_status.connected = False
                if self.status == ConnectionStatus.CONNECTED:
                    self.status = ConnectionStatus.DISCONNECTED

        except Exception as e:
            logger.error(f"Failed to update status: {e}")

    async def send_message(self, message: Message) -> bool:
        """
        Send a message via Iridium.

        Handles SMS, compressed email, and position reports.
        """
        if self.status != ConnectionStatus.CONNECTED:
            # Queue for later
            self.queue.enqueue(message)
            logger.info(f"Queued message {message.id} (device not connected)")
            return False

        if self._device_status.signal_strength == IridiumSignalStrength.NONE:
            # Queue - no signal
            self.queue.enqueue(message)
            logger.info(f"Queued message {message.id} (no signal)")
            return False

        try:
            if message.type == "sms":
                return await self._send_sms(message)
            elif message.type == "email":
                return await self._send_compressed_email(message)
            elif message.type == "position":
                return await self._send_position_report(message)
            else:
                logger.warning(f"Unknown message type: {message.type}")
                return False

        except Exception as e:
            logger.error(f"Failed to send message: {e}")
            self.queue.enqueue(message)
            return False

    async def _send_sms(self, message: Message) -> bool:
        """Send SMS via Iridium GO."""
        phone_number = message.destination
        text = message.content

        # Validate phone number format
        if not self._validate_phone(phone_number):
            logger.error(f"Invalid phone number: {phone_number}")
            return False

        # Split long messages into multiple SMS (160 char limit)
        sms_parts = self._split_sms(text)

        for i, part in enumerate(sms_parts):
            logger.info(f"Sending SMS part {i+1}/{len(sms_parts)} to {phone_number}")

            # In real implementation:
            # async with self._session.post(
            #     f"http://{self.host}{self.API_SMS_SEND}",
            #     json={"number": phone_number, "message": part}
            # ) as resp:
            #     if resp.status != 200:
            #         return False

            # Simulate send delay
            await asyncio.sleep(2)

        logger.info(f"SMS sent to {phone_number}")
        return True

    async def _send_compressed_email(self, message: Message) -> bool:
        """
        Send email with XGate-style compression.

        Compresses email content for minimal satellite data usage.
        """
        # Compress the content
        compressed, original_size, compressed_size = CompressionEngine.compress_text(
            message.content, use_abbreviations=True
        )

        message.original_size = original_size
        message.compressed_size = compressed_size

        logger.info(
            f"Email compressed: {original_size} -> {compressed_size} bytes "
            f"({message.compression_ratio*100:.1f}% reduction)"
        )

        # In real implementation, send via Iridium data connection
        # This would use PPP or similar data protocol

        return True

    async def _send_position_report(self, message: Message) -> bool:
        """Send position report."""
        # Position reports are typically sent as SMS to tracking services
        # or as compressed data to web services

        return await self._send_sms(message)

    def _validate_phone(self, phone: str) -> bool:
        """Validate phone number format."""
        # Remove common formatting
        cleaned = re.sub(r'[\s\-\(\)]', '', phone)
        # Check for valid international format
        return bool(re.match(r'^\+?[1-9]\d{6,14}$', cleaned))

    def _split_sms(self, text: str, max_length: int = 160) -> List[str]:
        """Split text into SMS-sized chunks."""
        if len(text) <= max_length:
            return [text]

        parts = []
        words = text.split()
        current = ""

        for word in words:
            if len(current) + len(word) + 1 <= max_length:
                current += (" " if current else "") + word
            else:
                if current:
                    parts.append(current)
                current = word

        if current:
            parts.append(current)

        return parts

    async def check_messages(self) -> List[Message]:
        """Check for incoming SMS messages."""
        if self.status != ConnectionStatus.CONNECTED:
            return []

        messages = []

        try:
            # In real implementation:
            # async with self._session.get(f"http://{self.host}{self.API_SMS_INBOX}") as resp:
            #     inbox = await resp.json()

            # Simulated inbox check
            inbox = []  # Would contain incoming messages

            for sms in inbox:
                msg = Message(
                    id=generate_message_id(),
                    type="sms",
                    destination="self",
                    content=sms.get("message", ""),
                    metadata={
                        "from": sms.get("from", ""),
                        "received_at": sms.get("timestamp", time.time()),
                    }
                )
                messages.append(msg)
                self._notify_message(msg)

                # Notify SMS callbacks
                for callback in self._sms_callbacks:
                    try:
                        callback(sms.get("from", ""), sms.get("message", ""))
                    except Exception as e:
                        logger.error(f"SMS callback error: {e}")

        except Exception as e:
            logger.error(f"Failed to check messages: {e}")

        return messages

    def on_sms_received(self, callback: Callable[[str, str], None]):
        """Register callback for incoming SMS (from_number, message)."""
        self._sms_callbacks.append(callback)

    async def send_sms(
        self,
        phone_number: str,
        text: str,
        priority: MessagePriority = MessagePriority.NORMAL,
    ) -> str:
        """
        Convenience method to send SMS.

        Returns message ID for tracking.
        """
        message = Message(
            id=generate_message_id(),
            type="sms",
            destination=phone_number,
            content=text,
            priority=priority,
        )

        await self.send_message(message)
        return message.id

    async def get_position(self) -> Optional[Tuple[float, float]]:
        """Get current GPS position from Iridium GO."""
        if not self._device_status.gps_fix:
            return None
        return (self._device_status.latitude, self._device_status.longitude)

    # ========== SOS / Emergency Functions ==========

    async def activate_sos(self, custom_message: str = "") -> bool:
        """
        Activate SOS emergency mode.

        Sends emergency messages to configured contacts and
        starts periodic position updates.
        """
        if not self.sos_config.enabled:
            logger.warning("SOS is disabled in configuration")
            return False

        if not self.sos_config.contacts:
            logger.error("No SOS contacts configured")
            return False

        self._sos_active = True
        logger.warning("SOS ACTIVATED")

        # Get current position
        position = await self.get_position()
        lat = position[0] if position else "UNKNOWN"
        lon = position[1] if position else "UNKNOWN"

        # Format SOS message
        sos_message = self.sos_config.message_template.format(
            vessel="OpenHelm Vessel",  # Should come from config
            lat=lat,
            lon=lon,
            time=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            custom_message=custom_message,
        )

        # Send to all contacts
        for contact in self.sos_config.contacts:
            await self.send_sms(contact, sos_message, MessagePriority.EMERGENCY)

        # Start periodic updates
        if self.sos_config.include_position:
            self._sos_task = asyncio.create_task(self._sos_position_updates())

        return True

    async def deactivate_sos(self) -> bool:
        """Deactivate SOS mode."""
        if not self._sos_active:
            return False

        self._sos_active = False

        if self._sos_task:
            self._sos_task.cancel()
            self._sos_task = None

        # Notify contacts that SOS is deactivated
        for contact in self.sos_config.contacts:
            await self.send_sms(
                contact,
                "SOS DEACTIVATED - Situation resolved",
                MessagePriority.HIGH,
            )

        logger.info("SOS deactivated")
        return True

    async def _sos_position_updates(self):
        """Send periodic position updates during SOS."""
        while self._sos_active:
            try:
                await asyncio.sleep(self.sos_config.auto_update_interval)

                if not self._sos_active:
                    break

                position = await self.get_position()
                if position:
                    update_msg = f"SOS UPDATE: Position {position[0]:.6f},{position[1]:.6f} at {datetime.now(timezone.utc).strftime('%H:%M UTC')}"

                    for contact in self.sos_config.contacts:
                        await self.send_sms(contact, update_msg, MessagePriority.EMERGENCY)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"SOS update error: {e}")

    def get_cost_estimate(self, message: Message) -> float:
        """Estimate cost for message."""
        if message.type == "sms":
            return CostCalculator.estimate_iridium_sms_cost(message.content)
        elif message.type == "email":
            attachments = message.metadata.get("attachment_size", 0)
            return CostCalculator.estimate_iridium_email_cost(message.content, attachments)
        return 0.0

    def get_statistics(self) -> Dict[str, Any]:
        """Get Iridium statistics."""
        stats = super().get_statistics()
        stats.update({
            "device": self._device_status.to_dict(),
            "sos_active": self._sos_active,
        })
        return stats


# ========== Weather Request via Iridium ==========

class IridiumWeatherRequest:
    """
    Request weather data via Iridium.

    Uses Saildocs-compatible format for GRIB requests.
    """

    # Saildocs email address
    SAILDOCS_ADDRESS = "query@saildocs.com"

    # GRIB model options
    MODELS = {
        "gfs": "GFS global model",
        "nam": "NAM regional (North America)",
        "coamps": "COAMPS regional",
    }

    def __init__(self, iridium: IridiumGO):
        self.iridium = iridium

    async def request_grib(
        self,
        lat_range: Tuple[float, float],
        lon_range: Tuple[float, float],
        model: str = "gfs",
        parameters: List[str] = None,
        hours: int = 72,
        interval: int = 6,
    ) -> str:
        """
        Request GRIB weather data via Saildocs.

        Returns message ID for tracking.
        """
        if parameters is None:
            parameters = ["WIND", "PRESS", "WAVES"]

        # Format Saildocs request
        lat_min, lat_max = sorted(lat_range)
        lon_min, lon_max = sorted(lon_range)

        # Saildocs format: send GFS:lat1,lat2,lon1,lon2|resolution,resolution|hours,interval|params
        request = (
            f"send GFS:{lat_min},{lat_max},{lon_min},{lon_max}|"
            f"1,1|0,{hours},{interval}|{','.join(parameters)}"
        )

        message = Message(
            id=generate_message_id(),
            type="email",
            destination=self.SAILDOCS_ADDRESS,
            content=request,
            metadata={
                "request_type": "grib",
                "model": model,
                "region": [lat_min, lat_max, lon_min, lon_max],
            }
        )

        await self.iridium.send_message(message)
        return message.id

    async def request_text_forecast(
        self,
        region: str = "offshore",
        area: str = "pac",
    ) -> str:
        """
        Request text weather forecast.

        Common areas: pac (Pacific), atl (Atlantic), car (Caribbean)
        """
        request = f"send {region}.{area}"

        message = Message(
            id=generate_message_id(),
            type="email",
            destination=self.SAILDOCS_ADDRESS,
            content=request,
            metadata={"request_type": "text_forecast"},
        )

        await self.iridium.send_message(message)
        return message.id
