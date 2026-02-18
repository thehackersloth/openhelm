"""
Cruising Information Database

Offline-first database for anchorages, marinas, hazards, reviews, and waypoints.
Stores all data locally in SQLite with optional sync capabilities.
"""

import json
import logging
import sqlite3
import hashlib
from datetime import datetime
from dataclasses import dataclass, field, asdict
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
from contextlib import contextmanager

logger = logging.getLogger(__name__)


class HoldingType(Enum):
    """Bottom holding characteristics."""
    SAND = "sand"
    MUD = "mud"
    CLAY = "clay"
    ROCK = "rock"
    CORAL = "coral"
    GRASS = "grass"
    GRAVEL = "gravel"
    SHELLS = "shells"
    MIXED = "mixed"
    UNKNOWN = "unknown"


class ProtectionRating(Enum):
    """Anchorage protection level."""
    ALL_WEATHER = "all_weather"
    EXCELLENT = "excellent"
    GOOD = "good"
    FAIR = "fair"
    POOR = "poor"
    EMERGENCY_ONLY = "emergency_only"


class FacilityType(Enum):
    """Marina/anchorage facility types."""
    FUEL = "fuel"
    WATER = "water"
    POWER = "power"
    WIFI = "wifi"
    LAUNDRY = "laundry"
    SHOWERS = "showers"
    RESTROOMS = "restrooms"
    PUMP_OUT = "pump_out"
    CHANDLERY = "chandlery"
    RESTAURANT = "restaurant"
    GROCERIES = "groceries"
    REPAIR = "repair"
    HAULOUT = "haulout"
    DINGHY_DOCK = "dinghy_dock"
    MOORINGS = "moorings"
    CUSTOMS = "customs"
    IMMIGRATION = "immigration"
    ATM = "atm"
    MEDICAL = "medical"
    TRASH = "trash"
    RECYCLING = "recycling"


class HazardType(Enum):
    """Navigation hazard types."""
    REEF = "reef"
    ROCK = "rock"
    SHOAL = "shoal"
    WRECK = "wreck"
    CURRENT = "current"
    WHIRLPOOL = "whirlpool"
    CABLE = "cable"
    PIPELINE = "pipeline"
    FISHING_GEAR = "fishing_gear"
    MILITARY = "military"
    RESTRICTED = "restricted"
    TRAFFIC = "traffic"
    PIRATES = "pirates"
    THIEVES = "thieves"
    OTHER = "other"


@dataclass
class Coordinates:
    """Geographic coordinates."""
    latitude: float
    longitude: float

    def to_dict(self) -> Dict[str, float]:
        return {"latitude": self.latitude, "longitude": self.longitude}

    @classmethod
    def from_dict(cls, data: Dict[str, float]) -> "Coordinates":
        return cls(latitude=data["latitude"], longitude=data["longitude"])

    def distance_to(self, other: "Coordinates") -> float:
        """Calculate distance in nautical miles using Haversine formula."""
        import math

        lat1, lon1 = math.radians(self.latitude), math.radians(self.longitude)
        lat2, lon2 = math.radians(other.latitude), math.radians(other.longitude)

        dlat = lat2 - lat1
        dlon = lon2 - lon1

        a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
        c = 2 * math.asin(math.sqrt(a))

        # Earth radius in nautical miles
        r = 3440.065
        return r * c


@dataclass
class Waypoint:
    """Navigation waypoint for approaches."""
    id: str
    name: str
    coordinates: Coordinates
    description: str = ""
    waypoint_type: str = "approach"  # approach, turning, danger, entry
    bearing_in: Optional[float] = None  # Degrees true
    bearing_out: Optional[float] = None
    depth_min: Optional[float] = None  # Meters
    notes: str = ""
    sequence: int = 0  # Order in approach sequence
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "coordinates": self.coordinates.to_dict(),
            "description": self.description,
            "waypoint_type": self.waypoint_type,
            "bearing_in": self.bearing_in,
            "bearing_out": self.bearing_out,
            "depth_min": self.depth_min,
            "notes": self.notes,
            "sequence": self.sequence,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Waypoint":
        return cls(
            id=data["id"],
            name=data["name"],
            coordinates=Coordinates.from_dict(data["coordinates"]),
            description=data.get("description", ""),
            waypoint_type=data.get("waypoint_type", "approach"),
            bearing_in=data.get("bearing_in"),
            bearing_out=data.get("bearing_out"),
            depth_min=data.get("depth_min"),
            notes=data.get("notes", ""),
            sequence=data.get("sequence", 0),
            created_at=datetime.fromisoformat(data["created_at"]) if "created_at" in data else datetime.utcnow(),
            updated_at=datetime.fromisoformat(data["updated_at"]) if "updated_at" in data else datetime.utcnow(),
        )


@dataclass
class Photo:
    """Photo metadata for location galleries."""
    id: str
    filename: str
    filepath: str  # Local path to image file
    caption: str = ""
    taken_at: Optional[datetime] = None
    coordinates: Optional[Coordinates] = None
    heading: Optional[float] = None  # Camera heading when taken
    uploaded_by: str = "local"
    tags: List[str] = field(default_factory=list)
    is_primary: bool = False
    thumbnail_path: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "filename": self.filename,
            "filepath": self.filepath,
            "caption": self.caption,
            "taken_at": self.taken_at.isoformat() if self.taken_at else None,
            "coordinates": self.coordinates.to_dict() if self.coordinates else None,
            "heading": self.heading,
            "uploaded_by": self.uploaded_by,
            "tags": self.tags,
            "is_primary": self.is_primary,
            "thumbnail_path": self.thumbnail_path,
            "created_at": self.created_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Photo":
        return cls(
            id=data["id"],
            filename=data["filename"],
            filepath=data["filepath"],
            caption=data.get("caption", ""),
            taken_at=datetime.fromisoformat(data["taken_at"]) if data.get("taken_at") else None,
            coordinates=Coordinates.from_dict(data["coordinates"]) if data.get("coordinates") else None,
            heading=data.get("heading"),
            uploaded_by=data.get("uploaded_by", "local"),
            tags=data.get("tags", []),
            is_primary=data.get("is_primary", False),
            thumbnail_path=data.get("thumbnail_path"),
            created_at=datetime.fromisoformat(data["created_at"]) if "created_at" in data else datetime.utcnow(),
        )


