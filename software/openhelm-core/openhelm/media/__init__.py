"""
OpenHelm Media Server Integration.

Provides media management, streaming, and synchronization for onboard entertainment
systems. Integrates with Jellyfin media server on NAS node for movies, TV shows,
music, audiobooks, podcasts, and photo galleries.
"""

from openhelm.media.server import (
    MediaServer,
    MediaLibrary,
    LibraryType,
    MediaItem,
    TranscodeProfile,
)
from openhelm.media.sync import (
    MediaSync,
    DownloadQueue,
    SyncPriority,
    DownloadStatus,
)
from openhelm.media.streaming import (
    StreamingServer,
    StreamSession,
    PlaybackState,
    MultiRoomController,
)
from openhelm.media.content import (
    ContentDiscovery,
    WatchHistory,
    CrewWatchlist,
    ContentRating,
)

__all__ = [
    # Server
    "MediaServer",
    "MediaLibrary",
    "LibraryType",
    "MediaItem",
    "TranscodeProfile",
    # Sync
    "MediaSync",
    "DownloadQueue",
    "SyncPriority",
    "DownloadStatus",
    # Streaming
    "StreamingServer",
    "StreamSession",
    "PlaybackState",
    "MultiRoomController",
    # Content
    "ContentDiscovery",
    "WatchHistory",
    "CrewWatchlist",
    "ContentRating",
]
