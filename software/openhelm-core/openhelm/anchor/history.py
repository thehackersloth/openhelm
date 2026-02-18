"""
Anchor Position Database for OpenHelm.

Stores historical anchorage data including:
- GPS positions of previous anchorages
- Bottom type and holding quality ratings
- Notes and observations
- Photos attached to positions
- Search functionality for nearby spots
"""

import json
import logging
import os
import shutil
import sqlite3
import time
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Earth radius in meters
EARTH_RADIUS_M = 6371000


class BottomType(Enum):
    """Types of sea bottom."""
    UNKNOWN = "unknown"
    MUD = "mud"
    SAND = "sand"
    CLAY = "clay"
    GRAVEL = "gravel"
    ROCK = "rock"
    CORAL = "coral"
    WEED = "weed"
    SHELL = "shell"
    MIXED = "mixed"


class HoldingQuality(Enum):
    """Quality of anchor holding."""
    UNKNOWN = "unknown"
    EXCELLENT = "excellent"
    GOOD = "good"
    FAIR = "fair"
    POOR = "poor"
    DANGEROUS = "dangerous"


@dataclass
class AnchoragePhoto:
    """Photo attached to an anchorage."""
    photo_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    filename: str = ""
    caption: str = ""
    timestamp: float = field(default_factory=time.time)
    thumbnail_path: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AnchoragePhoto":
        return cls(**data)


@dataclass
class WeatherConditions:
    """Weather conditions during anchorage."""
    wind_speed_knots: float = 0.0
    wind_direction: float = 0.0  # degrees true
    max_wind_knots: float = 0.0
    wave_height_meters: float = 0.0
    barometer_hpa: float = 0.0
    temperature_c: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "WeatherConditions":
        return cls(**data)


@dataclass
class Anchorage:
    """
    Represents a single anchorage record.

    Stores all information about a past or planned anchorage including
    position, conditions, and user observations.
    """
    anchorage_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""

    # Position
    latitude: float = 0.0
    longitude: float = 0.0
    depth_meters: float = 0.0

    # Classification
    bottom_type: BottomType = BottomType.UNKNOWN
    holding_quality: HoldingQuality = HoldingQuality.UNKNOWN

    # Metadata
    created_at: float = field(default_factory=time.time)
    last_visited: float = field(default_factory=time.time)
    visit_count: int = 1

    # Details
    notes: str = ""
    tags: List[str] = field(default_factory=list)

    # Scope used
    scope_ratio: float = 0.0
    rode_length_meters: float = 0.0
    anchor_type: str = ""

    # Conditions
    weather: Optional[WeatherConditions] = None

    # Photos
    photos: List[AnchoragePhoto] = field(default_factory=list)

    # Protection rating (1-5 for each direction)
    protection_n: int = 0
    protection_ne: int = 0
    protection_e: int = 0
    protection_se: int = 0
    protection_s: int = 0
    protection_sw: int = 0
    protection_w: int = 0
    protection_nw: int = 0

    # Convenience ratings
    shore_access: int = 0  # 1-5
    services_nearby: int = 0  # 1-5
    scenery: int = 0  # 1-5
    overall_rating: int = 0  # 1-5

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data['bottom_type'] = self.bottom_type.value
        data['holding_quality'] = self.holding_quality.value
        data['photos'] = [p.to_dict() if isinstance(p, AnchoragePhoto) else p for p in self.photos]
        if self.weather:
            data['weather'] = self.weather.to_dict() if isinstance(self.weather, WeatherConditions) else self.weather
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Anchorage":
        if 'bottom_type' in data:
            data['bottom_type'] = BottomType(data['bottom_type'])
        if 'holding_quality' in data:
            data['holding_quality'] = HoldingQuality(data['holding_quality'])
        if 'photos' in data:
            data['photos'] = [
                AnchoragePhoto.from_dict(p) if isinstance(p, dict) else p
                for p in data['photos']
            ]
        if 'weather' in data and data['weather']:
            data['weather'] = WeatherConditions.from_dict(data['weather']) if isinstance(data['weather'], dict) else data['weather']
        return cls(**data)

    def get_protection_score(self, wind_direction: float) -> int:
        """
        Get protection score for a given wind direction.

        Args:
            wind_direction: Wind direction in degrees (0=N, 90=E, etc.)

        Returns:
            Protection score 1-5 for that direction
        """
        # Normalize to 0-360
        direction = wind_direction % 360

        # Map to protection ratings
        protections = [
            (0, self.protection_n),
            (45, self.protection_ne),
            (90, self.protection_e),
            (135, self.protection_se),
            (180, self.protection_s),
            (225, self.protection_sw),
            (270, self.protection_w),
            (315, self.protection_nw),
        ]

        # Find closest direction
        min_diff = 360
        best_protection = 0

        for angle, protection in protections:
            diff = min(abs(direction - angle), 360 - abs(direction - angle))
            if diff < min_diff:
                min_diff = diff
                best_protection = protection

        return best_protection


