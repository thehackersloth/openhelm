"""
Offshore Email Gateway for OpenHelm.

Provides Sailmail/Winlink-style email services for offshore communication:
- Message compression for minimal satellite bandwidth
- Email queue for offline operation
- Attachment compression
- Priority messaging
- Auto-request weather data

Supports COMPLETELY OFFLINE operation with message queuing.
"""

import asyncio
import base64
import gzip
import hashlib
import json
import logging
import mimetypes
import os
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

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


@dataclass
class EmailAttachment:
    """Email attachment container."""
    filename: str
    content: bytes
    content_type: str
    original_size: int
    compressed_size: int = 0

    @property
    def compression_ratio(self) -> float:
        """Calculate compression ratio."""
        if self.compressed_size and self.original_size:
            return 1.0 - (self.compressed_size / self.original_size)
        return 0.0


@dataclass
class EmailMessage:
    """
    Email message container.

    Extends base Message with email-specific fields.
    """
    id: str
    to: List[str]
    subject: str
    body: str
    cc: List[str] = field(default_factory=list)
    bcc: List[str] = field(default_factory=list)
    reply_to: Optional[str] = None
    attachments: List[EmailAttachment] = field(default_factory=list)
    priority: MessagePriority = MessagePriority.NORMAL
    compress: bool = True
    created_at: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)

    # Size tracking
    original_size: int = 0
    compressed_size: int = 0

    def to_message(self) -> Message:
        """Convert to base Message for queuing."""
        return Message(
            id=self.id,
            type="email",
            destination=",".join(self.to),
            content=json.dumps({
                "to": self.to,
                "cc": self.cc,
                "bcc": self.bcc,
                "subject": self.subject,
                "body": self.body,
                "reply_to": self.reply_to,
                "attachments": [
                    {
                        "filename": a.filename,
                        "content": base64.b64encode(a.content).decode(),
                        "content_type": a.content_type,
                        "original_size": a.original_size,
                    }
                    for a in self.attachments
                ],
            }),
            priority=self.priority,
            original_size=self.original_size,
            compressed_size=self.compressed_size,
            metadata=self.metadata,
            created_at=self.created_at,
        )

    @classmethod
    def from_message(cls, msg: Message) -> "EmailMessage":
        """Create from base Message."""
        data = json.loads(msg.content)
        attachments = [
            EmailAttachment(
                filename=a["filename"],
                content=base64.b64decode(a["content"]),
                content_type=a["content_type"],
                original_size=a["original_size"],
            )
            for a in data.get("attachments", [])
        ]
        return cls(
            id=msg.id,
            to=data["to"],
            cc=data.get("cc", []),
            bcc=data.get("bcc", []),
            subject=data["subject"],
            body=data["body"],
            reply_to=data.get("reply_to"),
            attachments=attachments,
            priority=msg.priority,
            created_at=msg.created_at,
            metadata=msg.metadata,
        )


@dataclass
class EmailConfig:
    """Email gateway configuration."""
    # Outgoing server (for land-based sending)
    smtp_host: str = "localhost"
    smtp_port: int = 587
    smtp_user: Optional[str] = None
    smtp_password: Optional[str] = None
    smtp_tls: bool = True

    # Incoming server
    imap_host: str = "localhost"
    imap_port: int = 993
    imap_user: Optional[str] = None
    imap_password: Optional[str] = None
    imap_tls: bool = True

    # Sailmail/Winlink settings
    sailmail_callsign: Optional[str] = None
    winlink_address: Optional[str] = None

    # Compression settings
    max_attachment_kb: int = 100  # Max per attachment
    max_total_kb: int = 500  # Max total message size
    auto_compress: bool = True
    jpeg_quality: int = 60  # For image compression

    # Weather auto-request
    auto_weather: bool = True
    weather_request_interval: int = 21600  # 6 hours


# Maximum sizes for satellite email (in bytes)
MAX_SAILMAIL_SIZE = 25 * 1024  # 25KB
MAX_WINLINK_SIZE = 120 * 1024  # 120KB compressed


