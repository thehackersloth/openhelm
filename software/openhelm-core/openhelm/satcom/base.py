"""
Base classes and utilities for satellite communication.

Provides common functionality for all satcom modules:
- Connection status tracking
- Message queuing for offline operation
- Compression utilities
- Cost estimation
"""

import asyncio
import gzip
import hashlib
import json
import logging
import sqlite3
import threading
import time
import zlib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum, auto
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Union
import base64

logger = logging.getLogger(__name__)


class ConnectionStatus(Enum):
    """Satellite connection status."""
    DISCONNECTED = auto()
    CONNECTING = auto()
    CONNECTED = auto()
    LIMITED = auto()  # Connected but limited bandwidth
    ERROR = auto()


class MessagePriority(Enum):
    """Message priority levels."""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    URGENT = 4
    EMERGENCY = 5  # SOS level


class MessageStatus(Enum):
    """Message delivery status."""
    QUEUED = auto()
    SENDING = auto()
    SENT = auto()
    DELIVERED = auto()
    FAILED = auto()
    CANCELLED = auto()


@dataclass
class Message:
    """
    Universal message container for satellite communications.

    Supports SMS, email, position reports, and data requests.
    """
    id: str
    type: str  # sms, email, position, weather, data
    destination: str
    content: str
    priority: MessagePriority = MessagePriority.NORMAL
    status: MessageStatus = MessageStatus.QUEUED
    created_at: float = field(default_factory=time.time)
    sent_at: Optional[float] = None
    delivered_at: Optional[float] = None
    retry_count: int = 0
    max_retries: int = 3
    compressed_size: Optional[int] = None
    original_size: Optional[int] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def compression_ratio(self) -> float:
        """Calculate compression ratio."""
        if self.compressed_size and self.original_size:
            return 1.0 - (self.compressed_size / self.original_size)
        return 0.0

    @property
    def age_seconds(self) -> float:
        """Message age in seconds."""
        return time.time() - self.created_at

    @property
    def is_expired(self) -> bool:
        """Check if message has exceeded retry limit."""
        return self.retry_count >= self.max_retries

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        data = asdict(self)
        data['priority'] = self.priority.value
        data['status'] = self.status.name
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Message":
        """Create from dictionary."""
        data['priority'] = MessagePriority(data['priority'])
        data['status'] = MessageStatus[data['status']]
        return cls(**data)


class CompressionEngine:
    """
    Multi-algorithm compression for satellite communications.

    Optimizes for minimal data transfer over expensive satellite links.
    Supports XGate-style compression for email.
    """

    # Common sailing abbreviations for text compression
    ABBREVIATIONS = {
        "position": "pos",
        "latitude": "lat",
        "longitude": "lon",
        "weather": "wx",
        "forecast": "fcst",
        "knots": "kts",
        "nautical miles": "nm",
        "degrees": "deg",
        "bearing": "brg",
        "course": "crs",
        "speed": "spd",
        "wind": "wnd",
        "current": "cur",
        "pressure": "prs",
        "temperature": "tmp",
        "visibility": "vis",
        "sailing": "slg",
        "anchored": "anch",
        "underway": "uw",
        "estimated": "est",
        "approximately": "approx",
        "regarding": "re",
        "information": "info",
        "message": "msg",
    }

    @classmethod
    def compress_text(cls, text: str, use_abbreviations: bool = True) -> Tuple[bytes, int, int]:
        """
        Compress text using multiple strategies.

        Returns: (compressed_data, original_size, compressed_size)
        """
        original = text
        original_size = len(text.encode('utf-8'))

        # Apply sailing abbreviations
        if use_abbreviations:
            text_lower = text.lower()
            for full, abbrev in cls.ABBREVIATIONS.items():
                text_lower = text_lower.replace(full, abbrev)
            # Try to preserve original case for proper nouns
            text = text_lower

        # Try multiple compression methods
        methods = [
            ('gzip', lambda t: gzip.compress(t.encode('utf-8'), compresslevel=9)),
            ('zlib', lambda t: zlib.compress(t.encode('utf-8'), level=9)),
        ]

        best_result = text.encode('utf-8')
        best_size = len(best_result)

        for name, compressor in methods:
            try:
                compressed = compressor(text)
                if len(compressed) < best_size:
                    best_result = compressed
                    best_size = len(compressed)
            except Exception as e:
                logger.debug(f"Compression method {name} failed: {e}")

        return best_result, original_size, best_size

    @classmethod
    def decompress(cls, data: bytes) -> str:
        """Decompress data, auto-detecting format."""
        # Try gzip first
        try:
            return gzip.decompress(data).decode('utf-8')
        except:
            pass

        # Try zlib
        try:
            return zlib.decompress(data).decode('utf-8')
        except:
            pass

        # Assume raw text
        return data.decode('utf-8')

    @classmethod
    def estimate_compressed_size(cls, text: str) -> int:
        """Estimate compressed size without actually compressing."""
        # Rough estimation: typical text compresses to ~30-40% of original
        original_size = len(text.encode('utf-8'))

        # Highly repetitive text compresses better
        unique_chars = len(set(text))
        repetition_factor = unique_chars / max(len(text), 1)

        # Estimate compression ratio (0.2 to 0.6)
        compression_ratio = 0.3 + (repetition_factor * 0.3)

        return int(original_size * compression_ratio)

    @classmethod
    def compress_binary(cls, data: bytes) -> Tuple[bytes, int, int]:
        """Compress binary data (attachments, GRIB files)."""
        original_size = len(data)
        compressed = gzip.compress(data, compresslevel=9)
        return compressed, original_size, len(compressed)