class AnchorageDatabase:
    """
    SQLite-based database for storing anchorage history.

    Provides CRUD operations and search functionality for anchorages.
    """

    def __init__(
        self,
        db_path: str = "~/.openhelm/anchorages.db",
        photos_dir: str = "~/.openhelm/anchorage_photos"
    ):
        """
        Initialize anchorage database.

        Args:
            db_path: Path to SQLite database file
            photos_dir: Directory for storing anchorage photos
        """
        self.db_path = Path(db_path).expanduser()
        self.photos_dir = Path(photos_dir).expanduser()

        # Ensure directories exist
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.photos_dir.mkdir(parents=True, exist_ok=True)

        self._init_database()

    def _init_database(self) -> None:
        """Initialize database schema."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Main anchorages table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS anchorages (
                anchorage_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                depth_meters REAL,
                bottom_type TEXT,
                holding_quality TEXT,
                created_at REAL,
                last_visited REAL,
                visit_count INTEGER DEFAULT 1,
                notes TEXT,
                tags TEXT,
                scope_ratio REAL,
                rode_length_meters REAL,
                anchor_type TEXT,
                weather_json TEXT,
                protection_n INTEGER DEFAULT 0,
                protection_ne INTEGER DEFAULT 0,
                protection_e INTEGER DEFAULT 0,
                protection_se INTEGER DEFAULT 0,
                protection_s INTEGER DEFAULT 0,
                protection_sw INTEGER DEFAULT 0,
                protection_w INTEGER DEFAULT 0,
                protection_nw INTEGER DEFAULT 0,
                shore_access INTEGER DEFAULT 0,
                services_nearby INTEGER DEFAULT 0,
                scenery INTEGER DEFAULT 0,
                overall_rating INTEGER DEFAULT 0
            )
        """)

        # Photos table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS anchorage_photos (
                photo_id TEXT PRIMARY KEY,
                anchorage_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                caption TEXT,
                timestamp REAL,
                thumbnail_path TEXT,
                FOREIGN KEY (anchorage_id) REFERENCES anchorages(anchorage_id)
            )
        """)

        # Create indexes for common queries
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_anchorages_location
            ON anchorages(latitude, longitude)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_anchorages_name
            ON anchorages(name)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_anchorages_rating
            ON anchorages(overall_rating)
        """)

        conn.commit()
        conn.close()

    def save(self, anchorage: Anchorage) -> bool:
        """
        Save or update an anchorage.

        Args:
            anchorage: Anchorage to save

        Returns:
            True if successful
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Check if exists
            cursor.execute(
                "SELECT anchorage_id FROM anchorages WHERE anchorage_id = ?",
                (anchorage.anchorage_id,)
            )
            exists = cursor.fetchone() is not None

            weather_json = json.dumps(anchorage.weather.to_dict()) if anchorage.weather else None
            tags_str = ",".join(anchorage.tags) if anchorage.tags else ""

            if exists:
                cursor.execute("""
                    UPDATE anchorages SET
                        name = ?, latitude = ?, longitude = ?, depth_meters = ?,
                        bottom_type = ?, holding_quality = ?, last_visited = ?,
                        visit_count = ?, notes = ?, tags = ?, scope_ratio = ?,
                        rode_length_meters = ?, anchor_type = ?, weather_json = ?,
                        protection_n = ?, protection_ne = ?, protection_e = ?,
                        protection_se = ?, protection_s = ?, protection_sw = ?,
                        protection_w = ?, protection_nw = ?, shore_access = ?,
                        services_nearby = ?, scenery = ?, overall_rating = ?
                    WHERE anchorage_id = ?
                """, (
                    anchorage.name, anchorage.latitude, anchorage.longitude,
                    anchorage.depth_meters, anchorage.bottom_type.value,
                    anchorage.holding_quality.value, anchorage.last_visited,
                    anchorage.visit_count, anchorage.notes, tags_str,
                    anchorage.scope_ratio, anchorage.rode_length_meters,
                    anchorage.anchor_type, weather_json,
                    anchorage.protection_n, anchorage.protection_ne,
                    anchorage.protection_e, anchorage.protection_se,
                    anchorage.protection_s, anchorage.protection_sw,
                    anchorage.protection_w, anchorage.protection_nw,
                    anchorage.shore_access, anchorage.services_nearby,
                    anchorage.scenery, anchorage.overall_rating,
                    anchorage.anchorage_id
                ))
            else:
                cursor.execute("""
                    INSERT INTO anchorages (
                        anchorage_id, name, latitude, longitude, depth_meters,
                        bottom_type, holding_quality, created_at, last_visited,
                        visit_count, notes, tags, scope_ratio, rode_length_meters,
                        anchor_type, weather_json, protection_n, protection_ne,
                        protection_e, protection_se, protection_s, protection_sw,
                        protection_w, protection_nw, shore_access, services_nearby,
                        scenery, overall_rating
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    anchorage.anchorage_id, anchorage.name, anchorage.latitude,
                    anchorage.longitude, anchorage.depth_meters,
                    anchorage.bottom_type.value, anchorage.holding_quality.value,
                    anchorage.created_at, anchorage.last_visited,
                    anchorage.visit_count, anchorage.notes, tags_str,
                    anchorage.scope_ratio, anchorage.rode_length_meters,
                    anchorage.anchor_type, weather_json,
                    anchorage.protection_n, anchorage.protection_ne,
                    anchorage.protection_e, anchorage.protection_se,
                    anchorage.protection_s, anchorage.protection_sw,
                    anchorage.protection_w, anchorage.protection_nw,
                    anchorage.shore_access, anchorage.services_nearby,
                    anchorage.scenery, anchorage.overall_rating
                ))

            # Save photos
            for photo in anchorage.photos:
                cursor.execute("""
                    INSERT OR REPLACE INTO anchorage_photos
                    (photo_id, anchorage_id, filename, caption, timestamp, thumbnail_path)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    photo.photo_id, anchorage.anchorage_id, photo.filename,
                    photo.caption, photo.timestamp, photo.thumbnail_path
                ))

            conn.commit()
            conn.close()
            return True

        except Exception as e:
            logger.error(f"Failed to save anchorage: {e}")
            return False

    def get(self, anchorage_id: str) -> Optional[Anchorage]:
        """
        Get an anchorage by ID.

        Args:
            anchorage_id: Anchorage ID

        Returns:
            Anchorage or None if not found
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            cursor.execute(
                "SELECT * FROM anchorages WHERE anchorage_id = ?",
                (anchorage_id,)
            )
            row = cursor.fetchone()

            if not row:
                conn.close()
                return None

            anchorage = self._row_to_anchorage(dict(row))

            # Get photos
            cursor.execute(
                "SELECT * FROM anchorage_photos WHERE anchorage_id = ?",
                (anchorage_id,)
            )
            photo_rows = cursor.fetchall()
            anchorage.photos = [
                AnchoragePhoto(
                    photo_id=r['photo_id'],
                    filename=r['filename'],
                    caption=r['caption'] or "",
                    timestamp=r['timestamp'],
                    thumbnail_path=r['thumbnail_path']
                )
                for r in photo_rows
            ]

            conn.close()
            return anchorage

        except Exception as e:
            logger.error(f"Failed to get anchorage: {e}")
            return None

    def delete(self, anchorage_id: str) -> bool:
        """
        Delete an anchorage.

        Args:
            anchorage_id: Anchorage ID

        Returns:
            True if deleted successfully
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Delete photos
            cursor.execute(
                "DELETE FROM anchorage_photos WHERE anchorage_id = ?",
                (anchorage_id,)
            )

            # Delete anchorage
            cursor.execute(
                "DELETE FROM anchorages WHERE anchorage_id = ?",
                (anchorage_id,)
            )

            conn.commit()
            conn.close()

            # Delete photo files
            photo_dir = self.photos_dir / anchorage_id
            if photo_dir.exists():
                shutil.rmtree(photo_dir)

            return True

        except Exception as e:
            logger.error(f"Failed to delete anchorage: {e}")
            return False

    def search_nearby(
        self,
        latitude: float,
        longitude: float,
        radius_nm: float = 10.0,
        limit: int = 50
    ) -> List[Anchorage]:
        """
        Search for anchorages within a radius.

        Args:
            latitude: Center latitude
            longitude: Center longitude
            radius_nm: Search radius in nautical miles
            limit: Maximum results

        Returns:
            List of anchorages sorted by distance
        """
        radius_meters = radius_nm * 1852  # Convert to meters

        # Calculate bounding box for initial filter
        lat_delta = radius_meters / EARTH_RADIUS_M * (180 / 3.14159)
        lon_delta = lat_delta / max(0.1, abs(latitude) / 90)

        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            cursor.execute("""
                SELECT * FROM anchorages
                WHERE latitude BETWEEN ? AND ?
                AND longitude BETWEEN ? AND ?
            """, (
                latitude - lat_delta, latitude + lat_delta,
                longitude - lon_delta, longitude + lon_delta
            ))

            rows = cursor.fetchall()
            conn.close()

            # Calculate exact distances and filter
            results = []
            for row in rows:
                anchorage = self._row_to_anchorage(dict(row))
                distance = self._haversine_distance(
                    latitude, longitude,
                    anchorage.latitude, anchorage.longitude
                )
                if distance <= radius_meters:
                    anchorage._distance = distance  # Attach for sorting
                    results.append(anchorage)

            # Sort by distance
            results.sort(key=lambda a: a._distance)

            return results[:limit]

        except Exception as e:
            logger.error(f"Failed to search nearby anchorages: {e}")
            return []

    def search_by_name(self, query: str, limit: int = 20) -> List[Anchorage]:
        """
        Search anchorages by name.

        Args:
            query: Search query
            limit: Maximum results

        Returns:
            List of matching anchorages
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            cursor.execute("""
                SELECT * FROM anchorages
                WHERE name LIKE ?
                ORDER BY last_visited DESC
                LIMIT ?
            """, (f"%{query}%", limit))

            rows = cursor.fetchall()
            conn.close()

            return [self._row_to_anchorage(dict(row)) for row in rows]

        except Exception as e:
            logger.error(f"Failed to search anchorages: {e}")
            return []

    def search_by_tag(self, tag: str, limit: int = 50) -> List[Anchorage]:
        """
        Search anchorages by tag.

        Args:
            tag: Tag to search for
            limit: Maximum results

        Returns:
            List of matching anchorages
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            cursor.execute("""
                SELECT * FROM anchorages
                WHERE tags LIKE ?
                ORDER BY overall_rating DESC, last_visited DESC
                LIMIT ?
            """, (f"%{tag}%", limit))

            rows = cursor.fetchall()
            conn.close()

            return [self._row_to_anchorage(dict(row)) for row in rows]

        except Exception as e:
            logger.error(f"Failed to search by tag: {e}")
            return []

    def get_top_rated(
        self,
        bottom_type: Optional[BottomType] = None,
        min_rating: int = 4,
        limit: int = 20
    ) -> List[Anchorage]:
        """
        Get top-rated anchorages.

        Args:
            bottom_type: Filter by bottom type
            min_rating: Minimum overall rating
            limit: Maximum results

        Returns:
            List of top-rated anchorages
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            if bottom_type:
                cursor.execute("""
                    SELECT * FROM anchorages
                    WHERE overall_rating >= ? AND bottom_type = ?
                    ORDER BY overall_rating DESC, visit_count DESC
                    LIMIT ?
                """, (min_rating, bottom_type.value, limit))
            else:
                cursor.execute("""
                    SELECT * FROM anchorages
                    WHERE overall_rating >= ?
                    ORDER BY overall_rating DESC, visit_count DESC
                    LIMIT ?
                """, (min_rating, limit))

            rows = cursor.fetchall()
            conn.close()

            return [self._row_to_anchorage(dict(row)) for row in rows]

        except Exception as e:
            logger.error(f"Failed to get top rated: {e}")
            return []

    def get_recent(self, limit: int = 20) -> List[Anchorage]:
        """
        Get recently visited anchorages.

        Args:
            limit: Maximum results

        Returns:
            List of recent anchorages
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            cursor.execute("""
                SELECT * FROM anchorages
                ORDER BY last_visited DESC
                LIMIT ?
            """, (limit,))

            rows = cursor.fetchall()
            conn.close()

            return [self._row_to_anchorage(dict(row)) for row in rows]

        except Exception as e:
            logger.error(f"Failed to get recent anchorages: {e}")
            return []

    def add_photo(
        self,
        anchorage_id: str,
        photo_path: str,
        caption: str = ""
    ) -> Optional[AnchoragePhoto]:
        """
        Add a photo to an anchorage.

        Args:
            anchorage_id: Anchorage ID
            photo_path: Path to photo file
            caption: Optional caption

        Returns:
            AnchoragePhoto if successful
        """
        try:
            source_path = Path(photo_path)
            if not source_path.exists():
                logger.error(f"Photo file not found: {photo_path}")
                return None

            # Create anchorage photo directory
            dest_dir = self.photos_dir / anchorage_id
            dest_dir.mkdir(parents=True, exist_ok=True)

            # Copy photo
            photo_id = str(uuid.uuid4())
            ext = source_path.suffix
            dest_filename = f"{photo_id}{ext}"
            dest_path = dest_dir / dest_filename

            shutil.copy2(source_path, dest_path)

            # Create photo record
            photo = AnchoragePhoto(
                photo_id=photo_id,
                filename=str(dest_path),
                caption=caption,
                timestamp=time.time()
            )

            # Save to database
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO anchorage_photos
                (photo_id, anchorage_id, filename, caption, timestamp, thumbnail_path)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                photo.photo_id, anchorage_id, photo.filename,
                photo.caption, photo.timestamp, photo.thumbnail_path
            ))

            conn.commit()
            conn.close()

            return photo

        except Exception as e:
            logger.error(f"Failed to add photo: {e}")
            return None

    def get_statistics(self) -> Dict[str, Any]:
        """
        Get database statistics.

        Returns:
            Dictionary with statistics
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute("SELECT COUNT(*) FROM anchorages")
            total_count = cursor.fetchone()[0]

            cursor.execute("""
                SELECT bottom_type, COUNT(*) FROM anchorages
                GROUP BY bottom_type
            """)
            bottom_types = dict(cursor.fetchall())

            cursor.execute("""
                SELECT AVG(overall_rating) FROM anchorages
                WHERE overall_rating > 0
            """)
            avg_rating = cursor.fetchone()[0] or 0

            cursor.execute("SELECT COUNT(*) FROM anchorage_photos")
            photo_count = cursor.fetchone()[0]

            conn.close()

            return {
                "total_anchorages": total_count,
                "bottom_type_counts": bottom_types,
                "average_rating": round(avg_rating, 2),
                "total_photos": photo_count,
            }

        except Exception as e:
            logger.error(f"Failed to get statistics: {e}")
            return {}

    def export_to_json(self, output_path: str) -> bool:
        """
        Export all anchorages to JSON.

        Args:
            output_path: Output file path

        Returns:
            True if successful
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            cursor.execute("SELECT * FROM anchorages")
            rows = cursor.fetchall()
            conn.close()

            anchorages = [self._row_to_anchorage(dict(row)).to_dict() for row in rows]

            with open(output_path, 'w') as f:
                json.dump(anchorages, f, indent=2)

            return True

        except Exception as e:
            logger.error(f"Failed to export to JSON: {e}")
            return False

    def import_from_json(self, input_path: str) -> int:
        """
        Import anchorages from JSON.

        Args:
            input_path: Input file path

        Returns:
            Number of anchorages imported
        """
        try:
            with open(input_path, 'r') as f:
                data = json.load(f)

            count = 0
            for item in data:
                anchorage = Anchorage.from_dict(item)
                if self.save(anchorage):
                    count += 1

            return count

        except Exception as e:
            logger.error(f"Failed to import from JSON: {e}")
            return 0

    def _row_to_anchorage(self, row: Dict[str, Any]) -> Anchorage:
        """Convert database row to Anchorage object."""
        weather = None
        if row.get('weather_json'):
            try:
                weather = WeatherConditions.from_dict(json.loads(row['weather_json']))
            except Exception:
                pass

        tags = row.get('tags', '').split(',') if row.get('tags') else []

        return Anchorage(
            anchorage_id=row['anchorage_id'],
            name=row['name'],
            latitude=row['latitude'],
            longitude=row['longitude'],
            depth_meters=row.get('depth_meters', 0),
            bottom_type=BottomType(row.get('bottom_type', 'unknown')),
            holding_quality=HoldingQuality(row.get('holding_quality', 'unknown')),
            created_at=row.get('created_at', 0),
            last_visited=row.get('last_visited', 0),
            visit_count=row.get('visit_count', 1),
            notes=row.get('notes', ''),
            tags=tags,
            scope_ratio=row.get('scope_ratio', 0),
            rode_length_meters=row.get('rode_length_meters', 0),
            anchor_type=row.get('anchor_type', ''),
            weather=weather,
            protection_n=row.get('protection_n', 0),
            protection_ne=row.get('protection_ne', 0),
            protection_e=row.get('protection_e', 0),
            protection_se=row.get('protection_se', 0),
            protection_s=row.get('protection_s', 0),
            protection_sw=row.get('protection_sw', 0),
            protection_w=row.get('protection_w', 0),
            protection_nw=row.get('protection_nw', 0),
            shore_access=row.get('shore_access', 0),
            services_nearby=row.get('services_nearby', 0),
            scenery=row.get('scenery', 0),
            overall_rating=row.get('overall_rating', 0),
        )

    @staticmethod
    def _haversine_distance(
        lat1: float, lon1: float,
        lat2: float, lon2: float
    ) -> float:
        """Calculate distance between two points in meters."""
        import math

        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)

        a = (
            math.sin(dlat / 2) ** 2 +
            math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2) ** 2
        )
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

        return EARTH_RADIUS_M * c
