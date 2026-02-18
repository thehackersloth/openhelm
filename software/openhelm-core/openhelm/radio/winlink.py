"""
Winlink Email Gateway for OpenHelm.

Provides comprehensive Winlink email capabilities over HF radio:
- Pactor modem integration (SCS PTC-IIusb, PTC-IIIusb, P4dragon)
- VARA HF and VARA FM software modem support
- Email composition with automatic compression
- Propagation-based frequency and session scheduling
- Position reporting via Winlink
- Message queue management for offline operation

Designed for COMPLETELY OFFLINE operation with automatic session
scheduling based on propagation conditions.
"""

import asyncio
import logging
import json
import zlib
import base64
import hashlib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum, auto
from pathlib import Path
from typing import Any, Dict, List, Optional, Callable, Tuple
import struct
import re

logger = logging.getLogger(__name__)


class ModemType(Enum):
    """Supported modem types for Winlink."""
    PACTOR_II = auto()      # SCS PTC-II series
    PACTOR_III = auto()     # SCS PTC-III/P4dragon
    PACTOR_IV = auto()      # SCS P4dragon DR-7800
    VARA_HF = auto()        # VARA HF software modem
    VARA_FM = auto()        # VARA FM software modem
    ARDOP = auto()          # ARDOP software modem
    WINMOR = auto()         # Legacy WINMOR modem


class SessionState(Enum):
    """Winlink session states."""
    IDLE = auto()
    CONNECTING = auto()
    AUTHENTICATING = auto()
    SENDING = auto()
    RECEIVING = auto()
    DISCONNECTING = auto()
    ERROR = auto()


class MessagePriority(Enum):
    """Message priority levels."""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    EMERGENCY = 4


@dataclass
class WinlinkMessage:
    """Represents a Winlink email message."""
    message_id: str
    from_addr: str
    to_addrs: List[str]
    cc_addrs: List[str] = field(default_factory=list)
    subject: str = ""
    body: str = ""
    attachments: List[Dict[str, Any]] = field(default_factory=list)
    priority: MessagePriority = MessagePriority.NORMAL
    created_at: datetime = field(default_factory=datetime.utcnow)
    sent_at: Optional[datetime] = None
    received_at: Optional[datetime] = None
    compressed: bool = False
    compressed_size: int = 0
    original_size: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "message_id": self.message_id,
            "from_addr": self.from_addr,
            "to_addrs": self.to_addrs,
            "cc_addrs": self.cc_addrs,
            "subject": self.subject,
            "body": self.body,
            "attachments": self.attachments,
            "priority": self.priority.value,
            "created_at": self.created_at.isoformat(),
            "sent_at": self.sent_at.isoformat() if self.sent_at else None,
            "received_at": self.received_at.isoformat() if self.received_at else None,
            "compressed": self.compressed,
            "compressed_size": self.compressed_size,
            "original_size": self.original_size,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "WinlinkMessage":
        """Create from dictionary."""
        return cls(
            message_id=data["message_id"],
            from_addr=data["from_addr"],
            to_addrs=data["to_addrs"],
            cc_addrs=data.get("cc_addrs", []),
            subject=data.get("subject", ""),
            body=data.get("body", ""),
            attachments=data.get("attachments", []),
            priority=MessagePriority(data.get("priority", 2)),
            created_at=datetime.fromisoformat(data["created_at"]),
            sent_at=datetime.fromisoformat(data["sent_at"]) if data.get("sent_at") else None,
            received_at=datetime.fromisoformat(data["received_at"]) if data.get("received_at") else None,
            compressed=data.get("compressed", False),
            compressed_size=data.get("compressed_size", 0),
            original_size=data.get("original_size", 0),
        )


@dataclass
class RMSStation:
    """Represents a Winlink RMS (Radio Message Server) station."""
    callsign: str
    frequency: float  # kHz
    mode: ModemType
    grid_square: str
    last_heard: Optional[datetime] = None
    success_rate: float = 0.0
    avg_throughput: float = 0.0  # bytes per second
    distance_nm: Optional[float] = None
    bearing: Optional[float] = None