class MessageQueue:
    """
    Persistent message queue for offline operation.

    Stores messages in SQLite for durability across restarts.
    Supports priority ordering and retry tracking.
    """

    def __init__(self, db_path: Union[str, Path] = "/var/lib/openhelm/satcom_queue.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _init_db(self):
        """Initialize the database schema."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    type TEXT NOT NULL,
                    destination TEXT NOT NULL,
                    content TEXT NOT NULL,
                    priority INTEGER DEFAULT 2,
                    status TEXT DEFAULT 'QUEUED',
                    created_at REAL NOT NULL,
                    sent_at REAL,
                    delivered_at REAL,
                    retry_count INTEGER DEFAULT 0,
                    max_retries INTEGER DEFAULT 3,
                    compressed_size INTEGER,
                    original_size INTEGER,
                    metadata TEXT DEFAULT '{}'
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_status_priority
                ON messages(status, priority DESC, created_at ASC)
            """)
            conn.commit()

    def enqueue(self, message: Message) -> bool:
        """Add a message to the queue."""
        try:
            with self._lock:
                with sqlite3.connect(self.db_path) as conn:
                    conn.execute("""
                        INSERT OR REPLACE INTO messages
                        (id, type, destination, content, priority, status,
                         created_at, sent_at, delivered_at, retry_count,
                         max_retries, compressed_size, original_size, metadata)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        message.id,
                        message.type,
                        message.destination,
                        message.content,
                        message.priority.value,
                        message.status.name,
                        message.created_at,
                        message.sent_at,
                        message.delivered_at,
                        message.retry_count,
                        message.max_retries,
                        message.compressed_size,
                        message.original_size,
                        json.dumps(message.metadata),
                    ))
                    conn.commit()
            logger.info(f"Enqueued message {message.id}")
            return True
        except Exception as e:
            logger.error(f"Failed to enqueue message: {e}")
            return False

    def dequeue(self, count: int = 1) -> List[Message]:
        """
        Get next messages to send, ordered by priority and age.

        Does not remove from queue - use update_status() after send.
        """
        messages = []
        try:
            with self._lock:
                with sqlite3.connect(self.db_path) as conn:
                    cursor = conn.execute("""
                        SELECT * FROM messages
                        WHERE status = 'QUEUED'
                        ORDER BY priority DESC, created_at ASC
                        LIMIT ?
                    """, (count,))

                    for row in cursor.fetchall():
                        messages.append(self._row_to_message(row))
        except Exception as e:
            logger.error(f"Failed to dequeue messages: {e}")

        return messages

    def update_status(
        self,
        message_id: str,
        status: MessageStatus,
        increment_retry: bool = False,
    ) -> bool:
        """Update message status."""
        try:
            with self._lock:
                with sqlite3.connect(self.db_path) as conn:
                    if status == MessageStatus.SENT:
                        conn.execute("""
                            UPDATE messages
                            SET status = ?, sent_at = ?
                            WHERE id = ?
                        """, (status.name, time.time(), message_id))
                    elif status == MessageStatus.DELIVERED:
                        conn.execute("""
                            UPDATE messages
                            SET status = ?, delivered_at = ?
                            WHERE id = ?
                        """, (status.name, time.time(), message_id))
                    elif increment_retry:
                        conn.execute("""
                            UPDATE messages
                            SET status = ?, retry_count = retry_count + 1
                            WHERE id = ?
                        """, (status.name, message_id))
                    else:
                        conn.execute("""
                            UPDATE messages
                            SET status = ?
                            WHERE id = ?
                        """, (status.name, message_id))
                    conn.commit()
            return True
        except Exception as e:
            logger.error(f"Failed to update message status: {e}")
            return False

    def get_pending_count(self) -> int:
        """Get count of pending messages."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute(
                    "SELECT COUNT(*) FROM messages WHERE status = 'QUEUED'"
                )
                return cursor.fetchone()[0]
        except Exception as e:
            logger.error(f"Failed to get pending count: {e}")
            return 0

    def get_statistics(self) -> Dict[str, Any]:
        """Get queue statistics."""
        stats = {
            "queued": 0,
            "sending": 0,
            "sent": 0,
            "delivered": 0,
            "failed": 0,
            "total_size_bytes": 0,
            "oldest_queued_age": 0,
        }

        try:
            with sqlite3.connect(self.db_path) as conn:
                for status in ["QUEUED", "SENDING", "SENT", "DELIVERED", "FAILED"]:
                    cursor = conn.execute(
                        "SELECT COUNT(*) FROM messages WHERE status = ?",
                        (status,)
                    )
                    stats[status.lower()] = cursor.fetchone()[0]

                # Total size
                cursor = conn.execute(
                    "SELECT SUM(COALESCE(compressed_size, LENGTH(content))) FROM messages"
                )
                stats["total_size_bytes"] = cursor.fetchone()[0] or 0

                # Oldest queued message
                cursor = conn.execute("""
                    SELECT MIN(created_at) FROM messages WHERE status = 'QUEUED'
                """)
                oldest = cursor.fetchone()[0]
                if oldest:
                    stats["oldest_queued_age"] = time.time() - oldest
        except Exception as e:
            logger.error(f"Failed to get statistics: {e}")

        return stats

    def cleanup_old_messages(self, max_age_days: int = 30) -> int:
        """Remove old delivered/failed messages."""
        cutoff = time.time() - (max_age_days * 86400)
        try:
            with self._lock:
                with sqlite3.connect(self.db_path) as conn:
                    cursor = conn.execute("""
                        DELETE FROM messages
                        WHERE status IN ('DELIVERED', 'FAILED', 'CANCELLED')
                        AND created_at < ?
                    """, (cutoff,))
                    conn.commit()
                    return cursor.rowcount
        except Exception as e:
            logger.error(f"Failed to cleanup old messages: {e}")
            return 0

    def _row_to_message(self, row: tuple) -> Message:
        """Convert database row to Message object."""
        return Message(
            id=row[0],
            type=row[1],
            destination=row[2],
            content=row[3],
            priority=MessagePriority(row[4]),
            status=MessageStatus[row[5]],
            created_at=row[6],
            sent_at=row[7],
            delivered_at=row[8],
            retry_count=row[9],
            max_retries=row[10],
            compressed_size=row[11],
            original_size=row[12],
            metadata=json.loads(row[13]) if row[13] else {},
        )


