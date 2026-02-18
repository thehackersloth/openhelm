"""
Noonsite.com Integration

Offline-first integration with Noonsite cruising information.
Caches country profiles, port guides, and cruiser reports for offline use.
"""

import json
import logging
import sqlite3
import hashlib
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from contextlib import contextmanager
import urllib.request
import urllib.error

logger = logging.getLogger(__name__)


class FormalityStatus(Enum):
    """Entry formality status."""
    OPEN = "open"
    RESTRICTED = "restricted"
    CLOSED = "closed"
    UNKNOWN = "unknown"


class WeatherSeason(Enum):
    """Weather/cruising season."""
    HURRICANE = "hurricane"
    CYCLONE = "cyclone"
    MONSOON = "monsoon"
    TRADE_WINDS = "trade_winds"
    DRY = "dry"
    WET = "wet"
    WINTER = "winter"
    SUMMER = "summer"


@dataclass
class EntryFormality:
    """Entry formality requirements for a country."""
    visa_required: bool = False
    visa_on_arrival: bool = False
    visa_duration_days: Optional[int] = None
    visa_cost: Optional[float] = None
    visa_currency: str = "USD"
    visa_notes: str = ""

    cruising_permit_required: bool = False
    cruising_permit_cost: Optional[float] = None
    cruising_permit_duration: str = ""
    cruising_permit_notes: str = ""

    customs_hours: str = ""
    customs_overtime: bool = False
    customs_overtime_fee: Optional[float] = None
    customs_notes: str = ""

    immigration_hours: str = ""
    immigration_notes: str = ""

    health_declaration: bool = False
    quarantine_required: bool = False
    quarantine_notes: str = ""

    pets_allowed: bool = True
    pets_quarantine_days: Optional[int] = None
    pets_notes: str = ""

    weapons_declaration: bool = True
    weapons_held: bool = True
    weapons_notes: str = ""

    port_of_entry: List[str] = field(default_factory=list)
    check_in_process: str = ""
    check_out_process: str = ""

    documents_required: List[str] = field(default_factory=list)
    fees_summary: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "visa_required": self.visa_required,
            "visa_on_arrival": self.visa_on_arrival,
            "visa_duration_days": self.visa_duration_days,
            "visa_cost": self.visa_cost,
            "visa_currency": self.visa_currency,
            "visa_notes": self.visa_notes,
            "cruising_permit_required": self.cruising_permit_required,
            "cruising_permit_cost": self.cruising_permit_cost,
            "cruising_permit_duration": self.cruising_permit_duration,
            "cruising_permit_notes": self.cruising_permit_notes,
            "customs_hours": self.customs_hours,
            "customs_overtime": self.customs_overtime,
            "customs_overtime_fee": self.customs_overtime_fee,
            "customs_notes": self.customs_notes,
            "immigration_hours": self.immigration_hours,
            "immigration_notes": self.immigration_notes,
            "health_declaration": self.health_declaration,
            "quarantine_required": self.quarantine_required,
            "quarantine_notes": self.quarantine_notes,
            "pets_allowed": self.pets_allowed,
            "pets_quarantine_days": self.pets_quarantine_days,
            "pets_notes": self.pets_notes,
            "weapons_declaration": self.weapons_declaration,
            "weapons_held": self.weapons_held,
            "weapons_notes": self.weapons_notes,
            "port_of_entry": self.port_of_entry,
            "check_in_process": self.check_in_process,
            "check_out_process": self.check_out_process,
            "documents_required": self.documents_required,
            "fees_summary": self.fees_summary,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EntryFormality":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class WeatherWindow:
    """Weather window information for a region."""
    name: str
    start_month: int  # 1-12
    end_month: int
    season_type: WeatherSeason
    description: str = ""
    recommended: bool = True
    wind_direction: str = ""
    wind_strength: str = ""
    sea_state: str = ""
    precipitation: str = ""
    temperature_range: str = ""
    special_considerations: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "start_month": self.start_month,
            "end_month": self.end_month,
            "season_type": self.season_type.value,
            "description": self.description,
            "recommended": self.recommended,
            "wind_direction": self.wind_direction,
            "wind_strength": self.wind_strength,
            "sea_state": self.sea_state,
            "precipitation": self.precipitation,
            "temperature_range": self.temperature_range,
            "special_considerations": self.special_considerations,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "WeatherWindow":
        data = data.copy()
        data["season_type"] = WeatherSeason(data["season_type"])
        return cls(**data)