@dataclass
class WinlinkSession:
    """Represents a Winlink communication session."""
    session_id: str
    rms_station: RMSStation
    state: SessionState = SessionState.IDLE
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    bytes_sent: int = 0
    bytes_received: int = 0
    messages_sent: int = 0
    messages_received: int = 0
    errors: List[str] = field(default_factory=list)

    @property
    def duration(self) -> Optional[timedelta]:
        """Get session duration."""
        if self.started_at and self.ended_at:
            return self.ended_at - self.started_at
        elif self.started_at:
            return datetime.utcnow() - self.started_at
        return None


class MessageCompressor:
    """Handles message compression for bandwidth optimization."""

    COMPRESSION_LEVEL = 9  # Maximum compression

    @classmethod
    def compress(cls, data: bytes) -> Tuple[bytes, int, int]:
        """
        Compress data using zlib.

        Returns:
            Tuple of (compressed_data, compressed_size, original_size)
        """
        original_size = len(data)
        compressed = zlib.compress(data, cls.COMPRESSION_LEVEL)
        compressed_size = len(compressed)
        return compressed, compressed_size, original_size

    @classmethod
    def decompress(cls, data: bytes) -> bytes:
        """Decompress data."""
        return zlib.decompress(data)

    @classmethod
    def compress_message(cls, message: WinlinkMessage) -> WinlinkMessage:
        """Compress a message for transmission."""
        # Serialize message content
        content = json.dumps({
            "subject": message.subject,
            "body": message.body,
            "attachments": message.attachments,
        }).encode("utf-8")

        compressed, compressed_size, original_size = cls.compress(content)

        # Store compressed content as base64
        message.body = base64.b64encode(compressed).decode("ascii")
        message.compressed = True
        message.compressed_size = compressed_size
        message.original_size = original_size

        return message

    @classmethod
    def decompress_message(cls, message: WinlinkMessage) -> WinlinkMessage:
        """Decompress a received message."""
        if not message.compressed:
            return message

        compressed = base64.b64decode(message.body.encode("ascii"))
        decompressed = cls.decompress(compressed)

        content = json.loads(decompressed.decode("utf-8"))
        message.subject = content["subject"]
        message.body = content["body"]
        message.attachments = content.get("attachments", [])
        message.compressed = False

        return message


class ModemInterface(ABC):
    """Abstract base class for modem interfaces."""

    @abstractmethod
    async def connect(self) -> bool:
        """Connect to the modem."""
        pass

    @abstractmethod
    async def disconnect(self) -> None:
        """Disconnect from the modem."""
        pass

    @abstractmethod
    async def set_frequency(self, frequency_khz: float) -> bool:
        """Set the operating frequency."""
        pass

    @abstractmethod
    async def call_station(self, callsign: str) -> bool:
        """Call a station."""
        pass

    @abstractmethod
    async def send_data(self, data: bytes) -> bool:
        """Send data to the connected station."""
        pass

    @abstractmethod
    async def receive_data(self, timeout: float = 30.0) -> Optional[bytes]:
        """Receive data from the connected station."""
        pass

    @abstractmethod
    async def get_status(self) -> Dict[str, Any]:
        """Get modem status."""
        pass