class SatcomProvider(ABC):
    """
    Abstract base class for satellite communication providers.

    All providers must support offline operation with message queuing.
    """

    def __init__(self, queue: Optional[MessageQueue] = None):
        self.queue = queue or MessageQueue()
        self._status = ConnectionStatus.DISCONNECTED
        self._status_callbacks: List[Callable[[ConnectionStatus], None]] = []
        self._message_callbacks: List[Callable[[Message], None]] = []

    @property
    def status(self) -> ConnectionStatus:
        """Current connection status."""
        return self._status

    @status.setter
    def status(self, value: ConnectionStatus):
        """Update status and notify callbacks."""
        if value != self._status:
            old_status = self._status
            self._status = value
            logger.info(f"{self.__class__.__name__} status: {old_status.name} -> {value.name}")
            for callback in self._status_callbacks:
                try:
                    callback(value)
                except Exception as e:
                    logger.error(f"Status callback error: {e}")

    def on_status_change(self, callback: Callable[[ConnectionStatus], None]):
        """Register status change callback."""
        self._status_callbacks.append(callback)

    def on_message_received(self, callback: Callable[[Message], None]):
        """Register incoming message callback."""
        self._message_callbacks.append(callback)

    def _notify_message(self, message: Message):
        """Notify callbacks of received message."""
        for callback in self._message_callbacks:
            try:
                callback(message)
            except Exception as e:
                logger.error(f"Message callback error: {e}")

    @abstractmethod
    async def connect(self) -> bool:
        """Establish connection to satellite service."""
        pass

    @abstractmethod
    async def disconnect(self) -> None:
        """Disconnect from satellite service."""
        pass

    @abstractmethod
    async def send_message(self, message: Message) -> bool:
        """
        Send a message.

        If offline, queues the message for later delivery.
        """
        pass

    @abstractmethod
    async def check_messages(self) -> List[Message]:
        """Check for incoming messages."""
        pass

    async def process_queue(self) -> int:
        """
        Process queued messages when connected.

        Returns number of messages sent.
        """
        if self._status != ConnectionStatus.CONNECTED:
            return 0

        sent = 0
        messages = self.queue.dequeue(count=10)

        for message in messages:
            self.queue.update_status(message.id, MessageStatus.SENDING)

            try:
                if await self.send_message(message):
                    self.queue.update_status(message.id, MessageStatus.SENT)
                    sent += 1
                else:
                    self.queue.update_status(
                        message.id,
                        MessageStatus.QUEUED if not message.is_expired else MessageStatus.FAILED,
                        increment_retry=True
                    )
            except Exception as e:
                logger.error(f"Failed to send message {message.id}: {e}")
                self.queue.update_status(
                    message.id,
                    MessageStatus.QUEUED if not message.is_expired else MessageStatus.FAILED,
                    increment_retry=True
                )

        return sent

    @abstractmethod
    def get_cost_estimate(self, message: Message) -> float:
        """Estimate cost to send message in USD."""
        pass

    def get_statistics(self) -> Dict[str, Any]:
        """Get provider statistics."""
        return {
            "status": self._status.name,
            "queue": self.queue.get_statistics(),
        }


