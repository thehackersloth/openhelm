"""
Digital Ship's Log for OpenHelm.

Provides automatic hourly entries, manual observations, crew watch logging,
fuel/water consumption tracking, port entry/exit, and photo attachments.
"""

import json
import logging
import sqlite3
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from enum import Enum
import threading
import time

logger = logging.getLogger(__name__)


class EntryType(str, Enum):
    """Log entry types."""
    AUTO = "auto"
    MANUAL = "manual"
    PORT = "port"
    EVENT = "event"


class SeaState(str, Enum):
    """Sea state descriptions."""
    CALM = "calm"
    SLIGHT = "slight"
    MODERATE = "moderate"
    ROUGH = "rough"
    VERY_ROUGH = "very_rough"


class Visibility(str, Enum):
    """Visibility conditions."""
    GOOD = "good"
    MODERATE = "moderate"
    POOR = "poor"
    FOG = "fog"


class ObservationCategory(str, Enum):
    """Categories for manual observations."""
    WILDLIFE = "wildlife"
    VESSEL = "vessel"
    NAVIGATION = "navigation"
    SAFETY = "safety"
    WEATHER = "weather"
    OTHER = "other"


@dataclass
class Position:
    """Geographic position."""
    latitude: float
    longitude: float

    def to_dms(self) -> tuple:
        """Convert to degrees, minutes, seconds format."""
        def convert(decimal: float, directions: tuple) -> str:
            direction = directions[0] if decimal >= 0 else directions[1]
            decimal = abs(decimal)
            degrees = int(decimal)
            minutes = int((decimal - degrees) * 60)
            seconds = ((decimal - degrees) * 60 - minutes) * 60
            return f"{degrees}\u00b0{minutes}'{seconds:.1f}\"{direction}"

        lat_str = convert(self.latitude, ('N', 'S'))
        lon_str = convert(self.longitude, ('E', 'W'))
        return lat_str, lon_str


@dataclass
class WeatherData:
    """Weather conditions."""
    wind_speed_apparent: Optional[float] = None
    wind_direction_apparent: Optional[float] = None
    wind_speed_true: Optional[float] = None
    wind_direction_true: Optional[float] = None
    barometric_pressure: Optional[float] = None
    air_temperature: Optional[float] = None
    water_temperature: Optional[float] = None
    sea_state: Optional[SeaState] = None
    visibility: Optional[Visibility] = None
    description: Optional[str] = None


@dataclass
class NavigationData:
    """Navigation data."""
    course_over_ground: Optional[float] = None
    speed_over_water: Optional[float] = None
    speed_over_ground: Optional[float] = None
    heading_true: Optional[float] = None
    heading_magnetic: Optional[float] = None
    depth: Optional[float] = None


@dataclass
class VesselState:
    """Vessel state data."""
    engine_hours: Optional[float] = None
    engine_rpm: Optional[int] = None
    fuel_level: Optional[float] = None
    water_level: Optional[float] = None
    battery_voltage: Optional[float] = None