class PactorModem(ModemInterface):
    """
    Interface for SCS Pactor modems (PTC-II, PTC-III, P4dragon).

    Communicates via serial port using SCS hostmode protocol.
    """

    HOSTMODE_START = b'\x00'
    HOSTMODE_END = b'\x00'

    def __init__(
        self,
        port: str = "/dev/ttyUSB0",
        baudrate: int = 57600,
        modem_type: ModemType = ModemType.PACTOR_III,
    ):
        self.port = port
        self.baudrate = baudrate
        self.modem_type = modem_type
        self._serial = None
        self._connected = False
        self._lock = asyncio.Lock()

    async def connect(self) -> bool:
        """Connect to the Pactor modem."""
        try:
            import serial_asyncio

            reader, writer = await serial_asyncio.open_serial_connection(
                url=self.port,
                baudrate=self.baudrate,
            )

            self._serial = (reader, writer)

            # Initialize hostmode
            await self._init_hostmode()

            self._connected = True
            logger.info(f"Connected to Pactor modem on {self.port}")
            return True

        except Exception as e:
            logger.error(f"Failed to connect to Pactor modem: {e}")
            return False

    async def disconnect(self) -> None:
        """Disconnect from the modem."""
        if self._serial:
            try:
                reader, writer = self._serial
                writer.close()
                await writer.wait_closed()
            except Exception as e:
                logger.warning(f"Error disconnecting from modem: {e}")
            finally:
                self._serial = None
                self._connected = False

    async def _init_hostmode(self) -> None:
        """Initialize SCS hostmode."""
        if not self._serial:
            return

        reader, writer = self._serial

        # Send hostmode initialization sequence
        # This varies by modem model
        init_commands = [
            b"JHOST4\r",  # Enter hostmode
            b"MYCALL OPENHLM\r",  # Set callsign (placeholder)
        ]

        for cmd in init_commands:
            writer.write(cmd)
            await writer.drain()
            await asyncio.sleep(0.1)

    async def _send_hostmode_cmd(self, channel: int, cmd: bytes) -> bytes:
        """Send a hostmode command and receive response."""
        if not self._serial:
            raise RuntimeError("Modem not connected")

        async with self._lock:
            reader, writer = self._serial

            # Build hostmode frame
            frame = bytes([channel, len(cmd)]) + cmd
            writer.write(frame)
            await writer.drain()

            # Read response
            response = await asyncio.wait_for(
                reader.read(1024),
                timeout=5.0
            )

            return response

    async def set_frequency(self, frequency_khz: float) -> bool:
        """Set the operating frequency via CAT control."""
        try:
            # Send frequency command to radio via modem
            freq_hz = int(frequency_khz * 1000)
            cmd = f"FREQ {freq_hz}\r".encode()
            await self._send_hostmode_cmd(0, cmd)
            logger.info(f"Set frequency to {frequency_khz} kHz")
            return True
        except Exception as e:
            logger.error(f"Failed to set frequency: {e}")
            return False

    async def call_station(self, callsign: str) -> bool:
        """Call an RMS station."""
        try:
            cmd = f"C {callsign}\r".encode()
            response = await self._send_hostmode_cmd(1, cmd)

            # Check for connect confirmation
            if b"CONNECTED" in response:
                logger.info(f"Connected to {callsign}")
                return True
            else:
                logger.warning(f"Failed to connect to {callsign}")
                return False

        except Exception as e:
            logger.error(f"Error calling station {callsign}: {e}")
            return False

    async def send_data(self, data: bytes) -> bool:
        """Send data to connected station."""
        try:
            # Send data in chunks
            chunk_size = 256
            for i in range(0, len(data), chunk_size):
                chunk = data[i:i + chunk_size]
                await self._send_hostmode_cmd(1, chunk)
                await asyncio.sleep(0.05)

            return True
        except Exception as e:
            logger.error(f"Error sending data: {e}")
            return False

    async def receive_data(self, timeout: float = 30.0) -> Optional[bytes]:
        """Receive data from connected station."""
        if not self._serial:
            return None

        try:
            reader, _ = self._serial
            data = await asyncio.wait_for(
                reader.read(4096),
                timeout=timeout
            )
            return data
        except asyncio.TimeoutError:
            return None
        except Exception as e:
            logger.error(f"Error receiving data: {e}")
            return None

    async def get_status(self) -> Dict[str, Any]:
        """Get modem status."""
        try:
            cmd = b"STA\r"
            response = await self._send_hostmode_cmd(0, cmd)

            return {
                "connected": self._connected,
                "modem_type": self.modem_type.name,
                "port": self.port,
                "raw_status": response.decode("latin-1", errors="replace"),
            }
        except Exception as e:
            return {
                "connected": self._connected,
                "modem_type": self.modem_type.name,
                "error": str(e),
            }