class CostCalculator:
    """
    Utility for calculating satellite communication costs.

    Rates are approximate and should be updated based on actual plan.
    """

    # Approximate rates in USD
    IRIDIUM_SMS_RATE = 0.50  # per SMS (up to 160 chars)
    IRIDIUM_EMAIL_RATE = 0.15  # per KB compressed
    IRIDIUM_VOICE_RATE = 1.50  # per minute

    STARLINK_UNLIMITED_MONTHLY = 150.00  # Maritime plan varies

    @classmethod
    def estimate_iridium_sms_cost(cls, text: str) -> float:
        """Estimate cost for SMS via Iridium."""
        # SMS are 160 chars each
        num_sms = (len(text) + 159) // 160
        return num_sms * cls.IRIDIUM_SMS_RATE

    @classmethod
    def estimate_iridium_email_cost(cls, content: str, attachments_bytes: int = 0) -> float:
        """Estimate cost for email via Iridium."""
        compressed, _, compressed_size = CompressionEngine.compress_text(content)
        total_kb = (compressed_size + attachments_bytes) / 1024
        return total_kb * cls.IRIDIUM_EMAIL_RATE

    @classmethod
    def estimate_starlink_cost(cls, data_gb: float, unlimited: bool = True) -> float:
        """Estimate Starlink data cost."""
        if unlimited:
            return 0.0  # Included in monthly plan
        # Metered plans vary significantly
        return data_gb * 0.50  # Rough estimate


def generate_message_id() -> str:
    """Generate unique message ID."""
    timestamp = int(time.time() * 1000)
    random_part = hashlib.sha256(f"{timestamp}{time.time_ns()}".encode()).hexdigest()[:8]
    return f"msg_{timestamp}_{random_part}"