class OffshoreEmailGateway(SatcomProvider):
    """
    Offshore email gateway with Sailmail/Winlink-style compression.

    Supports completely offline operation by queuing emails
    and sending when connectivity becomes available.
    """

    # Auto-weather request addresses
    SAILDOCS = "query@saildocs.com"
    UGRIB = "gribs@globalmarinenet.com"

    def __init__(
        self,
        config: Optional[EmailConfig] = None,
        queue: Optional[MessageQueue] = None,
        data_dir: Union[str, Path] = "/var/lib/openhelm/email",
    ):
        super().__init__(queue)
        self.config = config or EmailConfig()
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)

        # Email storage
        self.inbox_dir = self.data_dir / "inbox"
        self.outbox_dir = self.data_dir / "outbox"
        self.sent_dir = self.data_dir / "sent"
        self.drafts_dir = self.data_dir / "drafts"

        for d in [self.inbox_dir, self.outbox_dir, self.sent_dir, self.drafts_dir]:
            d.mkdir(exist_ok=True)

        # Callbacks
        self._email_callbacks: List[Callable[[EmailMessage], None]] = []

        # Auto-weather state
        self._last_weather_request: float = 0
        self._auto_weather_task: Optional[asyncio.Task] = None

    async def connect(self) -> bool:
        """
        Connect to email services.

        For satellite operation, this checks if the data link is available.
        """
        # Check if we have any connectivity
        # In real implementation, this would check Iridium/Starlink status
        self.status = ConnectionStatus.CONNECTED
        logger.info("Email gateway connected")

        # Start auto-weather if enabled
        if self.config.auto_weather:
            self._auto_weather_task = asyncio.create_task(self._auto_weather_loop())

        return True

    async def disconnect(self) -> None:
        """Disconnect email gateway."""
        if self._auto_weather_task:
            self._auto_weather_task.cancel()

        self.status = ConnectionStatus.DISCONNECTED
        logger.info("Email gateway disconnected")

    async def send_message(self, message: Message) -> bool:
        """Send an email message."""
        if message.type != "email":
            logger.error(f"Invalid message type for email gateway: {message.type}")
            return False

        # Parse email from message
        email = EmailMessage.from_message(message)

        # Compress if enabled
        if self.config.auto_compress:
            email = await self._compress_email(email)

        # Check size limits
        total_size = email.compressed_size or self._calculate_size(email)

        if total_size > MAX_WINLINK_SIZE:
            logger.error(f"Email too large: {total_size} bytes (max {MAX_WINLINK_SIZE})")
            return False

        # If offline, queue for later
        if self.status != ConnectionStatus.CONNECTED:
            self.queue.enqueue(message)
            logger.info(f"Queued email {message.id} (offline)")
            return False

        # Try to send
        try:
            sent = await self._send_via_satellite(email)
            if sent:
                # Move to sent folder
                self._save_email(email, self.sent_dir)
                return True
            else:
                self.queue.enqueue(message)
                return False
        except Exception as e:
            logger.error(f"Failed to send email: {e}")
            self.queue.enqueue(message)
            return False

    async def check_messages(self) -> List[Message]:
        """Check for incoming emails."""
        if self.status != ConnectionStatus.CONNECTED:
            return []

        messages = []

        try:
            # In real implementation, fetch from satellite mail service
            # For now, check local inbox
            for email_file in self.inbox_dir.glob("*.json"):
                try:
                    with open(email_file) as f:
                        data = json.load(f)
                    email = self._dict_to_email(data)
                    msg = email.to_message()
                    messages.append(msg)
                    self._notify_message(msg)

                    for callback in self._email_callbacks:
                        try:
                            callback(email)
                        except Exception as e:
                            logger.error(f"Email callback error: {e}")
                except Exception as e:
                    logger.error(f"Failed to process email {email_file}: {e}")

        except Exception as e:
            logger.error(f"Failed to check emails: {e}")

        return messages

    def on_email_received(self, callback: Callable[[EmailMessage], None]):
        """Register callback for incoming emails."""
        self._email_callbacks.append(callback)

    async def compose_email(
        self,
        to: Union[str, List[str]],
        subject: str,
        body: str,
        cc: Optional[List[str]] = None,
        attachments: Optional[List[Tuple[str, bytes]]] = None,
        priority: MessagePriority = MessagePriority.NORMAL,
        send_immediately: bool = False,
    ) -> EmailMessage:
        """
        Compose a new email.

        Args:
            to: Recipient address(es)
            subject: Email subject
            body: Email body text
            cc: CC recipients
            attachments: List of (filename, content) tuples
            priority: Message priority
            send_immediately: Send now or save as draft

        Returns:
            EmailMessage object
        """
        if isinstance(to, str):
            to = [to]

        email = EmailMessage(
            id=generate_message_id(),
            to=to,
            cc=cc or [],
            subject=subject,
            body=body,
            priority=priority,
        )

        # Add attachments
        if attachments:
            for filename, content in attachments:
                attachment = await self._prepare_attachment(filename, content)
                if attachment:
                    email.attachments.append(attachment)

        # Calculate sizes
        email.original_size = self._calculate_size(email)

        # Compress
        if self.config.auto_compress:
            email = await self._compress_email(email)

        if send_immediately:
            msg = email.to_message()
            await self.send_message(msg)
        else:
            # Save as draft
            self._save_email(email, self.drafts_dir)

        return email

    async def _compress_email(self, email: EmailMessage) -> EmailMessage:
        """Compress email body and attachments."""
        # Compress body text
        compressed_body, orig_size, comp_size = CompressionEngine.compress_text(
            email.body, use_abbreviations=True
        )
        email.compressed_size = comp_size
        email.original_size = orig_size

        # Store compressed body (base64 for JSON safety)
        email.metadata["compressed_body"] = base64.b64encode(compressed_body).decode()

        # Compress attachments
        for attachment in email.attachments:
            compressed, _, comp_size = CompressionEngine.compress_binary(attachment.content)
            attachment.compressed_size = comp_size
            attachment.content = compressed  # Replace with compressed

        logger.info(
            f"Email compressed: body {orig_size}->{comp_size} bytes "
            f"({email.compression_ratio*100:.1f}% saved)"
        )

        return email

    async def _prepare_attachment(
        self,
        filename: str,
        content: bytes,
    ) -> Optional[EmailAttachment]:
        """Prepare and compress attachment."""
        original_size = len(content)

        # Check size limit
        if original_size > self.config.max_attachment_kb * 1024:
            logger.warning(
                f"Attachment {filename} too large: {original_size} bytes "
                f"(max {self.config.max_attachment_kb}KB)"
            )
            return None

        # Detect content type
        content_type, _ = mimetypes.guess_type(filename)
        content_type = content_type or "application/octet-stream"

        # Compress images more aggressively
        if content_type.startswith("image/") and self.config.auto_compress:
            content = await self._compress_image(content, self.config.jpeg_quality)

        # General compression
        compressed, _, compressed_size = CompressionEngine.compress_binary(content)

        return EmailAttachment(
            filename=filename,
            content=compressed,
            content_type=content_type,
            original_size=original_size,
            compressed_size=compressed_size,
        )

    async def _compress_image(self, data: bytes, quality: int) -> bytes:
        """
        Compress image for satellite transmission.

        Reduces quality and converts to JPEG if possible.
        """
        try:
            from PIL import Image
            import io

            img = Image.open(io.BytesIO(data))

            # Convert to RGB if needed (for JPEG)
            if img.mode in ('RGBA', 'P'):
                img = img.convert('RGB')

            # Resize if very large
            max_dimension = 800
            if max(img.size) > max_dimension:
                ratio = max_dimension / max(img.size)
                new_size = (int(img.size[0] * ratio), int(img.size[1] * ratio))
                img = img.resize(new_size, Image.Resampling.LANCZOS)

            # Save as JPEG
            output = io.BytesIO()
            img.save(output, format='JPEG', quality=quality, optimize=True)
            return output.getvalue()

        except ImportError:
            logger.debug("PIL not available, skipping image compression")
            return data
        except Exception as e:
            logger.error(f"Image compression failed: {e}")
            return data

    async def _send_via_satellite(self, email: EmailMessage) -> bool:
        """
        Send email via satellite link.

        Uses Sailmail/Winlink protocol or Iridium data.
        """
        logger.info(f"Sending email to {email.to}")

        # Build MIME message
        if email.attachments:
            msg = MIMEMultipart()
            msg.attach(MIMEText(email.body, 'plain'))

            for attachment in email.attachments:
                part = MIMEBase('application', 'octet-stream')
                part.set_payload(attachment.content)
                encoders.encode_base64(part)
                part.add_header(
                    'Content-Disposition',
                    f'attachment; filename="{attachment.filename}"'
                )
                msg.attach(part)
        else:
            msg = MIMEText(email.body, 'plain')

        msg['Subject'] = email.subject
        msg['To'] = ', '.join(email.to)
        if email.cc:
            msg['Cc'] = ', '.join(email.cc)
        if email.reply_to:
            msg['Reply-To'] = email.reply_to

        # In real implementation, send via satellite modem
        # This is a placeholder for the actual send logic

        logger.info(f"Email sent: {email.id}")
        return True

    def _calculate_size(self, email: EmailMessage) -> int:
        """Calculate total email size in bytes."""
        size = len(email.subject.encode()) + len(email.body.encode())
        for attachment in email.attachments:
            size += attachment.original_size
        return size

    def _save_email(self, email: EmailMessage, folder: Path):
        """Save email to local storage."""
        email_file = folder / f"{email.id}.json"
        with open(email_file, 'w') as f:
            json.dump(self._email_to_dict(email), f, indent=2)

    def _email_to_dict(self, email: EmailMessage) -> Dict[str, Any]:
        """Convert email to dictionary for storage."""
        return {
            "id": email.id,
            "to": email.to,
            "cc": email.cc,
            "bcc": email.bcc,
            "subject": email.subject,
            "body": email.body,
            "reply_to": email.reply_to,
            "attachments": [
                {
                    "filename": a.filename,
                    "content": base64.b64encode(a.content).decode(),
                    "content_type": a.content_type,
                    "original_size": a.original_size,
                    "compressed_size": a.compressed_size,
                }
                for a in email.attachments
            ],
            "priority": email.priority.value,
            "created_at": email.created_at,
            "original_size": email.original_size,
            "compressed_size": email.compressed_size,
            "metadata": email.metadata,
        }

    def _dict_to_email(self, data: Dict[str, Any]) -> EmailMessage:
        """Convert dictionary to EmailMessage."""
        return EmailMessage(
            id=data["id"],
            to=data["to"],
            cc=data.get("cc", []),
            bcc=data.get("bcc", []),
            subject=data["subject"],
            body=data["body"],
            reply_to=data.get("reply_to"),
            attachments=[
                EmailAttachment(
                    filename=a["filename"],
                    content=base64.b64decode(a["content"]),
                    content_type=a["content_type"],
                    original_size=a["original_size"],
                    compressed_size=a.get("compressed_size", 0),
                )
                for a in data.get("attachments", [])
            ],
            priority=MessagePriority(data.get("priority", 2)),
            created_at=data.get("created_at", time.time()),
            original_size=data.get("original_size", 0),
            compressed_size=data.get("compressed_size", 0),
            metadata=data.get("metadata", {}),
        )

    # ========== Auto Weather Request ==========

    async def _auto_weather_loop(self):
        """Automatic weather request loop."""
        while True:
            try:
                await asyncio.sleep(60)  # Check every minute

                if not self.config.auto_weather:
                    continue

                elapsed = time.time() - self._last_weather_request
                if elapsed >= self.config.weather_request_interval:
                    await self._request_auto_weather()
                    self._last_weather_request = time.time()

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Auto weather error: {e}")

    async def _request_auto_weather(self):
        """Request weather data automatically based on position."""
        # Get current position from navigation system
        # In real implementation, get from Signal K or GPS

        # Default to a region around current position
        # Format Saildocs request
        request_body = "send GFS:35N,45N,120W,130W|1,1|0,72,6|WIND,PRESS"

        await self.compose_email(
            to=self.SAILDOCS,
            subject="weather request",
            body=request_body,
            priority=MessagePriority.LOW,
            send_immediately=True,
        )

        logger.info("Auto weather request sent")

    async def request_weather(
        self,
        lat_min: float,
        lat_max: float,
        lon_min: float,
        lon_max: float,
        hours: int = 72,
        parameters: List[str] = None,
    ) -> str:
        """
        Request GRIB weather data via email.

        Returns message ID for tracking.
        """
        if parameters is None:
            parameters = ["WIND", "PRESS", "WAVES"]

        # Format coordinates for Saildocs
        lat_s = f"{abs(lat_min):.0f}{'N' if lat_min >= 0 else 'S'}"
        lat_n = f"{abs(lat_max):.0f}{'N' if lat_max >= 0 else 'S'}"
        lon_w = f"{abs(lon_min):.0f}{'W' if lon_min <= 0 else 'E'}"
        lon_e = f"{abs(lon_max):.0f}{'W' if lon_max <= 0 else 'E'}"

        request = f"send GFS:{lat_s},{lat_n},{lon_w},{lon_e}|1,1|0,{hours},6|{','.join(parameters)}"

        email = await self.compose_email(
            to=self.SAILDOCS,
            subject="GRIB request",
            body=request,
            priority=MessagePriority.HIGH,
            send_immediately=True,
        )

        return email.id

    def get_cost_estimate(self, message: Message) -> float:
        """Estimate cost to send email."""
        email = EmailMessage.from_message(message)
        attachment_size = sum(a.compressed_size or a.original_size for a in email.attachments)
        return CostCalculator.estimate_iridium_email_cost(
            email.body, attachment_size
        )

    def estimate_compression(self, body: str, attachments: List[Tuple[str, bytes]] = None) -> Dict[str, Any]:
        """
        Estimate compression for a message before sending.

        Returns size estimates and cost.
        """
        # Body compression estimate
        body_original = len(body.encode())
        body_compressed = CompressionEngine.estimate_compressed_size(body)

        # Attachments
        attachment_original = 0
        attachment_compressed = 0

        if attachments:
            for filename, content in attachments:
                attachment_original += len(content)
                # Estimate 40% compression for general files
                attachment_compressed += int(len(content) * 0.6)

        total_original = body_original + attachment_original
        total_compressed = body_compressed + attachment_compressed

        # Cost estimate (using Iridium email rates)
        cost = (total_compressed / 1024) * CostCalculator.IRIDIUM_EMAIL_RATE

        return {
            "body_original": body_original,
            "body_compressed": body_compressed,
            "body_ratio": 1.0 - (body_compressed / body_original) if body_original else 0,
            "attachments_original": attachment_original,
            "attachments_compressed": attachment_compressed,
            "total_original": total_original,
            "total_compressed": total_compressed,
            "compression_ratio": 1.0 - (total_compressed / total_original) if total_original else 0,
            "estimated_cost_usd": cost,
            "within_sailmail_limit": total_compressed <= MAX_SAILMAIL_SIZE,
            "within_winlink_limit": total_compressed <= MAX_WINLINK_SIZE,
        }

    def get_statistics(self) -> Dict[str, Any]:
        """Get email gateway statistics."""
        stats = super().get_statistics()

        # Count emails in each folder
        stats.update({
            "inbox_count": len(list(self.inbox_dir.glob("*.json"))),
            "outbox_count": len(list(self.outbox_dir.glob("*.json"))),
            "sent_count": len(list(self.sent_dir.glob("*.json"))),
            "drafts_count": len(list(self.drafts_dir.glob("*.json"))),
            "auto_weather_enabled": self.config.auto_weather,
            "last_weather_request": self._last_weather_request,
        })

        return stats