class VARAModem(ModemInterface):
    """
    Interface for VARA HF/FM software modems.

    Communicates via TCP/IP with the VARA software.
    """

    def __init__(
        self,
        host: str = "127.0.0.1",
        cmd_port: int = 8300,
        data_port: int = 8301,
        modem_type: ModemType = ModemType.VARA_HF,
    ):
        self.host = host
        self.cmd_port = cmd_port
        self.data_port = data_port
        self.modem_type = modem_type
        self._cmd_reader = None
        self._cmd_writer = None
        self._data_reader = None
        self._data_writer = None
        self._connected = False
        self._link_state = "DISCONNECTED"

    async def connect(self) -> bool:
        """Connect to VARA modem."""
        try:
            # Connect to command port
            self._cmd_reader, self._cmd_writer = await asyncio.open_connection(
                self.host, self.cmd_port
            )

            # Connect to data port
            self._data_reader, self._data_writer = await asyncio.open_connection(
                self.host, self.data_port
            )

            self._connected = True

            # Start status monitoring
            asyncio.create_task(self._monitor_status())

            logger.info(f"Connected to VARA modem at {self.host}:{self.cmd_port}")
            return True

        except Exception as e:
            logger.error(f"Failed to connect to VARA modem: {e}")
            return False

    async def disconnect(self) -> None:
        """Disconnect from VARA modem."""
        for writer in [self._cmd_writer, self._data_writer]:
            if writer:
                try:
                    writer.close()
                    await writer.wait_closed()
                except Exception:
                    pass

        self._cmd_reader = None
        self._cmd_writer = None
        self._data_reader = None
        self._data_writer = None
        self._connected = False

    async def _send_cmd(self, cmd: str) -> None:
        """Send a command to VARA."""
        if self._cmd_writer:
            self._cmd_writer.write(f"{cmd}\r".encode())
            await self._cmd_writer.drain()

    async def _monitor_status(self) -> None:
        """Monitor VARA status messages."""
        while self._connected and self._cmd_reader:
            try:
                data = await asyncio.wait_for(
                    self._cmd_reader.readline(),
                    timeout=1.0
                )
                if data:
                    msg = data.decode().strip()
                    self._process_status(msg)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.warning(f"Status monitor error: {e}")
                break

    def _process_status(self, msg: str) -> None:
        """Process VARA status message."""
        if msg.startswith("CONNECTED"):
            self._link_state = "CONNECTED"
        elif msg.startswith("DISCONNECTED"):
            self._link_state = "DISCONNECTED"
        elif msg.startswith("PTT"):
            pass  # PTT state change

    async def set_frequency(self, frequency_khz: float) -> bool:
        """Set frequency (requires CAT integration)."""
        # VARA itself doesn't control frequency
        # This would need to interface with radio CAT control
        logger.info(f"Frequency change to {frequency_khz} kHz requested (manual tuning required)")
        return True

    async def call_station(self, callsign: str) -> bool:
        """Call an RMS station."""
        try:
            # VARA connect command
            await self._send_cmd(f"CONNECT OPENHLM {callsign}")

            # Wait for connection
            for _ in range(60):  # 60 second timeout
                await asyncio.sleep(1)
                if self._link_state == "CONNECTED":
                    logger.info(f"Connected to {callsign} via VARA")
                    return True

            logger.warning(f"Connection to {callsign} timed out")
            return False

        except Exception as e:
            logger.error(f"Error calling station: {e}")
            return False

    async def send_data(self, data: bytes) -> bool:
        """Send data via VARA."""
        try:
            if self._data_writer:
                self._data_writer.write(data)
                await self._data_writer.drain()
                return True
            return False
        except Exception as e:
            logger.error(f"Error sending data: {e}")
            return False

    async def receive_data(self, timeout: float = 30.0) -> Optional[bytes]:
        """Receive data via VARA."""
        if not self._data_reader:
            return None

        try:
            data = await asyncio.wait_for(
                self._data_reader.read(4096),
                timeout=timeout
            )
            return data
        except asyncio.TimeoutError:
            return None
        except Exception as e:
            logger.error(f"Error receiving data: {e}")
            return None

    async def get_status(self) -> Dict[str, Any]:
        """Get VARA status."""
        return {
            "connected": self._connected,
            "link_state": self._link_state,
            "modem_type": self.modem_type.name,
            "host": self.host,
            "cmd_port": self.cmd_port,
        }


