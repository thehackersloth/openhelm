"""
Media server integration for OpenHelm NAS node.

Provides library management for movies, TV shows, music, audiobooks, podcasts,
and photo galleries. Integrates with Jellyfin media server and DLNA/UPnP
for device discovery and streaming.
"""

import asyncio
import json
import logging
import os
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

import aiohttp

logger = logging.getLogger(__name__)


class LibraryType(Enum):
    """Media library types."""
    MOVIES = "movies"
    TV_SHOWS = "tvshows"
    MUSIC = "music"
    AUDIOBOOKS = "audiobooks"
    PODCASTS = "podcasts"
    PHOTOS = "photos"


class MediaType(Enum):
    """Individual media item types."""
    MOVIE = "movie"
    EPISODE = "episode"
    SERIES = "series"
    SEASON = "season"
    ALBUM = "album"
    TRACK = "track"
    AUDIOBOOK = "audiobook"
    PODCAST = "podcast"
    PODCAST_EPISODE = "podcast_episode"
    PHOTO = "photo"
    PHOTO_ALBUM = "photo_album"


@dataclass
class TranscodeProfile:
    """Transcoding profile for different devices."""
    name: str
    video_codec: str = "h264"
    audio_codec: str = "aac"
    container: str = "mp4"
    max_width: int = 1920
    max_height: int = 1080
    video_bitrate: int = 8000000  # 8 Mbps
    audio_bitrate: int = 192000  # 192 kbps
    audio_channels: int = 2
    hw_acceleration: bool = True

    # Preset profiles for common devices
    @classmethod
    def mobile(cls) -> "TranscodeProfile":
        """Profile optimized for mobile devices."""
        return cls(
            name="mobile",
            max_width=1280,
            max_height=720,
            video_bitrate=4000000,
            audio_bitrate=128000,
        )

    @classmethod
    def tablet(cls) -> "TranscodeProfile":
        """Profile optimized for tablets."""
        return cls(
            name="tablet",
            max_width=1920,
            max_height=1080,
            video_bitrate=6000000,
            audio_bitrate=192000,
        )

    @classmethod
    def chromecast(cls) -> "TranscodeProfile":
        """Profile optimized for Chromecast."""
        return cls(
            name="chromecast",
            video_codec="h264",
            audio_codec="aac",
            max_width=1920,
            max_height=1080,
            video_bitrate=10000000,
            audio_bitrate=256000,
        )

    @classmethod
    def direct_play(cls) -> "TranscodeProfile":
        """No transcoding - direct playback."""
        return cls(
            name="direct",
            video_codec="copy",
            audio_codec="copy",
            video_bitrate=0,
            audio_bitrate=0,
        )


@dataclass
class MediaItem:
    """Represents a media item in the library."""
    id: str
    name: str
    media_type: MediaType
    library_type: LibraryType
    path: str
    duration_seconds: Optional[float] = None
    size_bytes: Optional[int] = None
    added_date: Optional[datetime] = None

    # Video/Movie specific
    year: Optional[int] = None
    genres: List[str] = field(default_factory=list)
    studio: Optional[str] = None
    overview: Optional[str] = None
    rating: Optional[float] = None

    # TV Show specific
    series_name: Optional[str] = None
    season_number: Optional[int] = None
    episode_number: Optional[int] = None

    # Music specific
    artist: Optional[str] = None
    album: Optional[str] = None
    track_number: Optional[int] = None

    # Photo specific
    date_taken: Optional[datetime] = None
    location: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None

    # Technical info
    video_codec: Optional[str] = None
    audio_codec: Optional[str] = None
    resolution: Optional[str] = None
    bitrate: Optional[int] = None

    # Artwork
    poster_url: Optional[str] = None
    backdrop_url: Optional[str] = None
    thumbnail_url: Optional[str] = None

    # Playback state
    playback_position: float = 0.0
    watched: bool = False
    favorite: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "media_type": self.media_type.value,
            "library_type": self.library_type.value,
            "path": self.path,
            "duration_seconds": self.duration_seconds,
            "size_bytes": self.size_bytes,
            "added_date": self.added_date.isoformat() if self.added_date else None,
            "year": self.year,
            "genres": self.genres,
            "studio": self.studio,
            "overview": self.overview,
            "rating": self.rating,
            "series_name": self.series_name,
            "season_number": self.season_number,
            "episode_number": self.episode_number,
            "artist": self.artist,
            "album": self.album,
            "track_number": self.track_number,
            "date_taken": self.date_taken.isoformat() if self.date_taken else None,
            "location": self.location,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "video_codec": self.video_codec,
            "audio_codec": self.audio_codec,
            "resolution": self.resolution,
            "bitrate": self.bitrate,
            "poster_url": self.poster_url,
            "backdrop_url": self.backdrop_url,
            "thumbnail_url": self.thumbnail_url,
            "playback_position": self.playback_position,
            "watched": self.watched,
            "favorite": self.favorite,
        }


