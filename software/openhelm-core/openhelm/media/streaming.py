"""
Multi-room streaming for OpenHelm.

Enables streaming media to tablets, phones, and Chromecast devices
throughout the boat with synchronized playback for group viewing
and seamless device handoff.
"""

import asyncio
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set

import aiohttp

logger = logging.getLogger(__name__)


class PlaybackState(Enum):
    """Playback state."""
    IDLE = "idle"
    PLAYING = "playing"
    PAUSED = "paused"
    BUFFERING = "buffering"
    STOPPED = "stopped"


class DeviceType(Enum):
    """Streaming device types."""
    CHROMECAST = "chromecast"
    TABLET = "tablet"
    PHONE = "phone"
    BROWSER = "browser"
    SMART_TV = "smart_tv"
    DLNA = "dlna"


@dataclass
class StreamDevice:
    """Represents a streaming device."""
    id: str
    name: str
    device_type: DeviceType
    ip_address: str
    capabilities: List[str] = field(default_factory=list)
    is_online: bool = True
    last_seen: datetime = field(default_factory=datetime.now)
    volume: float = 1.0
    muted: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "device_type": self.device_type.value,
            "ip_address": self.ip_address,
            "capabilities": self.capabilities,
            "is_online": self.is_online,
            "last_seen": self.last_seen.isoformat(),
            "volume": self.volume,
            "muted": self.muted,
        }


@dataclass
class StreamSession:
    """Represents an active streaming session."""
    id: str
    media_id: str
    media_name: str
    device_id: str
    state: PlaybackState = PlaybackState.IDLE
    position_seconds: float = 0.0
    duration_seconds: float = 0.0
    volume: float = 1.0
    muted: bool = False
    started_time: datetime = field(default_factory=datetime.now)
    last_update: datetime = field(default_factory=datetime.now)

    # Sync group for synchronized playback
    sync_group_id: Optional[str] = None
    is_sync_leader: bool = False

    # User info
    user_id: Optional[str] = None
    user_name: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "media_id": self.media_id,
            "media_name": self.media_name,
            "device_id": self.device_id,
            "state": self.state.value,
            "position_seconds": self.position_seconds,
            "duration_seconds": self.duration_seconds,
            "volume": self.volume,
            "muted": self.muted,
            "started_time": self.started_time.isoformat(),
            "last_update": self.last_update.isoformat(),
            "sync_group_id": self.sync_group_id,
            "is_sync_leader": self.is_sync_leader,
            "user_id": self.user_id,
            "user_name": self.user_name,
            "progress_percent": (
                (self.position_seconds / self.duration_seconds * 100)
                if self.duration_seconds > 0 else 0
            ),
        }


@dataclass
class SyncGroup:
    """Group of devices playing synchronized content."""
    id: str
    name: str
    leader_session_id: str
    member_session_ids: Set[str] = field(default_factory=set)
    media_id: str = ""
    position_seconds: float = 0.0
    state: PlaybackState = PlaybackState.IDLE
    created_time: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "leader_session_id": self.leader_session_id,
            "member_session_ids": list(self.member_session_ids),
            "media_id": self.media_id,
            "position_seconds": self.position_seconds,
            "state": self.state.value,
            "created_time": self.created_time.isoformat(),
        }