class PropagationScheduler:
    """
    Schedules Winlink sessions based on propagation conditions.

    Uses solar data and propagation predictions to determine
    optimal times for HF communication.
    """

    def __init__(
        self,
        latitude: float,
        longitude: float,
        propagation_predictor: Optional[Any] = None,
    ):
        self.latitude = latitude
        self.longitude = longitude
        self.propagation_predictor = propagation_predictor
        self._scheduled_sessions: List[Dict[str, Any]] = []

    async def get_best_frequencies(
        self,
        target_grid: str,
        time_window_hours: int = 6,
    ) -> List[Tuple[float, float, datetime]]:
        """
        Get best frequencies for communication to target.

        Returns:
            List of (frequency_khz, predicted_snr, optimal_time) tuples
        """
        recommendations = []

        # Common Winlink frequencies by band
        winlink_frequencies = {
            "80m": [3596.0, 3598.0],
            "40m": [7083.0, 7084.0, 7101.5],
            "20m": [14096.0, 14100.0, 14108.5],
            "17m": [18108.5, 18110.0],
            "15m": [21096.0, 21103.5],
            "12m": [24926.0, 24928.0],
            "10m": [28120.0, 28122.5],
        }

        if self.propagation_predictor:
            # Use propagation predictor if available
            for band, freqs in winlink_frequencies.items():
                for freq in freqs:
                    # Get propagation forecast
                    # This would integrate with propagation.py
                    pass
        else:
            # Default recommendations based on time of day
            current_hour = datetime.utcnow().hour

            if 0 <= current_hour < 6:
                # Night: 80m, 40m
                for freq in winlink_frequencies["80m"] + winlink_frequencies["40m"]:
                    recommendations.append((freq, 0.5, datetime.utcnow()))
            elif 6 <= current_hour < 12:
                # Morning: 40m, 20m
                for freq in winlink_frequencies["40m"] + winlink_frequencies["20m"]:
                    recommendations.append((freq, 0.6, datetime.utcnow()))
            elif 12 <= current_hour < 18:
                # Afternoon: 20m, 17m, 15m
                for freq in winlink_frequencies["20m"] + winlink_frequencies["17m"]:
                    recommendations.append((freq, 0.7, datetime.utcnow()))
            else:
                # Evening: 40m, 20m
                for freq in winlink_frequencies["40m"] + winlink_frequencies["20m"]:
                    recommendations.append((freq, 0.6, datetime.utcnow()))

        return sorted(recommendations, key=lambda x: -x[1])[:5]

    def schedule_session(
        self,
        rms_station: RMSStation,
        preferred_time: Optional[datetime] = None,
        priority: MessagePriority = MessagePriority.NORMAL,
    ) -> datetime:
        """
        Schedule a session with an RMS station.

        Returns optimal scheduled time.
        """
        if preferred_time:
            scheduled_time = preferred_time
        else:
            # Find optimal time in next 6 hours
            scheduled_time = datetime.utcnow() + timedelta(minutes=30)

        self._scheduled_sessions.append({
            "rms_station": rms_station,
            "scheduled_time": scheduled_time,
            "priority": priority,
        })

        return scheduled_time

    def get_upcoming_sessions(self) -> List[Dict[str, Any]]:
        """Get list of scheduled sessions."""
        now = datetime.utcnow()
        return [
            s for s in self._scheduled_sessions
            if s["scheduled_time"] > now
        ]


class PositionReporter:
    """Handles position reporting via Winlink."""

    def __init__(self, callsign: str):
        self.callsign = callsign
        self._last_report: Optional[datetime] = None

    def create_position_report(
        self,
        latitude: float,
        longitude: float,
        course: Optional[float] = None,
        speed: Optional[float] = None,
        comment: str = "",
    ) -> WinlinkMessage:
        """
        Create a position report message.

        Formats position for APRS-compatible reporting.
        """
        # Format position in APRS format
        lat_deg = int(abs(latitude))
        lat_min = (abs(latitude) - lat_deg) * 60
        lat_dir = "N" if latitude >= 0 else "S"

        lon_deg = int(abs(longitude))
        lon_min = (abs(longitude) - lon_deg) * 60
        lon_dir = "E" if longitude >= 0 else "W"

        position = f"{lat_deg:02d}{lat_min:05.2f}{lat_dir}/{lon_deg:03d}{lon_min:05.2f}{lon_dir}"

        # Add course/speed if available
        if course is not None and speed is not None:
            position += f"/{course:03.0f}/{speed:03.0f}"

        body = f"Position Report from {self.callsign}\n"
        body += f"Position: {position}\n"
        body += f"Time: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC\n"
        if comment:
            body += f"Comment: {comment}\n"

        message_id = hashlib.sha256(
            f"{self.callsign}{datetime.utcnow().isoformat()}".encode()
        ).hexdigest()[:16]

        return WinlinkMessage(
            message_id=message_id,
            from_addr=f"{self.callsign}@winlink.org",
            to_addrs=["QTH@winlink.org"],  # Position reporting address
            subject="Position Report",
            body=body,
            priority=MessagePriority.NORMAL,
        )


