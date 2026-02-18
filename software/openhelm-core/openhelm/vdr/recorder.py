"""
Continuous data recording for the Voyage Data Recorder.

Records all instrument data at configurable intervals with
circular buffer storage for configurable retention periods.
"""

import asyncio
import json
import logging
import sqlite3
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

from openhelm.config import load_config
from openhelm.mqtt import MQTTClient
from openhelm.signalk import SignalKClient, SignalKPaths

logger = logging.getLogger(__name__)


class DataCategory(Enum):
    """Categories of VDR data with different recording intervals."""

    # High-frequency data (every second)
    POSITION = "position"
    HEADING = "heading"
    SPEED = "speed"
    RUDDER = "rudder"

    # Medium-frequency data (every 5 seconds)
    DEPTH = "depth"
    WIND = "wind"
    WEATHER = "weather"
    ENGINE = "engine"

    # Low-frequency data (every 30 seconds)
    AIS = "ais"

    # Event-driven data (as it occurs)
    AUTOPILOT = "autopilot"
    ALARM = "alarm"
    COMMAND = "command"
    NMEA = "nmea"


@dataclass
class RecordingConfig:
    """Configuration for VDR recording."""

    # Storage settings
    storage_path: Path = field(default_factory=lambda: Path("/mnt/nas/vdr/data"))
    retention_days: int = 30
    max_storage_gb: float = 100.0

    # Recording intervals (seconds)
    position_interval: float = 1.0
    heading_interval: float = 1.0
    speed_interval: float = 1.0
    depth_interval: float = 5.0
    wind_interval: float = 5.0
    weather_interval: float = 5.0
    engine_interval: float = 5.0
    ais_interval: float = 30.0

    # Data sources
    signalk_enabled: bool = True
    mqtt_enabled: bool = True
    nmea_enabled: bool = True

    # Database settings
    db_checkpoint_interval: int = 300  # WAL checkpoint every 5 minutes
    db_vacuum_interval: int = 86400  # Vacuum daily

    # Compression
    compress_older_than_hours: int = 24


@dataclass
class DataRecord:
    """A single data record."""

    id: str
    timestamp: float
    category: DataCategory
    source: str
    path: str
    value: Any
    unit: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "timestamp": self.timestamp,
            "category": self.category.value,
            "source": self.source,
            "path": self.path,
            "value": self.value,
            "unit": self.unit,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DataRecord":
        """Create from dictionary."""
        return cls(
            id=data["id"],
            timestamp=data["timestamp"],
            category=DataCategory(data["category"]),
            source=data["source"],
            path=data["path"],
            value=data["value"],
            unit=data.get("unit"),
            metadata=data.get("metadata"),
        )