@dataclass
class LogEntry:
    """Complete log entry."""
    id: Optional[int] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    entry_type: EntryType = EntryType.AUTO

    # Position
    position: Optional[Position] = None

    # Navigation
    navigation: NavigationData = field(default_factory=NavigationData)

    # Weather
    weather: WeatherData = field(default_factory=WeatherData)

    # Vessel state
    vessel: VesselState = field(default_factory=VesselState)

    # Watch
    watch_captain: Optional[str] = None
    crew_on_watch: List[str] = field(default_factory=list)

    # Notes
    notes: Optional[str] = None

    # Reference
    passage_id: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for database storage."""
        data = {
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'entry_type': self.entry_type.value if isinstance(self.entry_type, EntryType) else self.entry_type,
            'notes': self.notes,
            'passage_id': self.passage_id,
            'watch_captain': self.watch_captain,
            'crew_on_watch': json.dumps(self.crew_on_watch) if self.crew_on_watch else None,
        }

        if self.position:
            data['latitude'] = self.position.latitude
            data['longitude'] = self.position.longitude

        if self.navigation:
            data.update({
                'course_over_ground': self.navigation.course_over_ground,
                'speed_over_water': self.navigation.speed_over_water,
                'speed_over_ground': self.navigation.speed_over_ground,
                'heading_true': self.navigation.heading_true,
                'heading_magnetic': self.navigation.heading_magnetic,
                'depth': self.navigation.depth,
            })

        if self.weather:
            data.update({
                'wind_speed_apparent': self.weather.wind_speed_apparent,
                'wind_direction_apparent': self.weather.wind_direction_apparent,
                'wind_speed_true': self.weather.wind_speed_true,
                'wind_direction_true': self.weather.wind_direction_true,
                'barometric_pressure': self.weather.barometric_pressure,
                'air_temperature': self.weather.air_temperature,
                'water_temperature': self.weather.water_temperature,
                'sea_state': self.weather.sea_state.value if isinstance(self.weather.sea_state, SeaState) else self.weather.sea_state,
                'visibility': self.weather.visibility.value if isinstance(self.weather.visibility, Visibility) else self.weather.visibility,
                'weather_description': self.weather.description,
            })

        if self.vessel:
            data.update({
                'engine_hours': self.vessel.engine_hours,
                'engine_rpm': self.vessel.engine_rpm,
                'fuel_level': self.vessel.fuel_level,
                'water_level': self.vessel.water_level,
                'battery_voltage': self.vessel.battery_voltage,
            })

        return data


@dataclass
class Observation:
    """Manual observation or note."""
    id: Optional[int] = None
    log_entry_id: Optional[int] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    category: ObservationCategory = ObservationCategory.OTHER
    observation: str = ""
    recorded_by: Optional[str] = None


@dataclass
class LogPhoto:
    """Photo attachment for log entry."""
    id: Optional[int] = None
    log_entry_id: Optional[int] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    file_path: str = ""
    thumbnail_path: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    caption: Optional[str] = None
    recorded_by: Optional[str] = None


@dataclass
class PortEntry:
    """Port entry/exit record."""
    id: Optional[int] = None
    log_entry_id: Optional[int] = None
    port_name: str = ""
    country: Optional[str] = None
    port_code: Optional[str] = None

    entry_type: str = "arrival"  # 'arrival' or 'departure'
    timestamp: datetime = field(default_factory=datetime.utcnow)

    latitude: Optional[float] = None
    longitude: Optional[float] = None
    berth_location: Optional[str] = None

    # Clearance
    customs_cleared: bool = False
    immigration_cleared: bool = False
    health_cleared: bool = False
    port_authority_cleared: bool = False
    clearance_number: Optional[str] = None
    clearance_date: Optional[datetime] = None

    documents_required: List[str] = field(default_factory=list)
    documents_submitted: List[str] = field(default_factory=list)

    port_fees: Optional[float] = None
    currency: str = "USD"
    notes: Optional[str] = None


@dataclass
class ConsumptionRecord:
    """Fuel/water consumption record."""
    id: Optional[int] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    resource_type: str = "fuel"  # 'fuel', 'water', 'lpg', 'diesel'
    transaction_type: str = "consumption"  # 'fill', 'consumption', 'transfer'
    quantity: float = 0.0
    unit: str = "liters"

    tank_name: Optional[str] = None
    level_before: Optional[float] = None
    level_after: Optional[float] = None

    cost: Optional[float] = None
    currency: str = "USD"
    location: Optional[str] = None

    log_entry_id: Optional[int] = None
    passage_id: Optional[int] = None
    notes: Optional[str] = None


class ShipsLog:
    """
    Digital ship's log manager.

    Handles automatic hourly entries, manual observations, crew watch logging,
    fuel/water consumption tracking, and port entry/exit records.
    """

    def __init__(self, db_path: Union[str, Path], signalk_client=None):
        """
        Initialize ship's log.

        Args:
            db_path: Path to SQLite database
            signalk_client: Optional Signal K client for automatic data collection
        """
        self.db_path = Path(db_path)
        self.signalk_client = signalk_client
        self._ensure_database()

        # Auto-logging
        self._auto_log_thread: Optional[threading.Thread] = None
        self._auto_log_running = False
        self._auto_log_interval = 3600  # 1 hour in seconds
        self._current_passage_id: Optional[int] = None
        self._current_watch: Dict[str, Any] = {}

    def _ensure_database(self):
        """Ensure database and tables exist."""
        schema_path = Path(__file__).parent / "schema.sql"
        if schema_path.exists():
            with open(schema_path, 'r') as f:
                schema = f.read()
            with self._get_connection() as conn:
                conn.executescript(schema)

    def _get_connection(self) -> sqlite3.Connection:
        """Get database connection."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    # =========================================================================
    # Log Entry Management
    # =========================================================================

    def create_entry(self, entry: LogEntry) -> int:
        """
        Create a new log entry.

        Args:
            entry: LogEntry to create

        Returns:
            ID of created entry
        """
        data = entry.to_dict()
        columns = list(data.keys())
        placeholders = ['?' for _ in columns]

        with self._get_connection() as conn:
            cursor = conn.execute(
                f"INSERT INTO log_entries ({', '.join(columns)}) VALUES ({', '.join(placeholders)})",
                list(data.values())
            )
            entry_id = cursor.lastrowid
            conn.commit()

        logger.info(f"Created log entry {entry_id}")
        return entry_id

    def get_entry(self, entry_id: int) -> Optional[LogEntry]:
        """Get log entry by ID."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM log_entries WHERE id = ?",
                (entry_id,)
            ).fetchone()

        if not row:
            return None

        return self._row_to_entry(dict(row))

    def get_entries(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        entry_type: Optional[EntryType] = None,
        passage_id: Optional[int] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[LogEntry]:
        """
        Get log entries with optional filters.

        Args:
            start_time: Filter entries after this time
            end_time: Filter entries before this time
            entry_type: Filter by entry type
            passage_id: Filter by passage
            limit: Maximum number of entries to return
            offset: Offset for pagination

        Returns:
            List of matching log entries
        """
        query = "SELECT * FROM log_entries WHERE 1=1"
        params = []

        if start_time:
            query += " AND timestamp >= ?"
            params.append(start_time.isoformat())
        if end_time:
            query += " AND timestamp <= ?"
            params.append(end_time.isoformat())
        if entry_type:
            query += " AND entry_type = ?"
            params.append(entry_type.value)
        if passage_id:
            query += " AND passage_id = ?"
            params.append(passage_id)

        query += " ORDER BY timestamp DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        with self._get_connection() as conn:
            rows = conn.execute(query, params).fetchall()

        return [self._row_to_entry(dict(row)) for row in rows]

    def update_entry(self, entry_id: int, updates: Dict[str, Any]) -> bool:
        """Update a log entry."""
        set_clause = ', '.join(f"{k} = ?" for k in updates.keys())
        values = list(updates.values()) + [entry_id]

        with self._get_connection() as conn:
            conn.execute(
                f"UPDATE log_entries SET {set_clause} WHERE id = ?",
                values
            )
            conn.commit()

        return True

    def delete_entry(self, entry_id: int) -> bool:
        """Delete a log entry."""
        with self._get_connection() as conn:
            conn.execute("DELETE FROM log_entries WHERE id = ?", (entry_id,))
            conn.commit()

        return True

    def _row_to_entry(self, row: Dict[str, Any]) -> LogEntry:
        """Convert database row to LogEntry."""
        position = None
        if row.get('latitude') and row.get('longitude'):
            position = Position(row['latitude'], row['longitude'])

        navigation = NavigationData(
            course_over_ground=row.get('course_over_ground'),
            speed_over_water=row.get('speed_over_water'),
            speed_over_ground=row.get('speed_over_ground'),
            heading_true=row.get('heading_true'),
            heading_magnetic=row.get('heading_magnetic'),
            depth=row.get('depth'),
        )

        weather = WeatherData(
            wind_speed_apparent=row.get('wind_speed_apparent'),
            wind_direction_apparent=row.get('wind_direction_apparent'),
            wind_speed_true=row.get('wind_speed_true'),
            wind_direction_true=row.get('wind_direction_true'),
            barometric_pressure=row.get('barometric_pressure'),
            air_temperature=row.get('air_temperature'),
            water_temperature=row.get('water_temperature'),
            sea_state=SeaState(row['sea_state']) if row.get('sea_state') else None,
            visibility=Visibility(row['visibility']) if row.get('visibility') else None,
            description=row.get('weather_description'),
        )

        vessel = VesselState(
            engine_hours=row.get('engine_hours'),
            engine_rpm=row.get('engine_rpm'),
            fuel_level=row.get('fuel_level'),
            water_level=row.get('water_level'),
            battery_voltage=row.get('battery_voltage'),
        )

        crew_on_watch = []
        if row.get('crew_on_watch'):
            try:
                crew_on_watch = json.loads(row['crew_on_watch'])
            except json.JSONDecodeError:
                pass

        timestamp = row.get('timestamp')
        if isinstance(timestamp, str):
            timestamp = datetime.fromisoformat(timestamp)

        return LogEntry(
            id=row.get('id'),
            timestamp=timestamp,
            entry_type=EntryType(row.get('entry_type', 'auto')),
            position=position,
            navigation=navigation,
            weather=weather,
            vessel=vessel,
            watch_captain=row.get('watch_captain'),
            crew_on_watch=crew_on_watch,
            notes=row.get('notes'),
            passage_id=row.get('passage_id'),
        )

    # =========================================================================
    # Manual Notes and Observations
    # =========================================================================

    def add_observation(self, observation: Observation) -> int:
        """Add a manual observation."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """INSERT INTO log_observations
                   (log_entry_id, timestamp, category, observation, recorded_by)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    observation.log_entry_id,
                    observation.timestamp.isoformat(),
                    observation.category.value if isinstance(observation.category, ObservationCategory) else observation.category,
                    observation.observation,
                    observation.recorded_by,
                )
            )
            obs_id = cursor.lastrowid
            conn.commit()

        return obs_id

    def get_observations(
        self,
        log_entry_id: Optional[int] = None,
        category: Optional[ObservationCategory] = None,
        limit: int = 100
    ) -> List[Observation]:
        """Get observations with optional filters."""
        query = "SELECT * FROM log_observations WHERE 1=1"
        params = []

        if log_entry_id:
            query += " AND log_entry_id = ?"
            params.append(log_entry_id)
        if category:
            query += " AND category = ?"
            params.append(category.value)

        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        with self._get_connection() as conn:
            rows = conn.execute(query, params).fetchall()

        return [
            Observation(
                id=row['id'],
                log_entry_id=row['log_entry_id'],
                timestamp=datetime.fromisoformat(row['timestamp']) if row['timestamp'] else None,
                category=ObservationCategory(row['category']),
                observation=row['observation'],
                recorded_by=row['recorded_by'],
            )
            for row in rows
        ]

    def add_note(
        self,
        note: str,
        category: ObservationCategory = ObservationCategory.OTHER,
        recorded_by: Optional[str] = None,
        create_entry: bool = True
    ) -> int:
        """
        Convenience method to add a quick note.

        Args:
            note: The note text
            category: Category for the observation
            recorded_by: Who recorded the note
            create_entry: If True, create a new manual log entry

        Returns:
            ID of created observation
        """
        log_entry_id = None

        if create_entry:
            # Create a manual log entry first
            entry = LogEntry(
                entry_type=EntryType.MANUAL,
                notes=note,
                passage_id=self._current_passage_id,
                watch_captain=self._current_watch.get('captain'),
                crew_on_watch=self._current_watch.get('crew', []),
            )

            # Try to get current position from Signal K
            if self.signalk_client:
                try:
                    position_data = self._get_current_position()
                    if position_data:
                        entry.position = Position(**position_data)
                except Exception as e:
                    logger.warning(f"Could not get position: {e}")

            log_entry_id = self.create_entry(entry)

        observation = Observation(
            log_entry_id=log_entry_id,
            category=category,
            observation=note,
            recorded_by=recorded_by,
        )

        return self.add_observation(observation)

    # =========================================================================
    # Crew Watch Logging
    # =========================================================================

    def set_watch(
        self,
        captain: str,
        crew: Optional[List[str]] = None,
        notes: Optional[str] = None
    ):
        """
        Set the current watch.

        Args:
            captain: Name of watch captain
            crew: List of crew on watch
            notes: Optional notes about watch change
        """
        self._current_watch = {
            'captain': captain,
            'crew': crew or [],
            'start_time': datetime.utcnow(),
        }

        # Log the watch change
        entry = LogEntry(
            entry_type=EntryType.MANUAL,
            watch_captain=captain,
            crew_on_watch=crew or [],
            notes=notes or f"Watch change: {captain} took the watch",
            passage_id=self._current_passage_id,
        )

        if self.signalk_client:
            try:
                self._populate_entry_from_signalk(entry)
            except Exception as e:
                logger.warning(f"Could not populate from Signal K: {e}")

        self.create_entry(entry)

        logger.info(f"Watch set: {captain} with crew {crew}")

    def get_current_watch(self) -> Dict[str, Any]:
        """Get current watch information."""
        return self._current_watch.copy()

    # =========================================================================
    # Fuel/Water Consumption Tracking
    # =========================================================================

    def record_consumption(self, record: ConsumptionRecord) -> int:
        """Record fuel/water consumption or fill."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """INSERT INTO consumption_records
                   (timestamp, resource_type, transaction_type, quantity, unit,
                    tank_name, level_before, level_after, cost, currency,
                    location, log_entry_id, passage_id, notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    record.timestamp.isoformat(),
                    record.resource_type,
                    record.transaction_type,
                    record.quantity,
                    record.unit,
                    record.tank_name,
                    record.level_before,
                    record.level_after,
                    record.cost,
                    record.currency,
                    record.location,
                    record.log_entry_id,
                    record.passage_id or self._current_passage_id,
                    record.notes,
                )
            )
            record_id = cursor.lastrowid
            conn.commit()

        logger.info(f"Recorded {record.resource_type} {record.transaction_type}: {record.quantity} {record.unit}")
        return record_id

    def record_fuel_fill(
        self,
        quantity: float,
        cost: Optional[float] = None,
        currency: str = "USD",
        location: Optional[str] = None,
        notes: Optional[str] = None
    ) -> int:
        """Convenience method to record a fuel fill."""
        record = ConsumptionRecord(
            resource_type="fuel",
            transaction_type="fill",
            quantity=quantity,
            cost=cost,
            currency=currency,
            location=location,
            notes=notes,
        )
        return self.record_consumption(record)

    def record_water_fill(
        self,
        quantity: float,
        cost: Optional[float] = None,
        currency: str = "USD",
        location: Optional[str] = None,
        notes: Optional[str] = None
    ) -> int:
        """Convenience method to record a water fill."""
        record = ConsumptionRecord(
            resource_type="water",
            transaction_type="fill",
            quantity=quantity,
            cost=cost,
            currency=currency,
            location=location,
            notes=notes,
        )
        return self.record_consumption(record)

    def get_consumption_summary(
        self,
        resource_type: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        passage_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """Get consumption summary."""
        query = """
            SELECT resource_type,
                   SUM(CASE WHEN transaction_type = 'fill' THEN quantity ELSE 0 END) as total_added,
                   SUM(CASE WHEN transaction_type = 'consumption' THEN quantity ELSE 0 END) as total_consumed,
                   SUM(CASE WHEN transaction_type = 'fill' THEN cost ELSE 0 END) as total_cost,
                   COUNT(*) as record_count
            FROM consumption_records
            WHERE 1=1
        """
        params = []

        if resource_type:
            query += " AND resource_type = ?"
            params.append(resource_type)
        if start_time:
            query += " AND timestamp >= ?"
            params.append(start_time.isoformat())
        if end_time:
            query += " AND timestamp <= ?"
            params.append(end_time.isoformat())
        if passage_id:
            query += " AND passage_id = ?"
            params.append(passage_id)

        query += " GROUP BY resource_type"

        with self._get_connection() as conn:
            rows = conn.execute(query, params).fetchall()

        return {
            row['resource_type']: {
                'total_added': row['total_added'] or 0,
                'total_consumed': row['total_consumed'] or 0,
                'total_cost': row['total_cost'] or 0,
                'record_count': row['record_count'],
            }
            for row in rows
        }

    # =========================================================================
    # Port Entry/Exit
    # =========================================================================

    def record_port_entry(self, port_entry: PortEntry) -> int:
        """Record port arrival or departure."""
        # Create a port-type log entry
        entry = LogEntry(
            entry_type=EntryType.PORT,
            notes=f"Port {port_entry.entry_type}: {port_entry.port_name}, {port_entry.country or ''}",
            passage_id=self._current_passage_id,
        )

        if port_entry.latitude and port_entry.longitude:
            entry.position = Position(port_entry.latitude, port_entry.longitude)

        log_entry_id = self.create_entry(entry)
        port_entry.log_entry_id = log_entry_id

        with self._get_connection() as conn:
            cursor = conn.execute(
                """INSERT INTO port_entries
                   (log_entry_id, port_name, country, port_code, entry_type,
                    timestamp, latitude, longitude, berth_location,
                    customs_cleared, immigration_cleared, health_cleared,
                    port_authority_cleared, clearance_number, clearance_date,
                    documents_required, documents_submitted, port_fees, currency, notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    port_entry.log_entry_id,
                    port_entry.port_name,
                    port_entry.country,
                    port_entry.port_code,
                    port_entry.entry_type,
                    port_entry.timestamp.isoformat(),
                    port_entry.latitude,
                    port_entry.longitude,
                    port_entry.berth_location,
                    port_entry.customs_cleared,
                    port_entry.immigration_cleared,
                    port_entry.health_cleared,
                    port_entry.port_authority_cleared,
                    port_entry.clearance_number,
                    port_entry.clearance_date.isoformat() if port_entry.clearance_date else None,
                    json.dumps(port_entry.documents_required),
                    json.dumps(port_entry.documents_submitted),
                    port_entry.port_fees,
                    port_entry.currency,
                    port_entry.notes,
                )
            )
            port_id = cursor.lastrowid
            conn.commit()

        logger.info(f"Recorded port {port_entry.entry_type}: {port_entry.port_name}")
        return port_id

    def get_port_entries(
        self,
        port_name: Optional[str] = None,
        entry_type: Optional[str] = None,
        limit: int = 50
    ) -> List[PortEntry]:
        """Get port entries with optional filters."""
        query = "SELECT * FROM port_entries WHERE 1=1"
        params = []

        if port_name:
            query += " AND port_name LIKE ?"
            params.append(f"%{port_name}%")
        if entry_type:
            query += " AND entry_type = ?"
            params.append(entry_type)

        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        with self._get_connection() as conn:
            rows = conn.execute(query, params).fetchall()

        return [self._row_to_port_entry(dict(row)) for row in rows]

    def _row_to_port_entry(self, row: Dict[str, Any]) -> PortEntry:
        """Convert database row to PortEntry."""
        return PortEntry(
            id=row.get('id'),
            log_entry_id=row.get('log_entry_id'),
            port_name=row.get('port_name', ''),
            country=row.get('country'),
            port_code=row.get('port_code'),
            entry_type=row.get('entry_type', 'arrival'),
            timestamp=datetime.fromisoformat(row['timestamp']) if row.get('timestamp') else datetime.utcnow(),
            latitude=row.get('latitude'),
            longitude=row.get('longitude'),
            berth_location=row.get('berth_location'),
            customs_cleared=bool(row.get('customs_cleared')),
            immigration_cleared=bool(row.get('immigration_cleared')),
            health_cleared=bool(row.get('health_cleared')),
            port_authority_cleared=bool(row.get('port_authority_cleared')),
            clearance_number=row.get('clearance_number'),
            clearance_date=datetime.fromisoformat(row['clearance_date']) if row.get('clearance_date') else None,
            documents_required=json.loads(row['documents_required']) if row.get('documents_required') else [],
            documents_submitted=json.loads(row['documents_submitted']) if row.get('documents_submitted') else [],
            port_fees=row.get('port_fees'),
            currency=row.get('currency', 'USD'),
            notes=row.get('notes'),
        )

    # =========================================================================
    # Photo Attachments
    # =========================================================================

    def add_photo(self, photo: LogPhoto) -> int:
        """Add photo to log entry."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """INSERT INTO log_photos
                   (log_entry_id, timestamp, file_path, thumbnail_path,
                    latitude, longitude, caption, recorded_by)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    photo.log_entry_id,
                    photo.timestamp.isoformat(),
                    photo.file_path,
                    photo.thumbnail_path,
                    photo.latitude,
                    photo.longitude,
                    photo.caption,
                    photo.recorded_by,
                )
            )
            photo_id = cursor.lastrowid
            conn.commit()

        return photo_id

    def get_photos(
        self,
        log_entry_id: Optional[int] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = 100
    ) -> List[LogPhoto]:
        """Get photos with optional filters."""
        query = "SELECT * FROM log_photos WHERE 1=1"
        params = []

        if log_entry_id:
            query += " AND log_entry_id = ?"
            params.append(log_entry_id)
        if start_time:
            query += " AND timestamp >= ?"
            params.append(start_time.isoformat())
        if end_time:
            query += " AND timestamp <= ?"
            params.append(end_time.isoformat())

        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        with self._get_connection() as conn:
            rows = conn.execute(query, params).fetchall()

        return [
            LogPhoto(
                id=row['id'],
                log_entry_id=row['log_entry_id'],
                timestamp=datetime.fromisoformat(row['timestamp']) if row['timestamp'] else None,
                file_path=row['file_path'],
                thumbnail_path=row['thumbnail_path'],
                latitude=row['latitude'],
                longitude=row['longitude'],
                caption=row['caption'],
                recorded_by=row['recorded_by'],
            )
            for row in rows
        ]

    # =========================================================================
    # Automatic Logging
    # =========================================================================

    def start_auto_logging(self, interval_seconds: int = 3600):
        """
        Start automatic hourly logging.

        Args:
            interval_seconds: Interval between automatic entries (default 1 hour)
        """
        if self._auto_log_running:
            logger.warning("Auto logging already running")
            return

        self._auto_log_interval = interval_seconds
        self._auto_log_running = True
        self._auto_log_thread = threading.Thread(
            target=self._auto_log_worker,
            daemon=True
        )
        self._auto_log_thread.start()
        logger.info(f"Started auto logging every {interval_seconds} seconds")

    def stop_auto_logging(self):
        """Stop automatic logging."""
        self._auto_log_running = False
        if self._auto_log_thread:
            self._auto_log_thread.join(timeout=5)
        logger.info("Stopped auto logging")

    def _auto_log_worker(self):
        """Worker thread for automatic logging."""
        while self._auto_log_running:
            try:
                self._create_auto_entry()
            except Exception as e:
                logger.error(f"Error creating auto log entry: {e}")

            # Sleep in small increments to allow quick shutdown
            for _ in range(self._auto_log_interval):
                if not self._auto_log_running:
                    break
                time.sleep(1)

    def _create_auto_entry(self):
        """Create an automatic log entry from current data."""
        entry = LogEntry(
            entry_type=EntryType.AUTO,
            passage_id=self._current_passage_id,
            watch_captain=self._current_watch.get('captain'),
            crew_on_watch=self._current_watch.get('crew', []),
        )

        if self.signalk_client:
            self._populate_entry_from_signalk(entry)

        self.create_entry(entry)
        logger.debug("Created automatic log entry")

    def _populate_entry_from_signalk(self, entry: LogEntry):
        """Populate entry with data from Signal K."""
        # This would be implemented based on your Signal K client
        # Example paths:
        # navigation.position.value -> latitude, longitude
        # navigation.courseOverGroundTrue.value -> course
        # navigation.speedOverGround.value -> speed
        # environment.wind.speedApparent.value -> wind speed
        # etc.
        pass

    def _get_current_position(self) -> Optional[Dict[str, float]]:
        """Get current position from Signal K."""
        # Implementation depends on Signal K client
        return None

    # =========================================================================
    # PDF Export
    # =========================================================================

    def export_to_pdf(
        self,
        output_path: Union[str, Path],
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        passage_id: Optional[int] = None,
        include_photos: bool = False
    ) -> Path:
        """
        Export log entries to PDF for officials.

        Args:
            output_path: Path for output PDF
            start_time: Start of period to export
            end_time: End of period to export
            passage_id: Specific passage to export
            include_photos: Whether to include photos

        Returns:
            Path to generated PDF
        """
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4, landscape
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import mm
            from reportlab.platypus import (
                SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
                PageBreak, Image
            )
        except ImportError:
            raise ImportError("reportlab is required for PDF export. Install with: pip install reportlab")

        output_path = Path(output_path)

        # Get entries
        entries = self.get_entries(
            start_time=start_time,
            end_time=end_time,
            passage_id=passage_id,
            limit=10000
        )

        # Create document
        doc = SimpleDocTemplate(
            str(output_path),
            pagesize=landscape(A4),
            rightMargin=15*mm,
            leftMargin=15*mm,
            topMargin=15*mm,
            bottomMargin=15*mm
        )

        # Styles
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'Title',
            parent=styles['Heading1'],
            fontSize=16,
            spaceAfter=10*mm
        )

        # Build content
        story = []

        # Title
        title = "Ship's Log"
        if start_time and end_time:
            title += f" - {start_time.strftime('%Y-%m-%d')} to {end_time.strftime('%Y-%m-%d')}"
        story.append(Paragraph(title, title_style))
        story.append(Spacer(1, 5*mm))

        # Table header
        headers = ['Date/Time', 'Position', 'Course', 'Speed', 'Wind', 'Weather', 'Watch', 'Notes']

        # Table data
        data = [headers]
        for entry in entries:
            position = ""
            if entry.position:
                lat, lon = entry.position.to_dms()
                position = f"{lat}\n{lon}"

            course = ""
            if entry.navigation.course_over_ground:
                course = f"{entry.navigation.course_over_ground:.0f}\u00b0"

            speed = ""
            if entry.navigation.speed_over_ground:
                speed = f"{entry.navigation.speed_over_ground:.1f} kts"

            wind = ""
            if entry.weather.wind_speed_true:
                wind = f"{entry.weather.wind_speed_true:.0f} kts"
                if entry.weather.wind_direction_true:
                    wind += f" @ {entry.weather.wind_direction_true:.0f}\u00b0"

            weather = ""
            if entry.weather.sea_state:
                weather = entry.weather.sea_state.value
            if entry.weather.visibility:
                weather += f", {entry.weather.visibility.value}"

            watch = entry.watch_captain or ""

            data.append([
                entry.timestamp.strftime('%Y-%m-%d\n%H:%M UTC') if entry.timestamp else '',
                position,
                course,
                speed,
                wind,
                weather,
                watch,
                entry.notes or '',
            ])

        # Create table
        col_widths = [35*mm, 35*mm, 20*mm, 20*mm, 30*mm, 30*mm, 25*mm, 60*mm]
        table = Table(data, colWidths=col_widths, repeatRows=1)
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.Color(0.95, 0.95, 0.95)]),
        ]))

        story.append(table)

        # Build PDF
        doc.build(story)

        logger.info(f"Exported log to PDF: {output_path}")
        return output_path

    # =========================================================================
    # Passage Management
    # =========================================================================

    def set_current_passage(self, passage_id: Optional[int]):
        """Set the current passage for automatic logging."""
        self._current_passage_id = passage_id
        logger.info(f"Set current passage to: {passage_id}")

    def get_current_passage_id(self) -> Optional[int]:
        """Get the current passage ID."""
        return self._current_passage_id

    # =========================================================================
    # Daily Summary
    # =========================================================================

    def get_daily_summary(self, date: Optional[datetime] = None) -> Dict[str, Any]:
        """Get summary for a specific day."""
        if date is None:
            date = datetime.utcnow()

        date_str = date.strftime('%Y-%m-%d')

        with self._get_connection() as conn:
            row = conn.execute(
                """SELECT * FROM v_daily_summary WHERE date = ?""",
                (date_str,)
            ).fetchone()

        if not row:
            return {
                'date': date_str,
                'entry_count': 0,
                'avg_speed': None,
                'max_speed': None,
                'avg_wind': None,
                'max_wind': None,
            }

        return dict(row)