class MessageQueue:
    """Manages outgoing and incoming message queues."""

    def __init__(self, storage_path: Path):
        self.storage_path = storage_path
        self.outgoing_path = storage_path / "outgoing"
        self.incoming_path = storage_path / "incoming"
        self.sent_path = storage_path / "sent"

        # Create directories
        for path in [self.outgoing_path, self.incoming_path, self.sent_path]:
            path.mkdir(parents=True, exist_ok=True)

        self._outgoing: List[WinlinkMessage] = []
        self._load_queued_messages()

    def _load_queued_messages(self) -> None:
        """Load queued messages from storage."""
        for msg_file in self.outgoing_path.glob("*.json"):
            try:
                with open(msg_file) as f:
                    data = json.load(f)
                    self._outgoing.append(WinlinkMessage.from_dict(data))
            except Exception as e:
                logger.warning(f"Failed to load message {msg_file}: {e}")

    def queue_message(self, message: WinlinkMessage) -> None:
        """Add message to outgoing queue."""
        self._outgoing.append(message)

        # Save to disk
        msg_file = self.outgoing_path / f"{message.message_id}.json"
        with open(msg_file, "w") as f:
            json.dump(message.to_dict(), f, indent=2)

        logger.info(f"Queued message {message.message_id} for sending")

    def get_pending_messages(
        self,
        priority: Optional[MessagePriority] = None,
    ) -> List[WinlinkMessage]:
        """Get pending outgoing messages."""
        if priority:
            return [m for m in self._outgoing if m.priority == priority]
        return list(self._outgoing)

    def mark_sent(self, message: WinlinkMessage) -> None:
        """Mark message as sent."""
        message.sent_at = datetime.utcnow()

        # Move from outgoing to sent
        outgoing_file = self.outgoing_path / f"{message.message_id}.json"
        sent_file = self.sent_path / f"{message.message_id}.json"

        with open(sent_file, "w") as f:
            json.dump(message.to_dict(), f, indent=2)

        if outgoing_file.exists():
            outgoing_file.unlink()

        self._outgoing = [m for m in self._outgoing if m.message_id != message.message_id]

    def save_received(self, message: WinlinkMessage) -> None:
        """Save received message."""
        message.received_at = datetime.utcnow()

        msg_file = self.incoming_path / f"{message.message_id}.json"
        with open(msg_file, "w") as f:
            json.dump(message.to_dict(), f, indent=2)

    def get_received_messages(self) -> List[WinlinkMessage]:
        """Get all received messages."""
        messages = []
        for msg_file in self.incoming_path.glob("*.json"):
            try:
                with open(msg_file) as f:
                    data = json.load(f)
                    messages.append(WinlinkMessage.from_dict(data))
            except Exception as e:
                logger.warning(f"Failed to load message {msg_file}: {e}")
        return sorted(messages, key=lambda m: m.received_at or datetime.min, reverse=True)