@dataclass
class PhotoGallery:
    """Collection of photos for a location."""
    location_id: str
    photos: List[Photo] = field(default_factory=list)

    @property
    def primary_photo(self) -> Optional[Photo]:
        """Get the primary photo for this location."""
        for photo in self.photos:
            if photo.is_primary:
                return photo
        return self.photos[0] if self.photos else None

    def add_photo(self, photo: Photo) -> None:
        """Add a photo to the gallery."""
        if not self.photos:
            photo.is_primary = True
        self.photos.append(photo)

    def remove_photo(self, photo_id: str) -> bool:
        """Remove a photo from the gallery."""
        for i, photo in enumerate(self.photos):
            if photo.id == photo_id:
                was_primary = photo.is_primary
                del self.photos[i]
                if was_primary and self.photos:
                    self.photos[0].is_primary = True
                return True
        return False

    def set_primary(self, photo_id: str) -> bool:
        """Set a photo as the primary image."""
        found = False
        for photo in self.photos:
            if photo.id == photo_id:
                photo.is_primary = True
                found = True
            else:
                photo.is_primary = False
        return found

    def to_dict(self) -> Dict[str, Any]:
        return {
            "location_id": self.location_id,
            "photos": [p.to_dict() for p in self.photos],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PhotoGallery":
        return cls(
            location_id=data["location_id"],
            photos=[Photo.from_dict(p) for p in data.get("photos", [])],
        )


@dataclass
class Review:
    """User review for anchorage or marina."""
    id: str
    location_id: str
    rating: int  # 1-5 stars
    title: str = ""
    text: str = ""
    author: str = "local"  # "local" for your reviews, username for community
    is_local: bool = True  # True if this is your review
    visit_date: Optional[datetime] = None
    vessel_name: Optional[str] = None
    vessel_type: Optional[str] = None
    vessel_draft: Optional[float] = None  # Draft at time of visit
    weather_conditions: str = ""
    wind_direction: Optional[str] = None
    wind_speed_range: Optional[str] = None
    stay_duration: Optional[str] = None
    would_return: bool = True
    pros: List[str] = field(default_factory=list)
    cons: List[str] = field(default_factory=list)
    tips: List[str] = field(default_factory=list)
    photos: List[str] = field(default_factory=list)  # Photo IDs
    helpful_count: int = 0
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    synced: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "location_id": self.location_id,
            "rating": self.rating,
            "title": self.title,
            "text": self.text,
            "author": self.author,
            "is_local": self.is_local,
            "visit_date": self.visit_date.isoformat() if self.visit_date else None,
            "vessel_name": self.vessel_name,
            "vessel_type": self.vessel_type,
            "vessel_draft": self.vessel_draft,
            "weather_conditions": self.weather_conditions,
            "wind_direction": self.wind_direction,
            "wind_speed_range": self.wind_speed_range,
            "stay_duration": self.stay_duration,
            "would_return": self.would_return,
            "pros": self.pros,
            "cons": self.cons,
            "tips": self.tips,
            "photos": self.photos,
            "helpful_count": self.helpful_count,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "synced": self.synced,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Review":
        return cls(
            id=data["id"],
            location_id=data["location_id"],
            rating=data["rating"],
            title=data.get("title", ""),
            text=data.get("text", ""),
            author=data.get("author", "local"),
            is_local=data.get("is_local", True),
            visit_date=datetime.fromisoformat(data["visit_date"]) if data.get("visit_date") else None,
            vessel_name=data.get("vessel_name"),
            vessel_type=data.get("vessel_type"),
            vessel_draft=data.get("vessel_draft"),
            weather_conditions=data.get("weather_conditions", ""),
            wind_direction=data.get("wind_direction"),
            wind_speed_range=data.get("wind_speed_range"),
            stay_duration=data.get("stay_duration"),
            would_return=data.get("would_return", True),
            pros=data.get("pros", []),
            cons=data.get("cons", []),
            tips=data.get("tips", []),
            photos=data.get("photos", []),
            helpful_count=data.get("helpful_count", 0),
            created_at=datetime.fromisoformat(data["created_at"]) if "created_at" in data else datetime.utcnow(),
            updated_at=datetime.fromisoformat(data["updated_at"]) if "updated_at" in data else datetime.utcnow(),
            synced=data.get("synced", False),
        )


@dataclass
class Hazard:
    """Navigation hazard or danger area."""
    id: str
    name: str
    coordinates: Coordinates
    hazard_type: HazardType
    description: str = ""
    depth: Optional[float] = None  # Meters, if applicable
    radius: Optional[float] = None  # Meters, for area hazards
    polygon: Optional[List[Coordinates]] = None  # For complex shapes
    severity: int = 3  # 1-5, 5 being most dangerous
    verified: bool = False
    last_verified: Optional[datetime] = None
    reported_by: str = "local"
    source: str = ""  # Chart number, pilot book, etc.
    notes: str = ""
    active: bool = True  # Some hazards may be seasonal
    seasonal_notes: str = ""
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "coordinates": self.coordinates.to_dict(),
            "hazard_type": self.hazard_type.value,
            "description": self.description,
            "depth": self.depth,
            "radius": self.radius,
            "polygon": [c.to_dict() for c in self.polygon] if self.polygon else None,
            "severity": self.severity,
            "verified": self.verified,
            "last_verified": self.last_verified.isoformat() if self.last_verified else None,
            "reported_by": self.reported_by,
            "source": self.source,
            "notes": self.notes,
            "active": self.active,
            "seasonal_notes": self.seasonal_notes,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Hazard":
        return cls(
            id=data["id"],
            name=data["name"],
            coordinates=Coordinates.from_dict(data["coordinates"]),
            hazard_type=HazardType(data["hazard_type"]),
            description=data.get("description", ""),
            depth=data.get("depth"),
            radius=data.get("radius"),
            polygon=[Coordinates.from_dict(c) for c in data["polygon"]] if data.get("polygon") else None,
            severity=data.get("severity", 3),
            verified=data.get("verified", False),
            last_verified=datetime.fromisoformat(data["last_verified"]) if data.get("last_verified") else None,
            reported_by=data.get("reported_by", "local"),
            source=data.get("source", ""),
            notes=data.get("notes", ""),
            active=data.get("active", True),
            seasonal_notes=data.get("seasonal_notes", ""),
            created_at=datetime.fromisoformat(data["created_at"]) if "created_at" in data else datetime.utcnow(),
            updated_at=datetime.fromisoformat(data["updated_at"]) if "updated_at" in data else datetime.utcnow(),
        )


@dataclass
class Anchorage:
    """Anchorage location with all details."""
    id: str
    name: str
    coordinates: Coordinates
    country: str
    region: str = ""

    # Physical characteristics
    depth_min: Optional[float] = None  # Meters
    depth_max: Optional[float] = None
    depth_typical: Optional[float] = None
    holding: List[HoldingType] = field(default_factory=lambda: [HoldingType.UNKNOWN])
    holding_quality: int = 3  # 1-5 stars
    swinging_room: Optional[float] = None  # Meters
    max_boats: Optional[int] = None

    # Protection
    protection: ProtectionRating = ProtectionRating.FAIR
    protection_from: List[str] = field(default_factory=list)  # Wind directions protected from
    exposed_to: List[str] = field(default_factory=list)  # Wind directions exposed to
    swell_exposure: str = ""

    # Navigation
    approach_waypoints: List[str] = field(default_factory=list)  # Waypoint IDs
    approach_notes: str = ""
    entry_difficulty: int = 2  # 1-5, 5 being most difficult
    night_entry: bool = False  # Safe for night entry
    entry_hazards: List[str] = field(default_factory=list)  # Hazard IDs

    # Facilities
    facilities: List[FacilityType] = field(default_factory=list)
    dinghy_landing: str = ""
    shore_access: str = ""
    nearest_town: str = ""
    distance_to_town: Optional[float] = None  # Nautical miles

    # Services
    services_notes: str = ""
    provisioning: str = ""
    fuel_available: bool = False
    water_available: bool = False

    # Experience
    description: str = ""
    scenery_rating: int = 3  # 1-5
    tranquility_rating: int = 3  # 1-5
    popularity: str = ""  # Low, Medium, High, Very High
    crowded_seasons: List[str] = field(default_factory=list)
    best_seasons: List[str] = field(default_factory=list)

    # Costs
    anchoring_fee: Optional[float] = None
    fee_currency: str = "USD"
    fee_period: str = "night"
    fee_notes: str = ""

    # Communication
    vhf_channel: Optional[int] = None
    phone: str = ""
    website: str = ""

    # Metadata
    visited: bool = False
    visit_count: int = 0
    last_visited: Optional[datetime] = None
    favorite: bool = False
    tags: List[str] = field(default_factory=list)
    notes: str = ""
    source: str = ""  # Where this data came from
    verified: bool = False
    last_verified: Optional[datetime] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    synced: bool = False

    # Computed properties
    @property
    def average_rating(self) -> Optional[float]:
        """Computed from reviews - not stored."""
        return None  # Computed dynamically from reviews

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "coordinates": self.coordinates.to_dict(),
            "country": self.country,
            "region": self.region,
            "depth_min": self.depth_min,
            "depth_max": self.depth_max,
            "depth_typical": self.depth_typical,
            "holding": [h.value for h in self.holding],
            "holding_quality": self.holding_quality,
            "swinging_room": self.swinging_room,
            "max_boats": self.max_boats,
            "protection": self.protection.value,
            "protection_from": self.protection_from,
            "exposed_to": self.exposed_to,
            "swell_exposure": self.swell_exposure,
            "approach_waypoints": self.approach_waypoints,
            "approach_notes": self.approach_notes,
            "entry_difficulty": self.entry_difficulty,
            "night_entry": self.night_entry,
            "entry_hazards": self.entry_hazards,
            "facilities": [f.value for f in self.facilities],
            "dinghy_landing": self.dinghy_landing,
            "shore_access": self.shore_access,
            "nearest_town": self.nearest_town,
            "distance_to_town": self.distance_to_town,
            "services_notes": self.services_notes,
            "provisioning": self.provisioning,
            "fuel_available": self.fuel_available,
            "water_available": self.water_available,
            "description": self.description,
            "scenery_rating": self.scenery_rating,
            "tranquility_rating": self.tranquility_rating,
            "popularity": self.popularity,
            "crowded_seasons": self.crowded_seasons,
            "best_seasons": self.best_seasons,
            "anchoring_fee": self.anchoring_fee,
            "fee_currency": self.fee_currency,
            "fee_period": self.fee_period,
            "fee_notes": self.fee_notes,
            "vhf_channel": self.vhf_channel,
            "phone": self.phone,
            "website": self.website,
            "visited": self.visited,
            "visit_count": self.visit_count,
            "last_visited": self.last_visited.isoformat() if self.last_visited else None,
            "favorite": self.favorite,
            "tags": self.tags,
            "notes": self.notes,
            "source": self.source,
            "verified": self.verified,
            "last_verified": self.last_verified.isoformat() if self.last_verified else None,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "synced": self.synced,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Anchorage":
        return cls(
            id=data["id"],
            name=data["name"],
            coordinates=Coordinates.from_dict(data["coordinates"]),
            country=data["country"],
            region=data.get("region", ""),
            depth_min=data.get("depth_min"),
            depth_max=data.get("depth_max"),
            depth_typical=data.get("depth_typical"),
            holding=[HoldingType(h) for h in data.get("holding", ["unknown"])],
            holding_quality=data.get("holding_quality", 3),
            swinging_room=data.get("swinging_room"),
            max_boats=data.get("max_boats"),
            protection=ProtectionRating(data.get("protection", "fair")),
            protection_from=data.get("protection_from", []),
            exposed_to=data.get("exposed_to", []),
            swell_exposure=data.get("swell_exposure", ""),
            approach_waypoints=data.get("approach_waypoints", []),
            approach_notes=data.get("approach_notes", ""),
            entry_difficulty=data.get("entry_difficulty", 2),
            night_entry=data.get("night_entry", False),
            entry_hazards=data.get("entry_hazards", []),
            facilities=[FacilityType(f) for f in data.get("facilities", [])],
            dinghy_landing=data.get("dinghy_landing", ""),
            shore_access=data.get("shore_access", ""),
            nearest_town=data.get("nearest_town", ""),
            distance_to_town=data.get("distance_to_town"),
            services_notes=data.get("services_notes", ""),
            provisioning=data.get("provisioning", ""),
            fuel_available=data.get("fuel_available", False),
            water_available=data.get("water_available", False),
            description=data.get("description", ""),
            scenery_rating=data.get("scenery_rating", 3),
            tranquility_rating=data.get("tranquility_rating", 3),
            popularity=data.get("popularity", ""),
            crowded_seasons=data.get("crowded_seasons", []),
            best_seasons=data.get("best_seasons", []),
            anchoring_fee=data.get("anchoring_fee"),
            fee_currency=data.get("fee_currency", "USD"),
            fee_period=data.get("fee_period", "night"),
            fee_notes=data.get("fee_notes", ""),
            vhf_channel=data.get("vhf_channel"),
            phone=data.get("phone", ""),
            website=data.get("website", ""),
            visited=data.get("visited", False),
            visit_count=data.get("visit_count", 0),
            last_visited=datetime.fromisoformat(data["last_visited"]) if data.get("last_visited") else None,
            favorite=data.get("favorite", False),
            tags=data.get("tags", []),
            notes=data.get("notes", ""),
            source=data.get("source", ""),
            verified=data.get("verified", False),
            last_verified=datetime.fromisoformat(data["last_verified"]) if data.get("last_verified") else None,
            created_at=datetime.fromisoformat(data["created_at"]) if "created_at" in data else datetime.utcnow(),
            updated_at=datetime.fromisoformat(data["updated_at"]) if "updated_at" in data else datetime.utcnow(),
            synced=data.get("synced", False),
        )


@dataclass
class Marina:
    """Marina with full details."""
    id: str
    name: str
    coordinates: Coordinates
    country: str
    region: str = ""

    # Physical
    slips_total: Optional[int] = None
    slips_transient: Optional[int] = None
    max_loa: Optional[float] = None  # Meters
    max_beam: Optional[float] = None
    max_draft: Optional[float] = None
    channel_depth: Optional[float] = None
    basin_depth: Optional[float] = None

    # Facilities
    facilities: List[FacilityType] = field(default_factory=list)
    fuel_types: List[str] = field(default_factory=list)  # diesel, gas, etc.
    power_amps: List[int] = field(default_factory=list)  # 30, 50, 100, etc.
    wifi_quality: int = 0  # 0-5

    # Services
    services: List[str] = field(default_factory=list)
    repair_capabilities: List[str] = field(default_factory=list)
    haulout_capacity: Optional[float] = None  # Tons
    mast_height: Optional[float] = None  # Max for travel lift

    # Costs
    daily_rate: Optional[float] = None
    weekly_rate: Optional[float] = None
    monthly_rate: Optional[float] = None
    rate_currency: str = "USD"
    rate_basis: str = "per_foot"  # per_foot, flat
    power_cost: str = ""
    water_cost: str = ""
    fuel_prices: Dict[str, float] = field(default_factory=dict)
    last_price_update: Optional[datetime] = None

    # Contact
    phone: str = ""
    email: str = ""
    website: str = ""
    vhf_channel: Optional[int] = None
    address: str = ""

    # Hours
    office_hours: str = ""
    fuel_hours: str = ""
    gate_code: str = ""  # For your reference

    # Experience
    description: str = ""
    quality_rating: int = 3  # 1-5
    value_rating: int = 3  # 1-5
    staff_rating: int = 3  # 1-5

    # Nearby
    nearest_airport: str = ""
    nearest_town: str = ""
    provisioning_notes: str = ""
    restaurants_nearby: str = ""
    attractions_nearby: str = ""

    # Entry
    approach_notes: str = ""
    approach_waypoints: List[str] = field(default_factory=list)
    entry_hazards: List[str] = field(default_factory=list)

    # Customs/Immigration
    check_in_available: bool = False
    check_in_notes: str = ""

    # Metadata
    visited: bool = False
    visit_count: int = 0
    last_visited: Optional[datetime] = None
    favorite: bool = False
    tags: List[str] = field(default_factory=list)
    notes: str = ""
    source: str = ""
    verified: bool = False
    last_verified: Optional[datetime] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    synced: bool = False

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["coordinates"] = self.coordinates.to_dict()
        data["facilities"] = [f.value for f in self.facilities]
        data["last_visited"] = self.last_visited.isoformat() if self.last_visited else None
        data["last_price_update"] = self.last_price_update.isoformat() if self.last_price_update else None
        data["last_verified"] = self.last_verified.isoformat() if self.last_verified else None
        data["created_at"] = self.created_at.isoformat()
        data["updated_at"] = self.updated_at.isoformat()
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Marina":
        # Handle datetime conversions
        for field_name in ["last_visited", "last_price_update", "last_verified", "created_at", "updated_at"]:
            if data.get(field_name):
                data[field_name] = datetime.fromisoformat(data[field_name])

        # Handle coordinates
        data["coordinates"] = Coordinates.from_dict(data["coordinates"])

        # Handle facilities enum
        data["facilities"] = [FacilityType(f) for f in data.get("facilities", [])]

        return cls(**data)


class CruisingDatabase:
    """
    Offline cruising information database.

    All data is stored locally in SQLite and works completely offline.
    Optional sync capabilities when online.
    """

    def __init__(self, db_path: Optional[Union[str, Path]] = None):
        """
        Initialize the cruising database.

        Args:
            db_path: Path to SQLite database. Defaults to ~/.openhelm/cruising.db
        """
        if db_path is None:
            db_path = Path.home() / ".openhelm" / "cruising.db"

        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        # Photo storage directory
        self.photos_dir = self.db_path.parent / "photos"
        self.photos_dir.mkdir(parents=True, exist_ok=True)

        self._init_db()
        logger.info(f"Cruising database initialized at {self.db_path}")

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

            # Anchorages table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS anchorages (
                    id TEXT PRIMARY KEY,
                    data JSON NOT NULL,
                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL,
                    country TEXT NOT NULL,
                    region TEXT,
                    name TEXT NOT NULL,
                    visited BOOLEAN DEFAULT 0,
                    favorite BOOLEAN DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    synced BOOLEAN DEFAULT 0
                )
            """)

            # Marinas table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS marinas (
                    id TEXT PRIMARY KEY,
                    data JSON NOT NULL,
                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL,
                    country TEXT NOT NULL,
                    region TEXT,
                    name TEXT NOT NULL,
                    visited BOOLEAN DEFAULT 0,
                    favorite BOOLEAN DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    synced BOOLEAN DEFAULT 0
                )
            """)

            # Hazards table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS hazards (
                    id TEXT PRIMARY KEY,
                    data JSON NOT NULL,
                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL,
                    hazard_type TEXT NOT NULL,
                    severity INTEGER DEFAULT 3,
                    active BOOLEAN DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            # Waypoints table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS waypoints (
                    id TEXT PRIMARY KEY,
                    data JSON NOT NULL,
                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL,
                    name TEXT NOT NULL,
                    waypoint_type TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            # Reviews table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS reviews (
                    id TEXT PRIMARY KEY,
                    location_id TEXT NOT NULL,
                    location_type TEXT NOT NULL,
                    data JSON NOT NULL,
                    rating INTEGER NOT NULL,
                    author TEXT NOT NULL,
                    is_local BOOLEAN DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    synced BOOLEAN DEFAULT 0
                )
            """)

            # Photos table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS photos (
                    id TEXT PRIMARY KEY,
                    location_id TEXT NOT NULL,
                    location_type TEXT NOT NULL,
                    data JSON NOT NULL,
                    filepath TEXT NOT NULL,
                    is_primary BOOLEAN DEFAULT 0,
                    created_at TEXT NOT NULL
                )
            """)

            # Full-text search for anchorages and marinas
            cursor.execute("""
                CREATE VIRTUAL TABLE IF NOT EXISTS locations_fts USING fts5(
                    id,
                    name,
                    country,
                    region,
                    description,
                    notes,
                    location_type
                )
            """)

            # Spatial index helper (bounding box queries)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_anchorages_coords
                ON anchorages(latitude, longitude)
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_marinas_coords
                ON marinas(latitude, longitude)
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_hazards_coords
                ON hazards(latitude, longitude)
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_reviews_location
                ON reviews(location_id, location_type)
            """)

    def _generate_id(self, prefix: str, name: str, coords: Coordinates) -> str:
        """Generate a unique ID for a location."""
        unique_str = f"{prefix}:{name}:{coords.latitude:.5f}:{coords.longitude:.5f}"
        return hashlib.sha256(unique_str.encode()).hexdigest()[:16]

    # ==================== Anchorage Operations ====================

    def add_anchorage(self, anchorage: Anchorage) -> str:
        """Add or update an anchorage."""
        anchorage.updated_at = datetime.utcnow()

        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                INSERT OR REPLACE INTO anchorages
                (id, data, latitude, longitude, country, region, name, visited, favorite, created_at, updated_at, synced)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                anchorage.id,
                json.dumps(anchorage.to_dict()),
                anchorage.coordinates.latitude,
                anchorage.coordinates.longitude,
                anchorage.country,
                anchorage.region,
                anchorage.name,
                anchorage.visited,
                anchorage.favorite,
                anchorage.created_at.isoformat(),
                anchorage.updated_at.isoformat(),
                anchorage.synced,
            ))

            # Update FTS index
            cursor.execute("DELETE FROM locations_fts WHERE id = ?", (anchorage.id,))
            cursor.execute("""
                INSERT INTO locations_fts (id, name, country, region, description, notes, location_type)
                VALUES (?, ?, ?, ?, ?, ?, 'anchorage')
            """, (
                anchorage.id,
                anchorage.name,
                anchorage.country,
                anchorage.region,
                anchorage.description,
                anchorage.notes,
            ))

        logger.info(f"Added/updated anchorage: {anchorage.name}")
        return anchorage.id

    def get_anchorage(self, anchorage_id: str) -> Optional[Anchorage]:
        """Get an anchorage by ID."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT data FROM anchorages WHERE id = ?", (anchorage_id,))
            row = cursor.fetchone()

            if row:
                return Anchorage.from_dict(json.loads(row["data"]))
        return None

    def delete_anchorage(self, anchorage_id: str) -> bool:
        """Delete an anchorage."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM anchorages WHERE id = ?", (anchorage_id,))
            cursor.execute("DELETE FROM locations_fts WHERE id = ?", (anchorage_id,))
            cursor.execute("DELETE FROM reviews WHERE location_id = ? AND location_type = 'anchorage'",
                          (anchorage_id,))
            cursor.execute("DELETE FROM photos WHERE location_id = ? AND location_type = 'anchorage'",
                          (anchorage_id,))
            return cursor.rowcount > 0

    def search_anchorages(
        self,
        query: Optional[str] = None,
        country: Optional[str] = None,
        region: Optional[str] = None,
        near: Optional[Coordinates] = None,
        radius_nm: float = 50,
        visited_only: bool = False,
        favorites_only: bool = False,
        min_rating: Optional[int] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Anchorage]:
        """
        Search anchorages with various filters.

        Args:
            query: Full-text search query
            country: Filter by country
            region: Filter by region
            near: Search near these coordinates
            radius_nm: Radius in nautical miles (when using near)
            visited_only: Only return visited anchorages
            favorites_only: Only return favorites
            min_rating: Minimum average rating
            limit: Maximum results
            offset: Result offset for pagination
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()

            if query:
                # Full-text search
                cursor.execute("""
                    SELECT a.data FROM anchorages a
                    JOIN locations_fts fts ON a.id = fts.id
                    WHERE fts.location_type = 'anchorage'
                    AND locations_fts MATCH ?
                    ORDER BY rank
                    LIMIT ? OFFSET ?
                """, (query, limit, offset))
            elif near:
                # Geographic search (approximate bounding box)
                # 1 degree latitude ~ 60 nm
                lat_range = radius_nm / 60
                lon_range = radius_nm / (60 * abs(near.latitude) if near.latitude != 0 else 60)

                cursor.execute("""
                    SELECT data FROM anchorages
                    WHERE latitude BETWEEN ? AND ?
                    AND longitude BETWEEN ? AND ?
                    AND (? = 0 OR visited = 1)
                    AND (? = 0 OR favorite = 1)
                    ORDER BY
                        (latitude - ?) * (latitude - ?) +
                        (longitude - ?) * (longitude - ?)
                    LIMIT ? OFFSET ?
                """, (
                    near.latitude - lat_range,
                    near.latitude + lat_range,
                    near.longitude - lon_range,
                    near.longitude + lon_range,
                    1 if visited_only else 0,
                    1 if favorites_only else 0,
                    near.latitude, near.latitude,
                    near.longitude, near.longitude,
                    limit, offset,
                ))
            else:
                # Filter search
                conditions = ["1=1"]
                params: List[Any] = []

                if country:
                    conditions.append("country = ?")
                    params.append(country)
                if region:
                    conditions.append("region = ?")
                    params.append(region)
                if visited_only:
                    conditions.append("visited = 1")
                if favorites_only:
                    conditions.append("favorite = 1")

                cursor.execute(f"""
                    SELECT data FROM anchorages
                    WHERE {' AND '.join(conditions)}
                    ORDER BY name
                    LIMIT ? OFFSET ?
                """, params + [limit, offset])

            results = []
            for row in cursor.fetchall():
                results.append(Anchorage.from_dict(json.loads(row["data"])))

            return results

    # ==================== Marina Operations ====================

    def add_marina(self, marina: Marina) -> str:
        """Add or update a marina."""
        marina.updated_at = datetime.utcnow()

        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                INSERT OR REPLACE INTO marinas
                (id, data, latitude, longitude, country, region, name, visited, favorite, created_at, updated_at, synced)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                marina.id,
                json.dumps(marina.to_dict()),
                marina.coordinates.latitude,
                marina.coordinates.longitude,
                marina.country,
                marina.region,
                marina.name,
                marina.visited,
                marina.favorite,
                marina.created_at.isoformat(),
                marina.updated_at.isoformat(),
                marina.synced,
            ))

            # Update FTS index
            cursor.execute("DELETE FROM locations_fts WHERE id = ?", (marina.id,))
            cursor.execute("""
                INSERT INTO locations_fts (id, name, country, region, description, notes, location_type)
                VALUES (?, ?, ?, ?, ?, ?, 'marina')
            """, (
                marina.id,
                marina.name,
                marina.country,
                marina.region,
                marina.description,
                marina.notes,
            ))

        logger.info(f"Added/updated marina: {marina.name}")
        return marina.id

    def get_marina(self, marina_id: str) -> Optional[Marina]:
        """Get a marina by ID."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT data FROM marinas WHERE id = ?", (marina_id,))
            row = cursor.fetchone()

            if row:
                return Marina.from_dict(json.loads(row["data"]))
        return None

    def search_marinas(
        self,
        query: Optional[str] = None,
        country: Optional[str] = None,
        near: Optional[Coordinates] = None,
        radius_nm: float = 50,
        has_facilities: Optional[List[FacilityType]] = None,
        max_draft: Optional[float] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Marina]:
        """Search marinas with various filters."""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            if query:
                cursor.execute("""
                    SELECT m.data FROM marinas m
                    JOIN locations_fts fts ON m.id = fts.id
                    WHERE fts.location_type = 'marina'
                    AND locations_fts MATCH ?
                    ORDER BY rank
                    LIMIT ? OFFSET ?
                """, (query, limit, offset))
            elif near:
                lat_range = radius_nm / 60
                lon_range = radius_nm / (60 * abs(near.latitude) if near.latitude != 0 else 60)

                cursor.execute("""
                    SELECT data FROM marinas
                    WHERE latitude BETWEEN ? AND ?
                    AND longitude BETWEEN ? AND ?
                    ORDER BY
                        (latitude - ?) * (latitude - ?) +
                        (longitude - ?) * (longitude - ?)
                    LIMIT ? OFFSET ?
                """, (
                    near.latitude - lat_range, near.latitude + lat_range,
                    near.longitude - lon_range, near.longitude + lon_range,
                    near.latitude, near.latitude, near.longitude, near.longitude,
                    limit, offset,
                ))
            else:
                conditions = ["1=1"]
                params: List[Any] = []

                if country:
                    conditions.append("country = ?")
                    params.append(country)

                cursor.execute(f"""
                    SELECT data FROM marinas
                    WHERE {' AND '.join(conditions)}
                    ORDER BY name
                    LIMIT ? OFFSET ?
                """, params + [limit, offset])

            results = []
            for row in cursor.fetchall():
                marina = Marina.from_dict(json.loads(row["data"]))

                # Post-filter for complex conditions
                if has_facilities:
                    if not all(f in marina.facilities for f in has_facilities):
                        continue
                if max_draft and marina.max_draft and marina.max_draft < max_draft:
                    continue

                results.append(marina)

            return results

    # ==================== Hazard Operations ====================

    def add_hazard(self, hazard: Hazard) -> str:
        """Add or update a hazard."""
        hazard.updated_at = datetime.utcnow()

        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                INSERT OR REPLACE INTO hazards
                (id, data, latitude, longitude, hazard_type, severity, active, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                hazard.id,
                json.dumps(hazard.to_dict()),
                hazard.coordinates.latitude,
                hazard.coordinates.longitude,
                hazard.hazard_type.value,
                hazard.severity,
                hazard.active,
                hazard.created_at.isoformat(),
                hazard.updated_at.isoformat(),
            ))

        logger.info(f"Added/updated hazard: {hazard.name}")
        return hazard.id

    def get_hazards_in_area(
        self,
        center: Coordinates,
        radius_nm: float = 10,
        hazard_types: Optional[List[HazardType]] = None,
        active_only: bool = True,
    ) -> List[Hazard]:
        """Get all hazards within a radius of a point."""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            lat_range = radius_nm / 60
            lon_range = radius_nm / (60 * abs(center.latitude) if center.latitude != 0 else 60)

            cursor.execute("""
                SELECT data FROM hazards
                WHERE latitude BETWEEN ? AND ?
                AND longitude BETWEEN ? AND ?
                AND (? = 0 OR active = 1)
                ORDER BY severity DESC
            """, (
                center.latitude - lat_range, center.latitude + lat_range,
                center.longitude - lon_range, center.longitude + lon_range,
                1 if active_only else 0,
            ))

            results = []
            for row in cursor.fetchall():
                hazard = Hazard.from_dict(json.loads(row["data"]))
                if hazard_types and hazard.hazard_type not in hazard_types:
                    continue
                results.append(hazard)

            return results

    # ==================== Waypoint Operations ====================

    def add_waypoint(self, waypoint: Waypoint) -> str:
        """Add or update a waypoint."""
        waypoint.updated_at = datetime.utcnow()

        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                INSERT OR REPLACE INTO waypoints
                (id, data, latitude, longitude, name, waypoint_type, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                waypoint.id,
                json.dumps(waypoint.to_dict()),
                waypoint.coordinates.latitude,
                waypoint.coordinates.longitude,
                waypoint.name,
                waypoint.waypoint_type,
                waypoint.created_at.isoformat(),
                waypoint.updated_at.isoformat(),
            ))

        return waypoint.id

    def get_waypoint(self, waypoint_id: str) -> Optional[Waypoint]:
        """Get a waypoint by ID."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT data FROM waypoints WHERE id = ?", (waypoint_id,))
            row = cursor.fetchone()

            if row:
                return Waypoint.from_dict(json.loads(row["data"]))
        return None

    def get_approach_waypoints(self, location_id: str) -> List[Waypoint]:
        """Get all approach waypoints for a location in sequence order."""
        location = self.get_anchorage(location_id) or self.get_marina(location_id)
        if not location:
            return []

        waypoints = []
        for wp_id in location.approach_waypoints:
            wp = self.get_waypoint(wp_id)
            if wp:
                waypoints.append(wp)

        return sorted(waypoints, key=lambda w: w.sequence)

    # ==================== Review Operations ====================

    def add_review(self, review: Review, location_type: str = "anchorage") -> str:
        """Add or update a review."""
        review.updated_at = datetime.utcnow()

        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                INSERT OR REPLACE INTO reviews
                (id, location_id, location_type, data, rating, author, is_local, created_at, updated_at, synced)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                review.id,
                review.location_id,
                location_type,
                json.dumps(review.to_dict()),
                review.rating,
                review.author,
                review.is_local,
                review.created_at.isoformat(),
                review.updated_at.isoformat(),
                review.synced,
            ))

        logger.info(f"Added/updated review for {location_type} {review.location_id}")
        return review.id

    def get_reviews(
        self,
        location_id: str,
        location_type: str = "anchorage",
        local_only: bool = False,
    ) -> List[Review]:
        """Get all reviews for a location."""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            if local_only:
                cursor.execute("""
                    SELECT data FROM reviews
                    WHERE location_id = ? AND location_type = ? AND is_local = 1
                    ORDER BY created_at DESC
                """, (location_id, location_type))
            else:
                cursor.execute("""
                    SELECT data FROM reviews
                    WHERE location_id = ? AND location_type = ?
                    ORDER BY is_local DESC, created_at DESC
                """, (location_id, location_type))

            return [Review.from_dict(json.loads(row["data"])) for row in cursor.fetchall()]

    def get_average_rating(self, location_id: str, location_type: str = "anchorage") -> Optional[float]:
        """Get average rating for a location."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT AVG(rating) as avg_rating FROM reviews
                WHERE location_id = ? AND location_type = ?
            """, (location_id, location_type))
            row = cursor.fetchone()
            return row["avg_rating"] if row and row["avg_rating"] else None

    # ==================== Photo Operations ====================

    def add_photo(
        self,
        photo: Photo,
        location_id: str,
        location_type: str = "anchorage",
    ) -> str:
        """Add a photo to a location."""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                INSERT OR REPLACE INTO photos
                (id, location_id, location_type, data, filepath, is_primary, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                photo.id,
                location_id,
                location_type,
                json.dumps(photo.to_dict()),
                photo.filepath,
                photo.is_primary,
                photo.created_at.isoformat(),
            ))

        return photo.id

    def get_photo_gallery(
        self,
        location_id: str,
        location_type: str = "anchorage",
    ) -> PhotoGallery:
        """Get all photos for a location."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT data FROM photos
                WHERE location_id = ? AND location_type = ?
                ORDER BY is_primary DESC, created_at DESC
            """, (location_id, location_type))

            photos = [Photo.from_dict(json.loads(row["data"])) for row in cursor.fetchall()]
            return PhotoGallery(location_id=location_id, photos=photos)

    # ==================== Statistics ====================

    def get_statistics(self) -> Dict[str, Any]:
        """Get database statistics."""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            stats = {}

            cursor.execute("SELECT COUNT(*) as count FROM anchorages")
            stats["total_anchorages"] = cursor.fetchone()["count"]

            cursor.execute("SELECT COUNT(*) as count FROM anchorages WHERE visited = 1")
            stats["visited_anchorages"] = cursor.fetchone()["count"]

            cursor.execute("SELECT COUNT(*) as count FROM marinas")
            stats["total_marinas"] = cursor.fetchone()["count"]

            cursor.execute("SELECT COUNT(*) as count FROM marinas WHERE visited = 1")
            stats["visited_marinas"] = cursor.fetchone()["count"]

            cursor.execute("SELECT COUNT(*) as count FROM hazards WHERE active = 1")
            stats["active_hazards"] = cursor.fetchone()["count"]

            cursor.execute("SELECT COUNT(*) as count FROM reviews WHERE is_local = 1")
            stats["your_reviews"] = cursor.fetchone()["count"]

            cursor.execute("SELECT COUNT(*) as count FROM reviews WHERE is_local = 0")
            stats["community_reviews"] = cursor.fetchone()["count"]

            cursor.execute("SELECT COUNT(*) as count FROM photos")
            stats["total_photos"] = cursor.fetchone()["count"]

            cursor.execute("SELECT COUNT(DISTINCT country) as count FROM anchorages")
            stats["countries_with_anchorages"] = cursor.fetchone()["count"]

            return stats

    # ==================== Import/Export ====================

    def export_to_json(self, filepath: Union[str, Path]) -> None:
        """Export entire database to JSON file."""
        data = {
            "anchorages": [],
            "marinas": [],
            "hazards": [],
            "waypoints": [],
            "reviews": [],
            "exported_at": datetime.utcnow().isoformat(),
        }

        with self._get_connection() as conn:
            cursor = conn.cursor()

            for table, key in [
                ("anchorages", "anchorages"),
                ("marinas", "marinas"),
                ("hazards", "hazards"),
                ("waypoints", "waypoints"),
                ("reviews", "reviews"),
            ]:
                cursor.execute(f"SELECT data FROM {table}")
                data[key] = [json.loads(row["data"]) for row in cursor.fetchall()]

        with open(filepath, "w") as f:
            json.dump(data, f, indent=2)

        logger.info(f"Exported database to {filepath}")

    def import_from_json(self, filepath: Union[str, Path], merge: bool = True) -> Dict[str, int]:
        """
        Import data from JSON file.

        Args:
            filepath: Path to JSON file
            merge: If True, merge with existing data. If False, replace all.

        Returns:
            Dictionary with counts of imported items
        """
        with open(filepath, "r") as f:
            data = json.load(f)

        counts = {"anchorages": 0, "marinas": 0, "hazards": 0, "waypoints": 0, "reviews": 0}

        if not merge:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                for table in counts.keys():
                    cursor.execute(f"DELETE FROM {table}")

        for anch_data in data.get("anchorages", []):
            self.add_anchorage(Anchorage.from_dict(anch_data))
            counts["anchorages"] += 1

        for marina_data in data.get("marinas", []):
            self.add_marina(Marina.from_dict(marina_data))
            counts["marinas"] += 1

        for hazard_data in data.get("hazards", []):
            self.add_hazard(Hazard.from_dict(hazard_data))
            counts["hazards"] += 1

        for wp_data in data.get("waypoints", []):
            self.add_waypoint(Waypoint.from_dict(wp_data))
            counts["waypoints"] += 1

        for review_data in data.get("reviews", []):
            review = Review.from_dict(review_data)
            # Determine location type from the data or default to anchorage
            self.add_review(review, "anchorage")
            counts["reviews"] += 1

        logger.info(f"Imported from {filepath}: {counts}")
        return counts