@dataclass
class CountryProfile:
    """Complete country profile for cruisers."""
    id: str
    name: str
    iso_code: str  # ISO 3166-1 alpha-2
    region: str  # Caribbean, Pacific, Mediterranean, etc.

    # Overview
    capital: str = ""
    language: str = ""
    currency: str = ""
    time_zone: str = ""
    flag_emoji: str = ""
    overview: str = ""

    # Formalities
    formalities: EntryFormality = field(default_factory=EntryFormality)
    status: FormalityStatus = FormalityStatus.OPEN
    status_notes: str = ""
    last_status_update: Optional[datetime] = None

    # Weather
    weather_windows: List[WeatherWindow] = field(default_factory=list)
    hurricane_season: str = ""
    best_time_to_visit: str = ""
    climate_notes: str = ""

    # Practical
    emergency_numbers: Dict[str, str] = field(default_factory=dict)
    embassy_info: str = ""
    medical_notes: str = ""
    security_notes: str = ""
    connectivity: str = ""  # Internet, phone coverage
    provisioning: str = ""
    fuel_availability: str = ""

    # Cruising areas
    popular_destinations: List[str] = field(default_factory=list)
    cruising_notes: str = ""
    recommended_guides: List[str] = field(default_factory=list)

    # Links
    noonsite_url: str = ""
    official_tourism_url: str = ""
    official_customs_url: str = ""

    # Metadata
    cached_at: datetime = field(default_factory=datetime.utcnow)
    cache_expires: Optional[datetime] = None
    source: str = "noonsite"
    verified: bool = False
    notes: str = ""

    def is_cache_valid(self, max_age_days: int = 30) -> bool:
        """Check if cached data is still valid."""
        if self.cache_expires:
            return datetime.utcnow() < self.cache_expires
        return (datetime.utcnow() - self.cached_at).days < max_age_days

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "iso_code": self.iso_code,
            "region": self.region,
            "capital": self.capital,
            "language": self.language,
            "currency": self.currency,
            "time_zone": self.time_zone,
            "flag_emoji": self.flag_emoji,
            "overview": self.overview,
            "formalities": self.formalities.to_dict(),
            "status": self.status.value,
            "status_notes": self.status_notes,
            "last_status_update": self.last_status_update.isoformat() if self.last_status_update else None,
            "weather_windows": [w.to_dict() for w in self.weather_windows],
            "hurricane_season": self.hurricane_season,
            "best_time_to_visit": self.best_time_to_visit,
            "climate_notes": self.climate_notes,
            "emergency_numbers": self.emergency_numbers,
            "embassy_info": self.embassy_info,
            "medical_notes": self.medical_notes,
            "security_notes": self.security_notes,
            "connectivity": self.connectivity,
            "provisioning": self.provisioning,
            "fuel_availability": self.fuel_availability,
            "popular_destinations": self.popular_destinations,
            "cruising_notes": self.cruising_notes,
            "recommended_guides": self.recommended_guides,
            "noonsite_url": self.noonsite_url,
            "official_tourism_url": self.official_tourism_url,
            "official_customs_url": self.official_customs_url,
            "cached_at": self.cached_at.isoformat(),
            "cache_expires": self.cache_expires.isoformat() if self.cache_expires else None,
            "source": self.source,
            "verified": self.verified,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CountryProfile":
        data = data.copy()
        data["formalities"] = EntryFormality.from_dict(data.get("formalities", {}))
        data["status"] = FormalityStatus(data.get("status", "unknown"))
        data["weather_windows"] = [WeatherWindow.from_dict(w) for w in data.get("weather_windows", [])]

        for dt_field in ["last_status_update", "cached_at", "cache_expires"]:
            if data.get(dt_field):
                data[dt_field] = datetime.fromisoformat(data[dt_field])

        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class PortGuide:
    """Port/harbor guide from Noonsite."""
    id: str
    name: str
    country_id: str
    country_name: str

    # Location
    latitude: float
    longitude: float
    region: str = ""

    # Overview
    description: str = ""
    port_type: str = ""  # Commercial, Marina, Anchorage, etc.

    # Approach
    approach_info: str = ""
    hazards: str = ""
    vhf_channel: Optional[int] = None

    # Facilities
    facilities: List[str] = field(default_factory=list)
    services: List[str] = field(default_factory=list)

    # Formalities
    check_in_location: str = ""
    check_in_notes: str = ""
    fees: str = ""

    # Practical
    anchorage_info: str = ""
    marina_info: str = ""
    dinghy_landing: str = ""
    provisioning: str = ""
    fuel: str = ""
    water: str = ""
    wifi: str = ""

    # Contacts
    contacts: Dict[str, str] = field(default_factory=dict)

    # Links
    noonsite_url: str = ""

    # Metadata
    cached_at: datetime = field(default_factory=datetime.utcnow)
    source: str = "noonsite"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "country_id": self.country_id,
            "country_name": self.country_name,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "region": self.region,
            "description": self.description,
            "port_type": self.port_type,
            "approach_info": self.approach_info,
            "hazards": self.hazards,
            "vhf_channel": self.vhf_channel,
            "facilities": self.facilities,
            "services": self.services,
            "check_in_location": self.check_in_location,
            "check_in_notes": self.check_in_notes,
            "fees": self.fees,
            "anchorage_info": self.anchorage_info,
            "marina_info": self.marina_info,
            "dinghy_landing": self.dinghy_landing,
            "provisioning": self.provisioning,
            "fuel": self.fuel,
            "water": self.water,
            "wifi": self.wifi,
            "contacts": self.contacts,
            "noonsite_url": self.noonsite_url,
            "cached_at": self.cached_at.isoformat(),
            "source": self.source,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PortGuide":
        data = data.copy()
        if data.get("cached_at"):
            data["cached_at"] = datetime.fromisoformat(data["cached_at"])
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class CruiserReport:
    """Cruiser report from Noonsite community."""
    id: str
    port_id: str
    port_name: str
    country_id: str

    # Report content
    title: str
    content: str
    author: str
    vessel_name: str = ""
    vessel_type: str = ""

    # Visit info
    visit_date: Optional[datetime] = None
    visit_duration: str = ""

    # Ratings
    overall_rating: Optional[int] = None  # 1-5

    # Topics covered
    topics: List[str] = field(default_factory=list)  # formalities, anchorage, services, etc.

    # Metadata
    published_at: datetime = field(default_factory=datetime.utcnow)
    noonsite_url: str = ""
    cached_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "port_id": self.port_id,
            "port_name": self.port_name,
            "country_id": self.country_id,
            "title": self.title,
            "content": self.content,
            "author": self.author,
            "vessel_name": self.vessel_name,
            "vessel_type": self.vessel_type,
            "visit_date": self.visit_date.isoformat() if self.visit_date else None,
            "visit_duration": self.visit_duration,
            "overall_rating": self.overall_rating,
            "topics": self.topics,
            "published_at": self.published_at.isoformat(),
            "noonsite_url": self.noonsite_url,
            "cached_at": self.cached_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CruiserReport":
        data = data.copy()
        for dt_field in ["visit_date", "published_at", "cached_at"]:
            if data.get(dt_field):
                data[dt_field] = datetime.fromisoformat(data[dt_field])
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