class WinlinkGateway:
    """
    Main Winlink email gateway for OpenHelm.

    Provides comprehensive email over HF radio capabilities with
    automatic propagation-based scheduling and message queue management.
    """

    def __init__(
        self,
        callsign: str,
        modem: ModemInterface,
        storage_path: Path,
        latitude: float = 0.0,
        longitude: float = 0.0,
    ):
        self.callsign = callsign
        self.modem = modem
        self.storage_path = storage_path
        self.latitude = latitude
        self.longitude = longitude

        self.message_queue = MessageQueue(storage_path / "messages")
        self.position_reporter = PositionReporter(callsign)
        self.scheduler = PropagationScheduler(latitude, longitude)

        self._current_session: Optional[WinlinkSession] = None
        self._rms_stations: List[RMSStation] = []
        self._callbacks: Dict[str, List[Callable]] = {
            "message_received": [],
            "message_sent": [],
            "session_started": [],
            "session_ended": [],
            "error": [],
        }

    def on(self, event: str, callback: Callable) -> None:
        """Register event callback."""
        if event in self._callbacks:
            self._callbacks[event].append(callback)

    def _emit(self, event: str, *args, **kwargs) -> None:
        """Emit event to callbacks."""
        for callback in self._callbacks.get(event, []):
            try:
                callback(*args, **kwargs)
            except Exception as e:
                logger.error(f"Callback error for {event}: {e}")

    async def connect_modem(self) -> bool:
        """Connect to the configured modem."""
        return await self.modem.connect()

    async def disconnect_modem(self) -> None:
        """Disconnect from modem."""
        await self.modem.disconnect()

    def compose_message(
        self,
        to_addrs: List[str],
        subject: str,
        body: str,
        attachments: Optional[List[Dict[str, Any]]] = None,
        priority: MessagePriority = MessagePriority.NORMAL,
        compress: bool = True,
    ) -> WinlinkMessage:
        """
        Compose a new email message.

        Args:
            to_addrs: List of recipient email addresses
            subject: Email subject
            body: Email body text
            attachments: Optional list of attachments
            priority: Message priority
            compress: Whether to compress for transmission

        Returns:
            Composed WinlinkMessage
        """
        message_id = hashlib.sha256(
            f"{self.callsign}{datetime.utcnow().isoformat()}{subject}".encode()
        ).hexdigest()[:16]

        message = WinlinkMessage(
            message_id=message_id,
            from_addr=f"{self.callsign}@winlink.org",
            to_addrs=to_addrs,
            subject=subject,
            body=body,
            attachments=attachments or [],
            priority=priority,
        )

        if compress:
            message = MessageCompressor.compress_message(message)

        return message

    def queue_message(self, message: WinlinkMessage) -> None:
        """Add message to outgoing queue."""
        self.message_queue.queue_message(message)

    def send_position_report(
        self,
        latitude: float,
        longitude: float,
        course: Optional[float] = None,
        speed: Optional[float] = None,
        comment: str = "",
    ) -> None:
        """Queue a position report for sending."""
        message = self.position_reporter.create_position_report(
            latitude, longitude, course, speed, comment
        )
        self.queue_message(message)

    async def start_session(
        self,
        rms_station: RMSStation,
    ) -> bool:
        """
        Start a Winlink session with an RMS station.

        Returns True if session established successfully.
        """
        session_id = hashlib.sha256(
            f"{self.callsign}{rms_station.callsign}{datetime.utcnow().isoformat()}".encode()
        ).hexdigest()[:12]

        self._current_session = WinlinkSession(
            session_id=session_id,
            rms_station=rms_station,
            state=SessionState.CONNECTING,
            started_at=datetime.utcnow(),
        )

        self._emit("session_started", self._current_session)

        try:
            # Set frequency
            if not await self.modem.set_frequency(rms_station.frequency):
                raise RuntimeError("Failed to set frequency")

            # Allow radio to settle
            await asyncio.sleep(1.0)

            # Call station
            if not await self.modem.call_station(rms_station.callsign):
                raise RuntimeError(f"Failed to connect to {rms_station.callsign}")

            self._current_session.state = SessionState.AUTHENTICATING

            # Winlink authentication would go here
            # This is simplified - real implementation would use B2F protocol

            self._current_session.state = SessionState.IDLE
            logger.info(f"Session established with {rms_station.callsign}")
            return True

        except Exception as e:
            self._current_session.state = SessionState.ERROR
            self._current_session.errors.append(str(e))
            logger.error(f"Session failed: {e}")
            self._emit("error", e)
            return False

    async def send_pending_messages(self) -> int:
        """
        Send all pending messages in the current session.

        Returns number of messages sent.
        """
        if not self._current_session or self._current_session.state == SessionState.ERROR:
            return 0

        messages = self.message_queue.get_pending_messages()
        sent_count = 0

        self._current_session.state = SessionState.SENDING

        for message in messages:
            try:
                # Serialize message
                data = json.dumps(message.to_dict()).encode("utf-8")

                # Send via modem
                if await self.modem.send_data(data):
                    self._current_session.bytes_sent += len(data)
                    self._current_session.messages_sent += 1
                    self.message_queue.mark_sent(message)
                    self._emit("message_sent", message)
                    sent_count += 1
                    logger.info(f"Sent message {message.message_id}")
                else:
                    logger.warning(f"Failed to send message {message.message_id}")

            except Exception as e:
                logger.error(f"Error sending message {message.message_id}: {e}")

        return sent_count

    async def receive_messages(self) -> List[WinlinkMessage]:
        """
        Receive messages in the current session.

        Returns list of received messages.
        """
        if not self._current_session:
            return []

        self._current_session.state = SessionState.RECEIVING
        received = []

        while True:
            data = await self.modem.receive_data(timeout=10.0)
            if not data:
                break

            try:
                msg_data = json.loads(data.decode("utf-8"))
                message = WinlinkMessage.from_dict(msg_data)

                # Decompress if needed
                if message.compressed:
                    message = MessageCompressor.decompress_message(message)

                self.message_queue.save_received(message)
                self._current_session.bytes_received += len(data)
                self._current_session.messages_received += 1
                received.append(message)
                self._emit("message_received", message)
                logger.info(f"Received message {message.message_id}")

            except Exception as e:
                logger.warning(f"Error processing received data: {e}")

        return received

    async def end_session(self) -> None:
        """End the current Winlink session."""
        if not self._current_session:
            return

        self._current_session.state = SessionState.DISCONNECTING
        self._current_session.ended_at = datetime.utcnow()

        # Log session statistics
        duration = self._current_session.duration
        logger.info(
            f"Session ended: {self._current_session.messages_sent} sent, "
            f"{self._current_session.messages_received} received, "
            f"duration: {duration}"
        )

        self._emit("session_ended", self._current_session)
        self._current_session = None

    async def automatic_session(self) -> Dict[str, Any]:
        """
        Perform an automatic Winlink session.

        Selects best RMS station based on propagation and
        sends/receives all pending messages.
        """
        results = {
            "success": False,
            "messages_sent": 0,
            "messages_received": 0,
            "rms_station": None,
            "duration": None,
            "errors": [],
        }

        # Get best frequencies/stations
        freq_recommendations = await self.scheduler.get_best_frequencies(
            target_grid="",  # Would be calculated based on RMS list
            time_window_hours=1,
        )

        if not freq_recommendations:
            results["errors"].append("No frequency recommendations available")
            return results

        # Try stations in order of preference
        for freq, snr, _ in freq_recommendations[:3]:
            # Find RMS on this frequency
            rms = self._find_rms_for_frequency(freq)
            if not rms:
                continue

            results["rms_station"] = rms.callsign

            if await self.start_session(rms):
                try:
                    results["messages_sent"] = await self.send_pending_messages()
                    received = await self.receive_messages()
                    results["messages_received"] = len(received)
                    results["success"] = True
                except Exception as e:
                    results["errors"].append(str(e))
                finally:
                    await self.end_session()
                    if self._current_session:
                        results["duration"] = str(self._current_session.duration)

                if results["success"]:
                    break

        return results

    def _find_rms_for_frequency(self, frequency: float) -> Optional[RMSStation]:
        """Find an RMS station on a given frequency."""
        for rms in self._rms_stations:
            if abs(rms.frequency - frequency) < 5:  # Within 5 kHz
                return rms
        return None

    def add_rms_station(self, station: RMSStation) -> None:
        """Add an RMS station to the known list."""
        self._rms_stations.append(station)

    def get_rms_stations(self) -> List[RMSStation]:
        """Get list of known RMS stations."""
        return list(self._rms_stations)

    async def get_status(self) -> Dict[str, Any]:
        """Get gateway status."""
        modem_status = await self.modem.get_status()

        return {
            "callsign": self.callsign,
            "modem": modem_status,
            "pending_messages": len(self.message_queue.get_pending_messages()),
            "current_session": self._current_session.session_id if self._current_session else None,
            "scheduled_sessions": len(self.scheduler.get_upcoming_sessions()),
            "known_rms_stations": len(self._rms_stations),
        }