class ChromecastController:
    """Controller for Chromecast devices."""

    def __init__(self):
        self._devices: Dict[str, StreamDevice] = {}
        self._discovery_running = False

    async def discover_devices(self, timeout: float = 10.0) -> List[StreamDevice]:
        """Discover Chromecast devices on the network."""
        logger.info(f"Discovering Chromecast devices (timeout: {timeout}s)")
        # Would use pychromecast library in production
        # For now, return cached devices
        return list(self._devices.values())

    async def connect(self, device_id: str) -> bool:
        """Connect to a Chromecast device."""
        if device_id not in self._devices:
            logger.warning(f"Chromecast not found: {device_id}")
            return False
        logger.info(f"Connected to Chromecast: {self._devices[device_id].name}")
        return True

    async def cast_media(
        self,
        device_id: str,
        media_url: str,
        content_type: str = "video/mp4",
        title: Optional[str] = None,
        thumb_url: Optional[str] = None,
    ) -> bool:
        """Cast media to a Chromecast device."""
        if device_id not in self._devices:
            return False

        logger.info(f"Casting to {self._devices[device_id].name}: {title or media_url}")
        # Would use pychromecast MediaController
        return True

    async def play(self, device_id: str) -> bool:
        """Resume playback on Chromecast."""
        return device_id in self._devices

    async def pause(self, device_id: str) -> bool:
        """Pause playback on Chromecast."""
        return device_id in self._devices

    async def stop(self, device_id: str) -> bool:
        """Stop playback on Chromecast."""
        return device_id in self._devices

    async def seek(self, device_id: str, position_seconds: float) -> bool:
        """Seek to position on Chromecast."""
        return device_id in self._devices

    async def set_volume(self, device_id: str, volume: float) -> bool:
        """Set volume on Chromecast (0.0 to 1.0)."""
        if device_id in self._devices:
            self._devices[device_id].volume = max(0.0, min(1.0, volume))
            return True
        return False

    async def get_status(self, device_id: str) -> Optional[Dict[str, Any]]:
        """Get playback status from Chromecast."""
        if device_id not in self._devices:
            return None
        return {
            "state": PlaybackState.IDLE.value,
            "position": 0,
            "duration": 0,
            "volume": self._devices[device_id].volume,
        }


class MultiRoomController:
    """
    Controller for synchronized multi-room playback.

    Enables group viewing where multiple devices play the same
    content in sync.
    """

    def __init__(self):
        self._sync_groups: Dict[str, SyncGroup] = {}
        self._sessions: Dict[str, StreamSession] = {}
        self._sync_tolerance_ms: float = 500  # Max allowed drift

    def create_sync_group(
        self,
        name: str,
        leader_session: StreamSession,
    ) -> SyncGroup:
        """Create a new sync group with a leader session."""
        group_id = f"sync_{uuid.uuid4().hex[:8]}"
        group = SyncGroup(
            id=group_id,
            name=name,
            leader_session_id=leader_session.id,
            media_id=leader_session.media_id,
            position_seconds=leader_session.position_seconds,
            state=leader_session.state,
        )
        group.member_session_ids.add(leader_session.id)

        leader_session.sync_group_id = group_id
        leader_session.is_sync_leader = True

        self._sync_groups[group_id] = group
        logger.info(f"Created sync group '{name}' with leader {leader_session.device_id}")
        return group

    def join_sync_group(
        self,
        group_id: str,
        session: StreamSession,
    ) -> bool:
        """Add a session to a sync group."""
        group = self._sync_groups.get(group_id)
        if not group:
            return False

        group.member_session_ids.add(session.id)
        session.sync_group_id = group_id
        session.is_sync_leader = False

        logger.info(f"Session {session.device_id} joined sync group '{group.name}'")
        return True

    def leave_sync_group(self, session: StreamSession) -> bool:
        """Remove a session from its sync group."""
        if not session.sync_group_id:
            return False

        group = self._sync_groups.get(session.sync_group_id)
        if not group:
            return False

        group.member_session_ids.discard(session.id)

        # If leader leaves, promote another member or dissolve group
        if session.is_sync_leader:
            if group.member_session_ids:
                new_leader_id = next(iter(group.member_session_ids))
                new_leader = self._sessions.get(new_leader_id)
                if new_leader:
                    new_leader.is_sync_leader = True
                    group.leader_session_id = new_leader_id
                    logger.info(f"Promoted {new_leader.device_id} to sync leader")
            else:
                del self._sync_groups[group.id]
                logger.info(f"Dissolved sync group '{group.name}'")

        session.sync_group_id = None
        session.is_sync_leader = False
        return True

    def get_sync_group(self, group_id: str) -> Optional[SyncGroup]:
        """Get a sync group by ID."""
        return self._sync_groups.get(group_id)

    def get_sync_groups(self) -> List[SyncGroup]:
        """Get all sync groups."""
        return list(self._sync_groups.values())

    async def sync_positions(self, group_id: str) -> Dict[str, float]:
        """
        Synchronize playback positions in a group.

        Returns dict of session_id -> adjustment_seconds (negative = rewind).
        """
        group = self._sync_groups.get(group_id)
        if not group:
            return {}

        leader = self._sessions.get(group.leader_session_id)
        if not leader:
            return {}

        adjustments: Dict[str, float] = {}
        leader_position = leader.position_seconds

        for session_id in group.member_session_ids:
            if session_id == group.leader_session_id:
                continue

            session = self._sessions.get(session_id)
            if not session:
                continue

            drift = session.position_seconds - leader_position
            drift_ms = abs(drift * 1000)

            if drift_ms > self._sync_tolerance_ms:
                adjustments[session_id] = -drift
                logger.debug(
                    f"Sync adjustment for {session.device_id}: {-drift:.2f}s "
                    f"(drift: {drift_ms:.0f}ms)"
                )

        return adjustments