class VDRDatabase:
    """SQLite database for VDR data storage."""

    def __init__(self, db_path: Path):
        """
        Initialize VDR database.

        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: Optional[sqlite3.Connection] = None
        self._lock = threading.Lock()
        self._init_db()

    def _init_db(self) -> None:
        """Initialize database schema."""
        conn = self._get_connection()
        cursor = conn.cursor()

        # Main data table with time-series optimized schema
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS vdr_data (
                id TEXT PRIMARY KEY,
                timestamp REAL NOT NULL,
                category TEXT NOT NULL,
                source TEXT NOT NULL,
                path TEXT NOT NULL,
                value TEXT NOT NULL,
                unit TEXT,
                metadata TEXT,
                created_at REAL DEFAULT (strftime('%s', 'now'))
            )
        """)

        # Create indexes for efficient querying
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_vdr_timestamp
            ON vdr_data(timestamp)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_vdr_category
            ON vdr_data(category, timestamp)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_vdr_path
            ON vdr_data(path, timestamp)
        """)

        # Incidents table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS incidents (
                id TEXT PRIMARY KEY,
                timestamp REAL NOT NULL,
                type TEXT NOT NULL,
                description TEXT,
                severity TEXT,
                position_lat REAL,
                position_lon REAL,
                data_start REAL NOT NULL,
                data_end REAL,
                preserved BOOLEAN DEFAULT 1,
                exported BOOLEAN DEFAULT 0,
                metadata TEXT
            )
        """)

        # Session tracking
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS recording_sessions (
                id TEXT PRIMARY KEY,
                start_time REAL NOT NULL,
                end_time REAL,
                records_count INTEGER DEFAULT 0,
                bytes_written INTEGER DEFAULT 0,
                status TEXT DEFAULT 'active'
            )
        """)

        conn.commit()

    def _get_connection(self) -> sqlite3.Connection:
        """Get database connection with WAL mode."""
        if self._conn is None:
            self._conn = sqlite3.connect(
                str(self.db_path),
                check_same_thread=False,
                isolation_level=None,  # autocommit
            )
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA synchronous=NORMAL")
            self._conn.execute("PRAGMA cache_size=-64000")  # 64MB cache
            self._conn.row_factory = sqlite3.Row
        return self._conn

    def insert_record(self, record: DataRecord) -> None:
        """Insert a single data record."""
        with self._lock:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO vdr_data
                (id, timestamp, category, source, path, value, unit, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                record.id,
                record.timestamp,
                record.category.value,
                record.source,
                record.path,
                json.dumps(record.value),
                record.unit,
                json.dumps(record.metadata) if record.metadata else None,
            ))

    def insert_records_batch(self, records: List[DataRecord]) -> None:
        """Insert multiple records in a batch."""
        if not records:
            return

        with self._lock:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.executemany("""
                INSERT INTO vdr_data
                (id, timestamp, category, source, path, value, unit, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, [
                (
                    r.id,
                    r.timestamp,
                    r.category.value,
                    r.source,
                    r.path,
                    json.dumps(r.value),
                    r.unit,
                    json.dumps(r.metadata) if r.metadata else None,
                )
                for r in records
            ])

    def query_records(
        self,
        start_time: Optional[float] = None,
        end_time: Optional[float] = None,
        categories: Optional[List[DataCategory]] = None,
        paths: Optional[List[str]] = None,
        limit: int = 10000,
    ) -> List[DataRecord]:
        """Query records with filters."""
        with self._lock:
            conn = self._get_connection()
            cursor = conn.cursor()

            query = "SELECT * FROM vdr_data WHERE 1=1"
            params: List[Any] = []

            if start_time is not None:
                query += " AND timestamp >= ?"
                params.append(start_time)

            if end_time is not None:
                query += " AND timestamp <= ?"
                params.append(end_time)

            if categories:
                placeholders = ",".join("?" * len(categories))
                query += f" AND category IN ({placeholders})"
                params.extend([c.value for c in categories])

            if paths:
                placeholders = ",".join("?" * len(paths))
                query += f" AND path IN ({placeholders})"
                params.extend(paths)

            query += " ORDER BY timestamp ASC LIMIT ?"
            params.append(limit)

            cursor.execute(query, params)
            rows = cursor.fetchall()

            records = []
            for row in rows:
                records.append(DataRecord(
                    id=row["id"],
                    timestamp=row["timestamp"],
                    category=DataCategory(row["category"]),
                    source=row["source"],
                    path=row["path"],
                    value=json.loads(row["value"]),
                    unit=row["unit"],
                    metadata=json.loads(row["metadata"]) if row["metadata"] else None,
                ))

            return records

    def delete_old_records(self, older_than: float) -> int:
        """Delete records older than timestamp."""
        with self._lock:
            conn = self._get_connection()
            cursor = conn.cursor()

            # Don't delete records that are part of preserved incidents
            cursor.execute("""
                DELETE FROM vdr_data
                WHERE timestamp < ?
                AND NOT EXISTS (
                    SELECT 1 FROM incidents
                    WHERE preserved = 1
                    AND vdr_data.timestamp BETWEEN data_start AND data_end
                )
            """, (older_than,))

            deleted = cursor.rowcount
            logger.info(f"Deleted {deleted} old VDR records")
            return deleted

    def get_storage_stats(self) -> Dict[str, Any]:
        """Get storage statistics."""
        with self._lock:
            conn = self._get_connection()
            cursor = conn.cursor()

            # Get record counts by category
            cursor.execute("""
                SELECT category, COUNT(*) as count
                FROM vdr_data
                GROUP BY category
            """)
            category_counts = {row["category"]: row["count"] for row in cursor.fetchall()}

            # Get total records
            cursor.execute("SELECT COUNT(*) as total FROM vdr_data")
            total_records = cursor.fetchone()["total"]

            # Get time range
            cursor.execute("""
                SELECT MIN(timestamp) as oldest, MAX(timestamp) as newest
                FROM vdr_data
            """)
            row = cursor.fetchone()
            oldest = row["oldest"]
            newest = row["newest"]

            # Get database size
            db_size = self.db_path.stat().st_size if self.db_path.exists() else 0

            return {
                "total_records": total_records,
                "category_counts": category_counts,
                "oldest_record": oldest,
                "newest_record": newest,
                "database_size_bytes": db_size,
                "database_size_mb": db_size / (1024 * 1024),
            }

    def checkpoint(self) -> None:
        """Force WAL checkpoint."""
        with self._lock:
            conn = self._get_connection()
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    def vacuum(self) -> None:
        """Vacuum database to reclaim space."""
        with self._lock:
            conn = self._get_connection()
            conn.execute("VACUUM")

    def close(self) -> None:
        """Close database connection."""
        if self._conn:
            self._conn.close()
            self._conn = None