class NoonsiteClient:
    """
    Noonsite.com integration client.

    Provides offline-first access to country profiles, port guides, and cruiser reports.
    Syncs with Noonsite when online, works completely offline with cached data.
    """

    BASE_URL = "https://www.noonsite.com"

    def __init__(self, db_path: Optional[Union[str, Path]] = None):
        """
        Initialize Noonsite client.

        Args:
            db_path: Path to SQLite database. Defaults to ~/.openhelm/noonsite.db
        """
        if db_path is None:
            db_path = Path.home() / ".openhelm" / "noonsite.db"

        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self._init_db()
        self._online = None  # Unknown until checked
        logger.info(f"Noonsite client initialized with database at {self.db_path}")

    @contextmanager
    def _get_connection(self):
        """Get database connection with context manager."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self):
        """Initialize database schema."""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Countries table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS countries (
                    id TEXT PRIMARY KEY,
                    iso_code TEXT UNIQUE NOT NULL,
                    name TEXT NOT NULL,
                    region TEXT,
                    data JSON NOT NULL,
                    cached_at TEXT NOT NULL,
                    cache_expires TEXT
                )
            """)

            # Ports table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS ports (
                    id TEXT PRIMARY KEY,
                    country_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL,
                    data JSON NOT NULL,
                    cached_at TEXT NOT NULL,
                    FOREIGN KEY (country_id) REFERENCES countries(id)
                )
            """)

            # Cruiser reports table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS cruiser_reports (
                    id TEXT PRIMARY KEY,
                    port_id TEXT NOT NULL,
                    country_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    author TEXT,
                    data JSON NOT NULL,
                    published_at TEXT,
                    cached_at TEXT NOT NULL,
                    FOREIGN KEY (port_id) REFERENCES ports(id),
                    FOREIGN KEY (country_id) REFERENCES countries(id)
                )
            """)

            # Planned/visited areas for selective caching
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS cache_areas (
                    country_id TEXT PRIMARY KEY,
                    priority INTEGER DEFAULT 1,
                    last_synced TEXT,
                    auto_sync BOOLEAN DEFAULT 1,
                    FOREIGN KEY (country_id) REFERENCES countries(id)
                )
            """)

            # Sync log
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS sync_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sync_type TEXT NOT NULL,
                    country_id TEXT,
                    items_synced INTEGER DEFAULT 0,
                    success BOOLEAN,
                    error_message TEXT,
                    synced_at TEXT NOT NULL
                )
            """)

            # Indexes
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_ports_country
                ON ports(country_id)
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_ports_coords
                ON ports(latitude, longitude)
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_reports_port
                ON cruiser_reports(port_id)
            """)

    @property
    def is_online(self) -> bool:
        """Check if we have internet connectivity."""
        if self._online is None:
            self._online = self._check_connectivity()
        return self._online

    def _check_connectivity(self, timeout: float = 5.0) -> bool:
        """Check connectivity to Noonsite."""
        try:
            req = urllib.request.Request(
                f"{self.BASE_URL}",
                method="HEAD",
                headers={"User-Agent": "OpenHelm/1.0"}
            )
            urllib.request.urlopen(req, timeout=timeout)
            return True
        except (urllib.error.URLError, OSError):
            return False

    def refresh_connectivity(self) -> bool:
        """Force refresh connectivity status."""
        self._online = self._check_connectivity()
        return self._online

    # ==================== Country Operations ====================

    def get_country(
        self,
        country_id: Optional[str] = None,
        iso_code: Optional[str] = None,
        force_refresh: bool = False,
    ) -> Optional[CountryProfile]:
        """
        Get country profile by ID or ISO code.

        Returns cached data if available and valid, fetches from Noonsite if online.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()

            if iso_code:
                cursor.execute(
                    "SELECT data FROM countries WHERE iso_code = ?",
                    (iso_code.upper(),)
                )
            elif country_id:
                cursor.execute(
                    "SELECT data FROM countries WHERE id = ?",
                    (country_id,)
                )
            else:
                return None

            row = cursor.fetchone()

            if row:
                profile = CountryProfile.from_dict(json.loads(row["data"]))

                # Check if cache is valid
                if not force_refresh and profile.is_cache_valid():
                    return profile

                # Try to refresh if online
                if self.is_online and force_refresh:
                    refreshed = self._fetch_country_from_noonsite(
                        country_id or profile.id
                    )
                    if refreshed:
                        return refreshed

                return profile

            # Not in cache, try to fetch if online
            if self.is_online:
                return self._fetch_country_from_noonsite(country_id or iso_code)

        return None

    def _fetch_country_from_noonsite(self, identifier: str) -> Optional[CountryProfile]:
        """
        Fetch country data from Noonsite API.

        Note: This is a placeholder - actual implementation would depend on
        Noonsite's API structure or web scraping approach.
        """
        logger.info(f"Fetching country data from Noonsite: {identifier}")

        # Placeholder - in production this would fetch from Noonsite
        # and parse the response into a CountryProfile

        return None

    def save_country(self, profile: CountryProfile) -> str:
        """Save or update a country profile."""
        profile.cached_at = datetime.utcnow()

        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                INSERT OR REPLACE INTO countries
                (id, iso_code, name, region, data, cached_at, cache_expires)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                profile.id,
                profile.iso_code,
                profile.name,
                profile.region,
                json.dumps(profile.to_dict()),
                profile.cached_at.isoformat(),
                profile.cache_expires.isoformat() if profile.cache_expires else None,
            ))

        logger.info(f"Saved country profile: {profile.name}")
        return profile.id

    def list_countries(
        self,
        region: Optional[str] = None,
        status: Optional[FormalityStatus] = None,
    ) -> List[CountryProfile]:
        """List all cached countries with optional filters."""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            if region:
                cursor.execute(
                    "SELECT data FROM countries WHERE region = ? ORDER BY name",
                    (region,)
                )
            else:
                cursor.execute("SELECT data FROM countries ORDER BY name")

            profiles = []
            for row in cursor.fetchall():
                profile = CountryProfile.from_dict(json.loads(row["data"]))
                if status and profile.status != status:
                    continue
                profiles.append(profile)

            return profiles

    def get_regions(self) -> List[str]:
        """Get list of all regions."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT DISTINCT region FROM countries WHERE region IS NOT NULL ORDER BY region"
            )
            return [row["region"] for row in cursor.fetchall()]

    # ==================== Port Operations ====================

    def get_port(self, port_id: str) -> Optional[PortGuide]:
        """Get port guide by ID."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT data FROM ports WHERE id = ?", (port_id,))
            row = cursor.fetchone()

            if row:
                return PortGuide.from_dict(json.loads(row["data"]))
        return None

    def save_port(self, port: PortGuide) -> str:
        """Save or update a port guide."""
        port.cached_at = datetime.utcnow()

        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                INSERT OR REPLACE INTO ports
                (id, country_id, name, latitude, longitude, data, cached_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                port.id,
                port.country_id,
                port.name,
                port.latitude,
                port.longitude,
                json.dumps(port.to_dict()),
                port.cached_at.isoformat(),
            ))

        logger.info(f"Saved port guide: {port.name}")
        return port.id

    def list_ports(
        self,
        country_id: Optional[str] = None,
        near_lat: Optional[float] = None,
        near_lon: Optional[float] = None,
        radius_nm: float = 50,
    ) -> List[PortGuide]:
        """List ports with optional filters."""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            if country_id:
                cursor.execute(
                    "SELECT data FROM ports WHERE country_id = ? ORDER BY name",
                    (country_id,)
                )
            elif near_lat is not None and near_lon is not None:
                lat_range = radius_nm / 60
                lon_range = radius_nm / (60 * abs(near_lat) if near_lat != 0 else 60)

                cursor.execute("""
                    SELECT data FROM ports
                    WHERE latitude BETWEEN ? AND ?
                    AND longitude BETWEEN ? AND ?
                    ORDER BY
                        (latitude - ?) * (latitude - ?) +
                        (longitude - ?) * (longitude - ?)
                """, (
                    near_lat - lat_range, near_lat + lat_range,
                    near_lon - lon_range, near_lon + lon_range,
                    near_lat, near_lat, near_lon, near_lon,
                ))
            else:
                cursor.execute("SELECT data FROM ports ORDER BY name")

            return [PortGuide.from_dict(json.loads(row["data"])) for row in cursor.fetchall()]

    # ==================== Cruiser Reports ====================

    def get_reports(
        self,
        port_id: Optional[str] = None,
        country_id: Optional[str] = None,
        limit: int = 50,
    ) -> List[CruiserReport]:
        """Get cruiser reports for a port or country."""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            if port_id:
                cursor.execute("""
                    SELECT data FROM cruiser_reports
                    WHERE port_id = ?
                    ORDER BY published_at DESC
                    LIMIT ?
                """, (port_id, limit))
            elif country_id:
                cursor.execute("""
                    SELECT data FROM cruiser_reports
                    WHERE country_id = ?
                    ORDER BY published_at DESC
                    LIMIT ?
                """, (country_id, limit))
            else:
                cursor.execute("""
                    SELECT data FROM cruiser_reports
                    ORDER BY published_at DESC
                    LIMIT ?
                """, (limit,))

            return [CruiserReport.from_dict(json.loads(row["data"])) for row in cursor.fetchall()]

    def save_report(self, report: CruiserReport) -> str:
        """Save a cruiser report."""
        report.cached_at = datetime.utcnow()

        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                INSERT OR REPLACE INTO cruiser_reports
                (id, port_id, country_id, title, author, data, published_at, cached_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                report.id,
                report.port_id,
                report.country_id,
                report.title,
                report.author,
                json.dumps(report.to_dict()),
                report.published_at.isoformat() if report.published_at else None,
                report.cached_at.isoformat(),
            ))

        return report.id

    # ==================== Cache Management ====================

    def add_planned_area(self, country_id: str, priority: int = 1) -> None:
        """Add a country to planned areas for automatic caching."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO cache_areas
                (country_id, priority, auto_sync)
                VALUES (?, ?, 1)
            """, (country_id, priority))

        logger.info(f"Added {country_id} to planned areas with priority {priority}")

    def get_planned_areas(self) -> List[Dict[str, Any]]:
        """Get all planned areas for caching."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT ca.country_id, ca.priority, ca.last_synced, c.name
                FROM cache_areas ca
                LEFT JOIN countries c ON ca.country_id = c.id
                WHERE ca.auto_sync = 1
                ORDER BY ca.priority DESC
            """)

            return [
                {
                    "country_id": row["country_id"],
                    "country_name": row["name"],
                    "priority": row["priority"],
                    "last_synced": row["last_synced"],
                }
                for row in cursor.fetchall()
            ]

    def sync_planned_areas(self) -> Dict[str, int]:
        """
        Sync all planned areas when online.

        Returns counts of synced items.
        """
        if not self.is_online:
            logger.warning("Cannot sync - offline")
            return {"countries": 0, "ports": 0, "reports": 0}

        counts = {"countries": 0, "ports": 0, "reports": 0}
        planned = self.get_planned_areas()

        for area in planned:
            try:
                # Sync country profile
                country = self.get_country(
                    country_id=area["country_id"],
                    force_refresh=True
                )
                if country:
                    counts["countries"] += 1

                # Sync ports for this country
                # (In production, this would fetch from Noonsite API)

                # Sync recent reports
                # (In production, this would fetch from Noonsite API)

                # Update last synced time
                with self._get_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute("""
                        UPDATE cache_areas
                        SET last_synced = ?
                        WHERE country_id = ?
                    """, (datetime.utcnow().isoformat(), area["country_id"]))

            except Exception as e:
                logger.error(f"Error syncing {area['country_id']}: {e}")
                self._log_sync("area", area["country_id"], 0, False, str(e))

        logger.info(f"Sync complete: {counts}")
        return counts

    def _log_sync(
        self,
        sync_type: str,
        country_id: Optional[str],
        items: int,
        success: bool,
        error: Optional[str] = None,
    ) -> None:
        """Log a sync operation."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO sync_log
                (sync_type, country_id, items_synced, success, error_message, synced_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                sync_type,
                country_id,
                items,
                success,
                error,
                datetime.utcnow().isoformat(),
            ))

    def get_sync_history(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Get recent sync history."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM sync_log
                ORDER BY synced_at DESC
                LIMIT ?
            """, (limit,))

            return [dict(row) for row in cursor.fetchall()]

    def get_cache_statistics(self) -> Dict[str, Any]:
        """Get cache statistics."""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            stats = {}

            cursor.execute("SELECT COUNT(*) as count FROM countries")
            stats["cached_countries"] = cursor.fetchone()["count"]

            cursor.execute("SELECT COUNT(*) as count FROM ports")
            stats["cached_ports"] = cursor.fetchone()["count"]

            cursor.execute("SELECT COUNT(*) as count FROM cruiser_reports")
            stats["cached_reports"] = cursor.fetchone()["count"]

            cursor.execute("SELECT COUNT(*) as count FROM cache_areas WHERE auto_sync = 1")
            stats["planned_areas"] = cursor.fetchone()["count"]

            cursor.execute("""
                SELECT synced_at FROM sync_log
                WHERE success = 1
                ORDER BY synced_at DESC
                LIMIT 1
            """)
            row = cursor.fetchone()
            stats["last_successful_sync"] = row["synced_at"] if row else None

            return stats

    # ==================== Import/Export ====================

    def export_cache(self, filepath: Union[str, Path]) -> None:
        """Export all cached data to JSON file."""
        data = {
            "countries": [],
            "ports": [],
            "reports": [],
            "exported_at": datetime.utcnow().isoformat(),
        }

        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("SELECT data FROM countries")
            data["countries"] = [json.loads(row["data"]) for row in cursor.fetchall()]

            cursor.execute("SELECT data FROM ports")
            data["ports"] = [json.loads(row["data"]) for row in cursor.fetchall()]

            cursor.execute("SELECT data FROM cruiser_reports")
            data["reports"] = [json.loads(row["data"]) for row in cursor.fetchall()]

        with open(filepath, "w") as f:
            json.dump(data, f, indent=2)

        logger.info(f"Exported Noonsite cache to {filepath}")

    def import_cache(self, filepath: Union[str, Path]) -> Dict[str, int]:
        """Import cached data from JSON file."""
        with open(filepath, "r") as f:
            data = json.load(f)

        counts = {"countries": 0, "ports": 0, "reports": 0}

        for country_data in data.get("countries", []):
            self.save_country(CountryProfile.from_dict(country_data))
            counts["countries"] += 1

        for port_data in data.get("ports", []):
            self.save_port(PortGuide.from_dict(port_data))
            counts["ports"] += 1

        for report_data in data.get("reports", []):
            self.save_report(CruiserReport.from_dict(report_data))
            counts["reports"] += 1

        logger.info(f"Imported Noonsite cache: {counts}")
        return counts