class StreamingServer:
    """
    Main streaming server for OpenHelm.

    Manages streaming sessions across all devices, handles
    Chromecast integration, and enables multi-room synchronized playback.
    """

    def __init__(
        self,
        media_server_url: str = "http://storage-node:8096",
        api_key: Optional[str] = None,
        websocket_port: int = 8097,
    ):
        """
        Initialize streaming server.

        Args:
            media_server_url: Jellyfin server URL
            api_key: Jellyfin API key
            websocket_port: Port for WebSocket connections
        """
        self.media_server_url = media_server_url.rstrip("/")
        self.api_key = api_key
        self.websocket_port = websocket_port

        self._devices: Dict[str, StreamDevice] = {}
        self._sessions: Dict[str, StreamSession] = {}
        self._chromecast = ChromecastController()
        self._multiroom = MultiRoomController()
        self._multiroom._sessions = self._sessions

        self._session: Optional[aiohttp.ClientSession] = None
        self._running = False
        self._discovery_task: Optional[asyncio.Task] = None
        self._sync_task: Optional[asyncio.Task] = None

        # Callbacks
        self._on_device_discovered: List[Callable[[StreamDevice], None]] = []
        self._on_session_update: List[Callable[[StreamSession], None]] = []
        self._on_playback_state_change: List[Callable[[StreamSession, PlaybackState], None]] = []

    async def start(self) -> None:
        """Start the streaming server."""
        if self._running:
            return

        self._session = aiohttp.ClientSession()
        self._running = True
        self._discovery_task = asyncio.create_task(self._device_discovery_loop())
        self._sync_task = asyncio.create_task(self._sync_loop())
        logger.info("Streaming server started")

    async def stop(self) -> None:
        """Stop the streaming server."""
        self._running = False

        if self._discovery_task:
            self._discovery_task.cancel()
            try:
                await self._discovery_task
            except asyncio.CancelledError:
                pass

        if self._sync_task:
            self._sync_task.cancel()
            try:
                await self._sync_task
            except asyncio.CancelledError:
                pass

        if self._session:
            await self._session.close()
            self._session = None

        logger.info("Streaming server stopped")

    async def _device_discovery_loop(self) -> None:
        """Background task for device discovery."""
        while self._running:
            try:
                # Discover Chromecast devices
                chromecasts = await self._chromecast.discover_devices(timeout=5.0)
                for device in chromecasts:
                    if device.id not in self._devices:
                        self._devices[device.id] = device
                        for callback in self._on_device_discovered:
                            try:
                                callback(device)
                            except Exception as e:
                                logger.error(f"Error in device discovered callback: {e}")

                # Update device online status
                await self._update_device_status()

                await asyncio.sleep(30)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in device discovery: {e}")
                await asyncio.sleep(60)

    async def _update_device_status(self) -> None:
        """Update online status of all devices."""
        now = datetime.now()
        for device in self._devices.values():
            # Mark as offline if not seen recently
            elapsed = (now - device.last_seen).total_seconds()
            device.is_online = elapsed < 120  # 2 minutes

    async def _sync_loop(self) -> None:
        """Background task for playback synchronization."""
        while self._running:
            try:
                # Update session positions
                for session in list(self._sessions.values()):
                    if session.state == PlaybackState.PLAYING:
                        # Increment position based on time elapsed
                        now = datetime.now()
                        elapsed = (now - session.last_update).total_seconds()
                        session.position_seconds += elapsed
                        session.last_update = now

                # Synchronize multi-room groups
                for group in self._multiroom.get_sync_groups():
                    adjustments = await self._multiroom.sync_positions(group.id)
                    for session_id, adjustment in adjustments.items():
                        session = self._sessions.get(session_id)
                        if session:
                            await self._apply_seek_adjustment(session, adjustment)

                await asyncio.sleep(1)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in sync loop: {e}")
                await asyncio.sleep(5)

    async def _apply_seek_adjustment(
        self,
        session: StreamSession,
        adjustment: float,
    ) -> None:
        """Apply a seek adjustment to bring session back in sync."""
        new_position = session.position_seconds + adjustment
        await self.seek(session.id, new_position)

    # Device Management

    def get_devices(self) -> List[StreamDevice]:
        """Get all discovered streaming devices."""
        return list(self._devices.values())

    def get_online_devices(self) -> List[StreamDevice]:
        """Get all online streaming devices."""
        return [d for d in self._devices.values() if d.is_online]

    def get_device(self, device_id: str) -> Optional[StreamDevice]:
        """Get a specific device."""
        return self._devices.get(device_id)

    def register_device(
        self,
        name: str,
        device_type: DeviceType,
        ip_address: str,
        capabilities: Optional[List[str]] = None,
    ) -> StreamDevice:
        """Register a new streaming device."""
        device_id = f"{device_type.value}_{uuid.uuid4().hex[:8]}"
        device = StreamDevice(
            id=device_id,
            name=name,
            device_type=device_type,
            ip_address=ip_address,
            capabilities=capabilities or [],
        )
        self._devices[device_id] = device
        logger.info(f"Registered device: {name} ({device_type.value})")
        return device

    # Session Management

    async def start_session(
        self,
        device_id: str,
        media_id: str,
        media_name: str,
        duration_seconds: float,
        user_id: Optional[str] = None,
        user_name: Optional[str] = None,
        resume_position: float = 0.0,
    ) -> Optional[StreamSession]:
        """Start a new streaming session."""
        device = self._devices.get(device_id)
        if not device:
            logger.warning(f"Device not found: {device_id}")
            return None

        # Check for existing session on device
        existing = self.get_device_session(device_id)
        if existing:
            await self.stop_session(existing.id)

        session_id = f"session_{uuid.uuid4().hex[:8]}"
        session = StreamSession(
            id=session_id,
            media_id=media_id,
            media_name=media_name,
            device_id=device_id,
            position_seconds=resume_position,
            duration_seconds=duration_seconds,
            user_id=user_id,
            user_name=user_name,
        )
        self._sessions[session_id] = session

        logger.info(f"Started session on {device.name}: {media_name}")
        return session

    async def stop_session(self, session_id: str) -> bool:
        """Stop a streaming session."""
        session = self._sessions.get(session_id)
        if not session:
            return False

        # Leave sync group if in one
        self._multiroom.leave_sync_group(session)

        session.state = PlaybackState.STOPPED
        del self._sessions[session_id]

        logger.info(f"Stopped session: {session_id}")
        return True

    def get_session(self, session_id: str) -> Optional[StreamSession]:
        """Get a streaming session."""
        return self._sessions.get(session_id)

    def get_sessions(self) -> List[StreamSession]:
        """Get all active sessions."""
        return list(self._sessions.values())

    def get_device_session(self, device_id: str) -> Optional[StreamSession]:
        """Get the active session for a device."""
        for session in self._sessions.values():
            if session.device_id == device_id:
                return session
        return None

    def get_user_sessions(self, user_id: str) -> List[StreamSession]:
        """Get all sessions for a user."""
        return [s for s in self._sessions.values() if s.user_id == user_id]

    # Playback Control

    async def play(self, session_id: str) -> bool:
        """Start/resume playback."""
        session = self._sessions.get(session_id)
        if not session:
            return False

        old_state = session.state
        session.state = PlaybackState.PLAYING
        session.last_update = datetime.now()

        # Notify callbacks
        if old_state != PlaybackState.PLAYING:
            for callback in self._on_playback_state_change:
                try:
                    callback(session, old_state)
                except Exception as e:
                    logger.error(f"Error in state change callback: {e}")

        # If Chromecast, control device
        device = self._devices.get(session.device_id)
        if device and device.device_type == DeviceType.CHROMECAST:
            await self._chromecast.play(session.device_id)

        return True

    async def pause(self, session_id: str) -> bool:
        """Pause playback."""
        session = self._sessions.get(session_id)
        if not session:
            return False

        old_state = session.state
        session.state = PlaybackState.PAUSED

        if old_state != PlaybackState.PAUSED:
            for callback in self._on_playback_state_change:
                try:
                    callback(session, old_state)
                except Exception as e:
                    logger.error(f"Error in state change callback: {e}")

        device = self._devices.get(session.device_id)
        if device and device.device_type == DeviceType.CHROMECAST:
            await self._chromecast.pause(session.device_id)

        return True

    async def seek(self, session_id: str, position_seconds: float) -> bool:
        """Seek to a position."""
        session = self._sessions.get(session_id)
        if not session:
            return False

        session.position_seconds = max(0, min(position_seconds, session.duration_seconds))
        session.last_update = datetime.now()

        device = self._devices.get(session.device_id)
        if device and device.device_type == DeviceType.CHROMECAST:
            await self._chromecast.seek(session.device_id, position_seconds)

        return True

    async def set_volume(self, session_id: str, volume: float) -> bool:
        """Set playback volume (0.0 to 1.0)."""
        session = self._sessions.get(session_id)
        if not session:
            return False

        session.volume = max(0.0, min(1.0, volume))

        device = self._devices.get(session.device_id)
        if device and device.device_type == DeviceType.CHROMECAST:
            await self._chromecast.set_volume(session.device_id, volume)

        return True

    async def toggle_mute(self, session_id: str) -> bool:
        """Toggle mute state."""
        session = self._sessions.get(session_id)
        if not session:
            return False

        session.muted = not session.muted
        return True

    # Device Handoff

    async def transfer_playback(
        self,
        session_id: str,
        target_device_id: str,
    ) -> Optional[StreamSession]:
        """
        Transfer playback from one device to another.

        Enables seamless resume when moving between devices
        (e.g., tablet to TV).
        """
        old_session = self._sessions.get(session_id)
        if not old_session:
            return None

        target_device = self._devices.get(target_device_id)
        if not target_device:
            return None

        # Remember position and state
        position = old_session.position_seconds
        was_playing = old_session.state == PlaybackState.PLAYING
        sync_group = old_session.sync_group_id
        was_leader = old_session.is_sync_leader

        # Stop old session
        await self.stop_session(session_id)

        # Start new session on target device
        new_session = await self.start_session(
            device_id=target_device_id,
            media_id=old_session.media_id,
            media_name=old_session.media_name,
            duration_seconds=old_session.duration_seconds,
            user_id=old_session.user_id,
            user_name=old_session.user_name,
            resume_position=position,
        )

        if new_session:
            # Restore sync group membership
            if sync_group:
                if was_leader:
                    # Promote new session as leader
                    group = self._multiroom.get_sync_group(sync_group)
                    if group:
                        group.leader_session_id = new_session.id
                        new_session.is_sync_leader = True
                else:
                    self._multiroom.join_sync_group(sync_group, new_session)

            # Resume playback if was playing
            if was_playing:
                await self.play(new_session.id)

            logger.info(
                f"Transferred playback from {old_session.device_id} "
                f"to {target_device_id}"
            )

        return new_session

    # Chromecast

    async def cast_to_chromecast(
        self,
        device_id: str,
        media_id: str,
        media_name: str,
        media_url: str,
        duration_seconds: float,
        thumb_url: Optional[str] = None,
        resume_position: float = 0.0,
    ) -> Optional[StreamSession]:
        """Cast media to a Chromecast device."""
        device = self._devices.get(device_id)
        if not device or device.device_type != DeviceType.CHROMECAST:
            logger.warning(f"Not a Chromecast device: {device_id}")
            return None

        # Start casting
        success = await self._chromecast.cast_media(
            device_id=device_id,
            media_url=media_url,
            title=media_name,
            thumb_url=thumb_url,
        )

        if not success:
            return None

        # Create session
        session = await self.start_session(
            device_id=device_id,
            media_id=media_id,
            media_name=media_name,
            duration_seconds=duration_seconds,
            resume_position=resume_position,
        )

        if session and resume_position > 0:
            await self.seek(session.id, resume_position)

        return session

    # Synchronized Playback

    def create_watch_party(
        self,
        name: str,
        leader_session_id: str,
    ) -> Optional[SyncGroup]:
        """Create a synchronized watch party."""
        session = self._sessions.get(leader_session_id)
        if not session:
            return None

        return self._multiroom.create_sync_group(name, session)

    def join_watch_party(
        self,
        group_id: str,
        session_id: str,
    ) -> bool:
        """Join a watch party with a session."""
        session = self._sessions.get(session_id)
        if not session:
            return False

        return self._multiroom.join_sync_group(group_id, session)

    def leave_watch_party(self, session_id: str) -> bool:
        """Leave a watch party."""
        session = self._sessions.get(session_id)
        if not session:
            return False

        return self._multiroom.leave_sync_group(session)

    def get_watch_parties(self) -> List[SyncGroup]:
        """Get all active watch parties."""
        return self._multiroom.get_sync_groups()

    # Statistics

    def get_streaming_stats(self) -> Dict[str, Any]:
        """Get streaming statistics."""
        sessions = list(self._sessions.values())
        devices = list(self._devices.values())

        return {
            "total_devices": len(devices),
            "online_devices": sum(1 for d in devices if d.is_online),
            "chromecast_devices": sum(
                1 for d in devices
                if d.device_type == DeviceType.CHROMECAST and d.is_online
            ),
            "active_sessions": len(sessions),
            "playing_sessions": sum(
                1 for s in sessions
                if s.state == PlaybackState.PLAYING
            ),
            "sync_groups": len(self._multiroom.get_sync_groups()),
        }

    # Now Playing

    def get_now_playing(self) -> List[Dict[str, Any]]:
        """Get all currently playing media."""
        now_playing = []
        for session in self._sessions.values():
            if session.state in (PlaybackState.PLAYING, PlaybackState.PAUSED):
                device = self._devices.get(session.device_id)
                now_playing.append({
                    "session": session.to_dict(),
                    "device": device.to_dict() if device else None,
                })
        return now_playing

    # Event Callbacks

    def on_device_discovered(self, callback: Callable[[StreamDevice], None]) -> None:
        """Register callback for device discovery."""
        self._on_device_discovered.append(callback)

    def on_session_update(self, callback: Callable[[StreamSession], None]) -> None:
        """Register callback for session updates."""
        self._on_session_update.append(callback)

    def on_playback_state_change(
        self,
        callback: Callable[[StreamSession, PlaybackState], None],
    ) -> None:
        """Register callback for playback state changes."""
        self._on_playback_state_change.append(callback)