class VDRRecorder:
    """
    Main VDR recorder that continuously logs instrument data.

    Collects data from Signal K, MQTT, and direct NMEA sources
    at configurable intervals.
    """

    def __init__(
        self,
        config: Optional[RecordingConfig] = None,
        signalk_client: Optional[SignalKClient] = None,
        mqtt_client: Optional[MQTTClient] = None,
    ):
        """
        Initialize VDR recorder.

        Args:
            config: Recording configuration
            signalk_client: Optional pre-configured Signal K client
            mqtt_client: Optional pre-configured MQTT client
        """
        self.config = config or RecordingConfig()
        self._signalk = signalk_client
        self._mqtt = mqtt_client

        # Initialize database
        db_path = self.config.storage_path / "vdr.db"
        self._db = VDRDatabase(db_path)

        # Recording state
        self._running = False
        self._session_id: Optional[str] = None
        self._record_buffer: List[DataRecord] = []
        self._buffer_lock = threading.Lock()

        # Last values for change detection
        self._last_values: Dict[str, Tuple[float, Any]] = {}

        # Recording tasks
        self._tasks: List[asyncio.Task] = []

        # Callbacks for incident triggers
        self._alarm_callbacks: List[Callable[[str, Any], None]] = []

        # Statistics
        self._stats = {
            "records_total": 0,
            "records_by_category": {},
            "start_time": None,
            "last_record_time": None,
        }

    async def start(self) -> None:
        """Start VDR recording."""
        if self._running:
            logger.warning("VDR recorder already running")
            return

        logger.info("Starting VDR recorder")
        self._running = True
        self._session_id = str(uuid.uuid4())
        self._stats["start_time"] = time.time()

        # Connect to data sources
        await self._connect_sources()

        # Start recording tasks
        self._tasks = [
            asyncio.create_task(self._record_position()),
            asyncio.create_task(self._record_heading()),
            asyncio.create_task(self._record_speed()),
            asyncio.create_task(self._record_depth()),
            asyncio.create_task(self._record_wind()),
            asyncio.create_task(self._record_weather()),
            asyncio.create_task(self._record_engine()),
            asyncio.create_task(self._record_ais()),
            asyncio.create_task(self._flush_buffer()),
            asyncio.create_task(self._maintenance_task()),
        ]

        # Subscribe to event-driven data
        self._subscribe_events()

        logger.info(f"VDR recording started, session: {self._session_id}")

    async def stop(self) -> None:
        """Stop VDR recording."""
        if not self._running:
            return

        logger.info("Stopping VDR recorder")
        self._running = False

        # Cancel all tasks
        for task in self._tasks:
            task.cancel()

        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()

        # Flush remaining buffer
        self._flush_buffer_sync()

        # Disconnect from sources
        await self._disconnect_sources()

        logger.info("VDR recorder stopped")

    async def _connect_sources(self) -> None:
        """Connect to data sources."""
        if self.config.signalk_enabled and not self._signalk:
            config = load_config()
            self._signalk = SignalKClient(config=config.signalk)

        if self.config.mqtt_enabled and not self._mqtt:
            config = load_config()
            self._mqtt = MQTTClient(config=config.mqtt)
            self._mqtt.connect()

    async def _disconnect_sources(self) -> None:
        """Disconnect from data sources."""
        if self._signalk:
            self._signalk.stop_streaming()
        if self._mqtt:
            self._mqtt.disconnect()

    def _subscribe_events(self) -> None:
        """Subscribe to event-driven data sources."""
        if self._mqtt:
            # Autopilot commands and responses
            self._mqtt.subscribe(
                "openhelm/autopilot/#",
                self._handle_autopilot_event,
            )

            # Alarms
            self._mqtt.subscribe(
                "openhelm/alarms/#",
                self._handle_alarm_event,
            )

            # NMEA sentences
            self._mqtt.subscribe(
                "openhelm/nmea/#",
                self._handle_nmea_event,
            )

    def _handle_autopilot_event(self, topic: str, payload: Any) -> None:
        """Handle autopilot events."""
        self._record(
            category=DataCategory.AUTOPILOT,
            source="mqtt",
            path=topic,
            value=payload,
        )

    def _handle_alarm_event(self, topic: str, payload: Any) -> None:
        """Handle alarm events."""
        self._record(
            category=DataCategory.ALARM,
            source="mqtt",
            path=topic,
            value=payload,
        )

        # Notify incident capture
        for callback in self._alarm_callbacks:
            try:
                callback(topic, payload)
            except Exception as e:
                logger.error(f"Error in alarm callback: {e}")

    def _handle_nmea_event(self, topic: str, payload: Any) -> None:
        """Handle NMEA sentence events."""
        self._record(
            category=DataCategory.NMEA,
            source="mqtt",
            path=topic,
            value=payload,
        )

    def register_alarm_callback(
        self,
        callback: Callable[[str, Any], None],
    ) -> None:
        """Register callback for alarm events."""
        self._alarm_callbacks.append(callback)

    def _record(
        self,
        category: DataCategory,
        source: str,
        path: str,
        value: Any,
        unit: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Record a data point."""
        record = DataRecord(
            id=str(uuid.uuid4()),
            timestamp=time.time(),
            category=category,
            source=source,
            path=path,
            value=value,
            unit=unit,
            metadata=metadata,
        )

        with self._buffer_lock:
            self._record_buffer.append(record)

        # Update statistics
        self._stats["records_total"] += 1
        self._stats["last_record_time"] = record.timestamp
        cat_name = category.value
        self._stats["records_by_category"][cat_name] = \
            self._stats["records_by_category"].get(cat_name, 0) + 1

    async def _record_position(self) -> None:
        """Record position data at configured interval."""
        while self._running:
            try:
                if self._signalk:
                    pos = self._signalk.get_position()
                    if pos:
                        self._record(
                            category=DataCategory.POSITION,
                            source="signalk",
                            path=SignalKPaths.POSITION,
                            value=pos,
                            metadata={"lat": pos.get("latitude"), "lon": pos.get("longitude")},
                        )
            except Exception as e:
                logger.error(f"Error recording position: {e}")

            await asyncio.sleep(self.config.position_interval)

    async def _record_heading(self) -> None:
        """Record heading data at configured interval."""
        while self._running:
            try:
                if self._signalk:
                    heading = self._signalk.get_value(SignalKPaths.HEADING_TRUE)
                    if heading and heading.value is not None:
                        self._record(
                            category=DataCategory.HEADING,
                            source="signalk",
                            path=SignalKPaths.HEADING_TRUE,
                            value=heading.value,
                            unit="rad",
                        )
            except Exception as e:
                logger.error(f"Error recording heading: {e}")

            await asyncio.sleep(self.config.heading_interval)

    async def _record_speed(self) -> None:
        """Record speed data at configured interval."""
        while self._running:
            try:
                if self._signalk:
                    # Speed over ground
                    sog = self._signalk.get_value(SignalKPaths.SPEED_OVER_GROUND)
                    if sog and sog.value is not None:
                        self._record(
                            category=DataCategory.SPEED,
                            source="signalk",
                            path=SignalKPaths.SPEED_OVER_GROUND,
                            value=sog.value,
                            unit="m/s",
                        )

                    # Course over ground
                    cog = self._signalk.get_value(SignalKPaths.COURSE_OVER_GROUND)
                    if cog and cog.value is not None:
                        self._record(
                            category=DataCategory.SPEED,
                            source="signalk",
                            path=SignalKPaths.COURSE_OVER_GROUND,
                            value=cog.value,
                            unit="rad",
                        )
            except Exception as e:
                logger.error(f"Error recording speed: {e}")

            await asyncio.sleep(self.config.speed_interval)

    async def _record_depth(self) -> None:
        """Record depth data at configured interval."""
        while self._running:
            try:
                if self._signalk:
                    depth = self._signalk.get_value(SignalKPaths.DEPTH)
                    if depth and depth.value is not None:
                        self._record(
                            category=DataCategory.DEPTH,
                            source="signalk",
                            path=SignalKPaths.DEPTH,
                            value=depth.value,
                            unit="m",
                        )
            except Exception as e:
                logger.error(f"Error recording depth: {e}")

            await asyncio.sleep(self.config.depth_interval)

    async def _record_wind(self) -> None:
        """Record wind data at configured interval."""
        while self._running:
            try:
                if self._signalk:
                    # Apparent wind
                    aws = self._signalk.get_value(SignalKPaths.WIND_SPEED_APPARENT)
                    if aws and aws.value is not None:
                        self._record(
                            category=DataCategory.WIND,
                            source="signalk",
                            path=SignalKPaths.WIND_SPEED_APPARENT,
                            value=aws.value,
                            unit="m/s",
                        )

                    awa = self._signalk.get_value(SignalKPaths.WIND_ANGLE_APPARENT)
                    if awa and awa.value is not None:
                        self._record(
                            category=DataCategory.WIND,
                            source="signalk",
                            path=SignalKPaths.WIND_ANGLE_APPARENT,
                            value=awa.value,
                            unit="rad",
                        )

                    # True wind
                    tws = self._signalk.get_value(SignalKPaths.WIND_SPEED_TRUE)
                    if tws and tws.value is not None:
                        self._record(
                            category=DataCategory.WIND,
                            source="signalk",
                            path=SignalKPaths.WIND_SPEED_TRUE,
                            value=tws.value,
                            unit="m/s",
                        )
            except Exception as e:
                logger.error(f"Error recording wind: {e}")

            await asyncio.sleep(self.config.wind_interval)

    async def _record_weather(self) -> None:
        """Record weather data at configured interval."""
        while self._running:
            try:
                if self._signalk:
                    # Air temperature
                    air_temp = self._signalk.get_value(SignalKPaths.AIR_TEMPERATURE)
                    if air_temp and air_temp.value is not None:
                        self._record(
                            category=DataCategory.WEATHER,
                            source="signalk",
                            path=SignalKPaths.AIR_TEMPERATURE,
                            value=air_temp.value,
                            unit="K",
                        )

                    # Barometric pressure
                    pressure = self._signalk.get_value(SignalKPaths.PRESSURE)
                    if pressure and pressure.value is not None:
                        self._record(
                            category=DataCategory.WEATHER,
                            source="signalk",
                            path=SignalKPaths.PRESSURE,
                            value=pressure.value,
                            unit="Pa",
                        )

                    # Humidity
                    humidity = self._signalk.get_value(SignalKPaths.HUMIDITY)
                    if humidity and humidity.value is not None:
                        self._record(
                            category=DataCategory.WEATHER,
                            source="signalk",
                            path=SignalKPaths.HUMIDITY,
                            value=humidity.value,
                            unit="ratio",
                        )

                    # Water temperature
                    water_temp = self._signalk.get_value(SignalKPaths.WATER_TEMPERATURE)
                    if water_temp and water_temp.value is not None:
                        self._record(
                            category=DataCategory.WEATHER,
                            source="signalk",
                            path=SignalKPaths.WATER_TEMPERATURE,
                            value=water_temp.value,
                            unit="K",
                        )
            except Exception as e:
                logger.error(f"Error recording weather: {e}")

            await asyncio.sleep(self.config.weather_interval)

    async def _record_engine(self) -> None:
        """Record engine data at configured interval."""
        while self._running:
            try:
                if self._signalk:
                    # Main engine
                    rpm = self._signalk.get_value(SignalKPaths.engine_rpm("main"))
                    if rpm and rpm.value is not None:
                        self._record(
                            category=DataCategory.ENGINE,
                            source="signalk",
                            path=SignalKPaths.engine_rpm("main"),
                            value=rpm.value,
                            unit="rpm",
                        )

                    temp = self._signalk.get_value(SignalKPaths.engine_temperature("main"))
                    if temp and temp.value is not None:
                        self._record(
                            category=DataCategory.ENGINE,
                            source="signalk",
                            path=SignalKPaths.engine_temperature("main"),
                            value=temp.value,
                            unit="K",
                        )

                    # Fuel level
                    fuel = self._signalk.get_value(SignalKPaths.fuel_level("main"))
                    if fuel and fuel.value is not None:
                        self._record(
                            category=DataCategory.ENGINE,
                            source="signalk",
                            path=SignalKPaths.fuel_level("main"),
                            value=fuel.value,
                            unit="ratio",
                        )
            except Exception as e:
                logger.error(f"Error recording engine: {e}")

            await asyncio.sleep(self.config.engine_interval)

    async def _record_ais(self) -> None:
        """Record AIS targets at configured interval."""
        while self._running:
            try:
                if self._signalk:
                    # Get AIS targets from Signal K
                    ais_data = self._signalk.get("vessels")
                    if ais_data:
                        # Filter to only AIS targets (not self)
                        targets = {
                            k: v for k, v in ais_data.items()
                            if k != "self" and not k.startswith("urn:mrn:signalk:uuid")
                        }

                        if targets:
                            self._record(
                                category=DataCategory.AIS,
                                source="signalk",
                                path="ais.targets",
                                value=targets,
                                metadata={"target_count": len(targets)},
                            )
            except Exception as e:
                logger.error(f"Error recording AIS: {e}")

            await asyncio.sleep(self.config.ais_interval)

    async def _flush_buffer(self) -> None:
        """Periodically flush buffer to database."""
        while self._running:
            try:
                self._flush_buffer_sync()
            except Exception as e:
                logger.error(f"Error flushing buffer: {e}")

            await asyncio.sleep(1.0)  # Flush every second

    def _flush_buffer_sync(self) -> None:
        """Flush buffer to database synchronously."""
        with self._buffer_lock:
            if not self._record_buffer:
                return

            records = self._record_buffer.copy()
            self._record_buffer.clear()

        self._db.insert_records_batch(records)

    async def _maintenance_task(self) -> None:
        """Periodic maintenance tasks."""
        last_checkpoint = time.time()
        last_vacuum = time.time()
        last_cleanup = time.time()

        while self._running:
            try:
                now = time.time()

                # WAL checkpoint
                if now - last_checkpoint > self.config.db_checkpoint_interval:
                    self._db.checkpoint()
                    last_checkpoint = now

                # Vacuum (less frequent)
                if now - last_vacuum > self.config.db_vacuum_interval:
                    self._db.vacuum()
                    last_vacuum = now

                # Cleanup old records
                if now - last_cleanup > 3600:  # Every hour
                    retention_seconds = self.config.retention_days * 86400
                    older_than = now - retention_seconds
                    self._db.delete_old_records(older_than)
                    last_cleanup = now

            except Exception as e:
                logger.error(f"Error in maintenance task: {e}")

            await asyncio.sleep(60)  # Check every minute

    def get_stats(self) -> Dict[str, Any]:
        """Get recording statistics."""
        db_stats = self._db.get_storage_stats()

        return {
            **self._stats,
            "session_id": self._session_id,
            "running": self._running,
            "buffer_size": len(self._record_buffer),
            **db_stats,
        }

    def query_data(
        self,
        start_time: Optional[float] = None,
        end_time: Optional[float] = None,
        categories: Optional[List[DataCategory]] = None,
        paths: Optional[List[str]] = None,
        limit: int = 10000,
    ) -> List[DataRecord]:
        """Query recorded data."""
        return self._db.query_records(
            start_time=start_time,
            end_time=end_time,
            categories=categories,
            paths=paths,
            limit=limit,
        )

    def close(self) -> None:
        """Close the recorder and release resources."""
        self._db.close()