@dataclass
class MediaLibrary:
    """Represents a media library."""
    id: str
    name: str
    library_type: LibraryType
    paths: List[str]
    enabled: bool = True
    last_scan: Optional[datetime] = None
    item_count: int = 0
    total_size_bytes: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "library_type": self.library_type.value,
            "paths": self.paths,
            "enabled": self.enabled,
            "last_scan": self.last_scan.isoformat() if self.last_scan else None,
            "item_count": self.item_count,
            "total_size_bytes": self.total_size_bytes,
        }


class DLNAServer:
    """DLNA/UPnP media server for device discovery and streaming."""

    def __init__(
        self,
        server_name: str = "OpenHelm Media",
        port: int = 8200,
    ):
        self.server_name = server_name
        self.port = port
        self._running = False
        self._devices: Dict[str, Dict[str, Any]] = {}

    async def start(self) -> None:
        """Start DLNA server."""
        logger.info(f"Starting DLNA server '{self.server_name}' on port {self.port}")
        self._running = True
        # DLNA server implementation would use python-ssdp or similar
        # For now, we track discovered devices

    async def stop(self) -> None:
        """Stop DLNA server."""
        logger.info("Stopping DLNA server")
        self._running = False

    async def discover_devices(self, timeout: float = 5.0) -> List[Dict[str, Any]]:
        """Discover DLNA/UPnP devices on the network."""
        logger.info(f"Discovering DLNA devices (timeout: {timeout}s)")
        # Would use SSDP discovery in production
        return list(self._devices.values())

    def get_discovered_devices(self) -> List[Dict[str, Any]]:
        """Get list of discovered DLNA devices."""
        return list(self._devices.values())

    async def push_to_device(
        self,
        device_id: str,
        media_url: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Push media to a DLNA renderer device."""
        if device_id not in self._devices:
            logger.warning(f"Device not found: {device_id}")
            return False

        logger.info(f"Pushing media to device {device_id}: {media_url}")
        # Would implement DLNA transport actions
        return True


class MediaServer:
    """
    Main media server integration for OpenHelm.

    Connects to Jellyfin media server running on NAS node and provides
    unified API for library management, streaming, and device integration.
    """

    def __init__(
        self,
        jellyfin_url: str = "http://storage-node:8096",
        api_key: Optional[str] = None,
        username: Optional[str] = None,
        password: Optional[str] = None,
        media_base_path: str = "/media",
    ):
        """
        Initialize media server connection.

        Args:
            jellyfin_url: Jellyfin server URL
            api_key: Jellyfin API key
            username: Jellyfin username (alternative to API key)
            password: Jellyfin password
            media_base_path: Base path for media storage
        """
        self.jellyfin_url = jellyfin_url.rstrip("/")
        self.api_key = api_key or os.environ.get("JELLYFIN_API_KEY")
        self.username = username
        self.password = password
        self.media_base_path = Path(media_base_path)

        self._session: Optional[aiohttp.ClientSession] = None
        self._access_token: Optional[str] = None
        self._user_id: Optional[str] = None
        self._libraries: Dict[str, MediaLibrary] = {}
        self._dlna = DLNAServer()

        # Callbacks
        self._on_library_update: List[Callable[[str], None]] = []
        self._on_scan_complete: List[Callable[[str, int], None]] = []

    async def connect(self) -> bool:
        """Connect to Jellyfin server."""
        if self._session is None:
            self._session = aiohttp.ClientSession()

        try:
            # Try API key authentication first
            if self.api_key:
                headers = {"X-Emby-Token": self.api_key}
                async with self._session.get(
                    f"{self.jellyfin_url}/System/Info",
                    headers=headers,
                ) as resp:
                    if resp.status == 200:
                        info = await resp.json()
                        logger.info(
                            f"Connected to Jellyfin {info.get('Version', 'unknown')}"
                        )
                        self._access_token = self.api_key
                        return True

            # Fall back to username/password authentication
            if self.username and self.password:
                return await self._authenticate_user()

            logger.error("No authentication credentials provided")
            return False

        except aiohttp.ClientError as e:
            logger.error(f"Failed to connect to Jellyfin: {e}")
            return False

    async def _authenticate_user(self) -> bool:
        """Authenticate with username and password."""
        auth_data = {
            "Username": self.username,
            "Pw": self.password,
        }
        headers = {
            "X-Emby-Authorization": (
                'MediaBrowser Client="OpenHelm", '
                'Device="OpenHelm NAS", '
                'DeviceId="openhelm-nas-001", '
                'Version="1.0.0"'
            ),
        }

        try:
            async with self._session.post(
                f"{self.jellyfin_url}/Users/AuthenticateByName",
                json=auth_data,
                headers=headers,
            ) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    self._access_token = result["AccessToken"]
                    self._user_id = result["User"]["Id"]
                    logger.info(f"Authenticated as {self.username}")
                    return True
                else:
                    logger.error(f"Authentication failed: {resp.status}")
                    return False
        except aiohttp.ClientError as e:
            logger.error(f"Authentication error: {e}")
            return False

    async def disconnect(self) -> None:
        """Disconnect from Jellyfin server."""
        if self._session:
            await self._session.close()
            self._session = None
        self._access_token = None
        self._user_id = None

    def _get_headers(self) -> Dict[str, str]:
        """Get authentication headers."""
        headers = {
            "X-Emby-Authorization": (
                'MediaBrowser Client="OpenHelm", '
                'Device="OpenHelm NAS", '
                'DeviceId="openhelm-nas-001", '
                'Version="1.0.0"'
            ),
        }
        if self._access_token:
            headers["X-Emby-Token"] = self._access_token
        return headers

    async def _api_request(
        self,
        method: str,
        endpoint: str,
        data: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Make API request to Jellyfin."""
        if not self._session:
            return None

        url = f"{self.jellyfin_url}{endpoint}"
        headers = self._get_headers()

        try:
            async with self._session.request(
                method,
                url,
                json=data,
                params=params,
                headers=headers,
            ) as resp:
                if resp.status == 200:
                    return await resp.json()
                elif resp.status == 204:
                    return {}
                else:
                    logger.warning(f"API request failed: {resp.status} {endpoint}")
                    return None
        except aiohttp.ClientError as e:
            logger.error(f"API request error: {e}")
            return None

    # Library Management

    async def get_libraries(self) -> List[MediaLibrary]:
        """Get all media libraries."""
        result = await self._api_request("GET", "/Library/VirtualFolders")
        if not result:
            return []

        libraries = []
        for item in result:
            lib_type = self._map_collection_type(item.get("CollectionType", ""))
            if lib_type:
                library = MediaLibrary(
                    id=item["ItemId"],
                    name=item["Name"],
                    library_type=lib_type,
                    paths=item.get("Locations", []),
                    enabled=True,
                    item_count=item.get("ItemCount", 0),
                )
                libraries.append(library)
                self._libraries[library.id] = library

        return libraries

    def _map_collection_type(self, collection_type: str) -> Optional[LibraryType]:
        """Map Jellyfin collection type to LibraryType."""
        mapping = {
            "movies": LibraryType.MOVIES,
            "tvshows": LibraryType.TV_SHOWS,
            "music": LibraryType.MUSIC,
            "musicvideos": LibraryType.MUSIC,
            "audiobooks": LibraryType.AUDIOBOOKS,
            "podcasts": LibraryType.PODCASTS,
            "photos": LibraryType.PHOTOS,
            "homevideos": LibraryType.MOVIES,
        }
        return mapping.get(collection_type.lower())

    async def get_library_items(
        self,
        library_id: str,
        start_index: int = 0,
        limit: int = 50,
        sort_by: str = "SortName",
        sort_order: str = "Ascending",
        filters: Optional[Dict[str, Any]] = None,
    ) -> Tuple[List[MediaItem], int]:
        """
        Get items from a library.

        Returns:
            Tuple of (items, total_count)
        """
        params = {
            "ParentId": library_id,
            "StartIndex": start_index,
            "Limit": limit,
            "SortBy": sort_by,
            "SortOrder": sort_order,
            "Recursive": "true",
            "Fields": (
                "Overview,Genres,Studios,DateCreated,MediaSources,"
                "Path,RunTimeTicks,Size,PrimaryImageAspectRatio"
            ),
        }

        if filters:
            params.update(filters)

        if self._user_id:
            params["UserId"] = self._user_id

        result = await self._api_request("GET", "/Items", params=params)
        if not result:
            return [], 0

        items = []
        for item_data in result.get("Items", []):
            media_item = self._parse_media_item(item_data)
            if media_item:
                items.append(media_item)

        return items, result.get("TotalRecordCount", len(items))

    def _parse_media_item(self, data: Dict[str, Any]) -> Optional[MediaItem]:
        """Parse Jellyfin item data into MediaItem."""
        item_type = data.get("Type", "").lower()
        type_mapping = {
            "movie": (MediaType.MOVIE, LibraryType.MOVIES),
            "episode": (MediaType.EPISODE, LibraryType.TV_SHOWS),
            "series": (MediaType.SERIES, LibraryType.TV_SHOWS),
            "season": (MediaType.SEASON, LibraryType.TV_SHOWS),
            "audio": (MediaType.TRACK, LibraryType.MUSIC),
            "musicalbum": (MediaType.ALBUM, LibraryType.MUSIC),
            "audiobook": (MediaType.AUDIOBOOK, LibraryType.AUDIOBOOKS),
            "photo": (MediaType.PHOTO, LibraryType.PHOTOS),
            "photoalbum": (MediaType.PHOTO_ALBUM, LibraryType.PHOTOS),
        }

        if item_type not in type_mapping:
            return None

        media_type, library_type = type_mapping[item_type]

        # Calculate duration from ticks (100ns intervals)
        duration = None
        if data.get("RunTimeTicks"):
            duration = data["RunTimeTicks"] / 10_000_000

        # Parse added date
        added_date = None
        if data.get("DateCreated"):
            try:
                added_date = datetime.fromisoformat(
                    data["DateCreated"].replace("Z", "+00:00")
                )
            except ValueError:
                pass

        # Build image URLs
        item_id = data["Id"]
        poster_url = f"{self.jellyfin_url}/Items/{item_id}/Images/Primary"
        backdrop_url = f"{self.jellyfin_url}/Items/{item_id}/Images/Backdrop"

        # Get playback info
        user_data = data.get("UserData", {})

        return MediaItem(
            id=item_id,
            name=data.get("Name", "Unknown"),
            media_type=media_type,
            library_type=library_type,
            path=data.get("Path", ""),
            duration_seconds=duration,
            size_bytes=data.get("Size"),
            added_date=added_date,
            year=data.get("ProductionYear"),
            genres=data.get("Genres", []),
            studio=data.get("Studios", [{}])[0].get("Name") if data.get("Studios") else None,
            overview=data.get("Overview"),
            rating=data.get("CommunityRating"),
            series_name=data.get("SeriesName"),
            season_number=data.get("ParentIndexNumber"),
            episode_number=data.get("IndexNumber"),
            artist=data.get("Artists", [""])[0] if data.get("Artists") else data.get("AlbumArtist"),
            album=data.get("Album"),
            track_number=data.get("IndexNumber"),
            poster_url=poster_url,
            backdrop_url=backdrop_url,
            thumbnail_url=poster_url,
            playback_position=user_data.get("PlaybackPositionTicks", 0) / 10_000_000,
            watched=user_data.get("Played", False),
            favorite=user_data.get("IsFavorite", False),
        )

    async def search(
        self,
        query: str,
        library_type: Optional[LibraryType] = None,
        limit: int = 20,
    ) -> List[MediaItem]:
        """Search for media items."""
        params = {
            "SearchTerm": query,
            "Limit": limit,
            "Recursive": "true",
            "Fields": "Overview,Genres,Studios,DateCreated,Path,RunTimeTicks",
        }

        if library_type:
            type_mapping = {
                LibraryType.MOVIES: "Movie",
                LibraryType.TV_SHOWS: "Series,Episode",
                LibraryType.MUSIC: "Audio,MusicAlbum",
                LibraryType.AUDIOBOOKS: "AudioBook",
                LibraryType.PHOTOS: "Photo",
            }
            if library_type in type_mapping:
                params["IncludeItemTypes"] = type_mapping[library_type]

        if self._user_id:
            params["UserId"] = self._user_id

        result = await self._api_request("GET", "/Items", params=params)
        if not result:
            return []

        items = []
        for item_data in result.get("Items", []):
            media_item = self._parse_media_item(item_data)
            if media_item:
                items.append(media_item)

        return items

    async def get_item(self, item_id: str) -> Optional[MediaItem]:
        """Get a specific media item."""
        params = {
            "Fields": "Overview,Genres,Studios,DateCreated,MediaSources,Path,RunTimeTicks,Size",
        }
        if self._user_id:
            params["UserId"] = self._user_id

        result = await self._api_request("GET", f"/Items/{item_id}", params=params)
        if result:
            return self._parse_media_item(result)
        return None

    # Library Scanning

    async def scan_library(self, library_id: Optional[str] = None) -> bool:
        """Trigger library scan."""
        if library_id:
            endpoint = f"/Items/{library_id}/Refresh"
        else:
            endpoint = "/Library/Refresh"

        result = await self._api_request("POST", endpoint)
        if result is not None:
            logger.info(f"Library scan triggered: {library_id or 'all'}")
            return True
        return False

    async def get_scan_status(self) -> Dict[str, Any]:
        """Get current library scan status."""
        result = await self._api_request("GET", "/ScheduledTasks")
        if result:
            for task in result:
                if task.get("Key") == "RefreshLibrary":
                    return {
                        "running": task.get("State") == "Running",
                        "progress": task.get("CurrentProgressPercentage", 0),
                        "last_execution": task.get("LastExecutionResult", {}),
                    }
        return {"running": False, "progress": 0}

    # Photo Organization

    async def get_photos_by_date(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Dict[str, List[MediaItem]]:
        """Get photos organized by date."""
        params = {
            "IncludeItemTypes": "Photo",
            "Recursive": "true",
            "SortBy": "DateCreated",
            "SortOrder": "Descending",
            "Fields": "DateCreated,Path",
            "Limit": 1000,
        }

        if self._user_id:
            params["UserId"] = self._user_id

        result = await self._api_request("GET", "/Items", params=params)
        if not result:
            return {}

        photos_by_date: Dict[str, List[MediaItem]] = {}
        for item_data in result.get("Items", []):
            photo = self._parse_media_item(item_data)
            if photo and photo.added_date:
                date_key = photo.added_date.strftime("%Y-%m-%d")

                # Filter by date range
                if start_date and photo.added_date < start_date:
                    continue
                if end_date and photo.added_date > end_date:
                    continue

                if date_key not in photos_by_date:
                    photos_by_date[date_key] = []
                photos_by_date[date_key].append(photo)

        return photos_by_date

    async def get_photos_by_location(self) -> Dict[str, List[MediaItem]]:
        """Get photos organized by location (trip photos)."""
        # This would integrate with photo metadata for GPS location
        params = {
            "IncludeItemTypes": "Photo",
            "Recursive": "true",
            "SortBy": "DateCreated",
            "Fields": "DateCreated,Path",
            "Limit": 1000,
        }

        if self._user_id:
            params["UserId"] = self._user_id

        result = await self._api_request("GET", "/Items", params=params)
        if not result:
            return {}

        photos_by_location: Dict[str, List[MediaItem]] = {}
        for item_data in result.get("Items", []):
            photo = self._parse_media_item(item_data)
            if photo:
                # Use folder path as location proxy if no GPS data
                location = photo.location or Path(photo.path).parent.name
                if location not in photos_by_location:
                    photos_by_location[location] = []
                photos_by_location[location].append(photo)

        return photos_by_location

    # Transcoding

    async def get_playback_url(
        self,
        item_id: str,
        profile: Optional[TranscodeProfile] = None,
    ) -> str:
        """Get playback URL for a media item."""
        if profile is None or profile.name == "direct":
            # Direct stream URL
            return f"{self.jellyfin_url}/Videos/{item_id}/stream"

        # Transcoded stream URL
        params = {
            "api_key": self._access_token,
            "VideoBitRate": profile.video_bitrate,
            "AudioBitRate": profile.audio_bitrate,
            "MaxWidth": profile.max_width,
            "MaxHeight": profile.max_height,
            "VideoCodec": profile.video_codec,
            "AudioCodec": profile.audio_codec,
            "Container": profile.container,
            "AudioChannels": profile.audio_channels,
        }

        query_string = "&".join(f"{k}={v}" for k, v in params.items())
        return f"{self.jellyfin_url}/Videos/{item_id}/stream.{profile.container}?{query_string}"

    async def get_transcode_profiles(self) -> List[TranscodeProfile]:
        """Get available transcode profiles."""
        return [
            TranscodeProfile.direct_play(),
            TranscodeProfile.mobile(),
            TranscodeProfile.tablet(),
            TranscodeProfile.chromecast(),
        ]

    # DLNA/UPnP

    async def start_dlna_server(self) -> None:
        """Start DLNA server for device streaming."""
        await self._dlna.start()

    async def stop_dlna_server(self) -> None:
        """Stop DLNA server."""
        await self._dlna.stop()

    async def discover_dlna_devices(self) -> List[Dict[str, Any]]:
        """Discover DLNA devices on the network."""
        return await self._dlna.discover_devices()

    async def cast_to_device(
        self,
        device_id: str,
        item_id: str,
        profile: Optional[TranscodeProfile] = None,
    ) -> bool:
        """Cast media to a DLNA device."""
        url = await self.get_playback_url(item_id, profile)
        item = await self.get_item(item_id)
        metadata = item.to_dict() if item else None
        return await self._dlna.push_to_device(device_id, url, metadata)

    # Storage Info

    async def get_storage_info(self) -> Dict[str, Any]:
        """Get media storage information."""
        libraries = await self.get_libraries()
        total_items = 0
        total_size = 0

        for library in libraries:
            total_items += library.item_count
            total_size += library.total_size_bytes

        # Get disk usage from NAS
        try:
            stat = os.statvfs(self.media_base_path)
            disk_total = stat.f_blocks * stat.f_frsize
            disk_free = stat.f_bavail * stat.f_frsize
            disk_used = disk_total - disk_free
        except OSError:
            disk_total = disk_free = disk_used = 0

        return {
            "libraries": len(libraries),
            "total_items": total_items,
            "total_media_size": total_size,
            "disk_total": disk_total,
            "disk_used": disk_used,
            "disk_free": disk_free,
            "disk_usage_percent": (disk_used / disk_total * 100) if disk_total > 0 else 0,
        }

    # Event Callbacks

    def on_library_update(self, callback: Callable[[str], None]) -> None:
        """Register callback for library updates."""
        self._on_library_update.append(callback)

    def on_scan_complete(self, callback: Callable[[str, int], None]) -> None:
        """Register callback for scan completion."""
        self._on_scan_complete.append(callback)

    async def __aenter__(self) -> "MediaServer":
        """Async context manager entry."""
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit."""
        await self.disconnect()
