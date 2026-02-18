"""
Anchorage Analysis for OpenHelm.

Provides analysis and predictions for anchorage conditions:
- Wind shift predictions and swing room calculations
- Fetch calculation for wave exposure
- Crowding detection via AIS
- Bottom type analysis from chart data
"""

import logging
import math
import time
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Constants
EARTH_RADIUS_M = 6371000
NM_TO_METERS = 1852


class CrowdingLevel(Enum):
    """Level of anchorage crowding."""
    EMPTY = "empty"
    LIGHT = "light"
    MODERATE = "moderate"
    CROWDED = "crowded"
    DANGEROUS = "dangerous"


@dataclass
class SwingAnalysis:
    """
    Analysis of vessel swing room at anchor.

    Includes current swing circle and predictions for wind shifts.
    """
    anchor_lat: float
    anchor_lon: float
    rode_length_meters: float

    # Current conditions
    current_wind_direction: float  # degrees true
    current_position_bearing: float  # bearing from anchor to vessel

    # Swing circle radius
    swing_radius_meters: float = 0.0

    # Clearances to hazards/obstacles
    clearance_to_shore_meters: float = 0.0
    clearance_to_shallow_meters: float = 0.0
    clearance_to_vessels_meters: float = 0.0

    # Wind shift predictions
    predicted_wind_shifts: List[Dict[str, Any]] = field(default_factory=list)

    # Conflict predictions
    swing_conflicts: List[Dict[str, Any]] = field(default_factory=list)

    # Safety assessment
    is_safe: bool = True
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class FetchCalculation:
    """
    Fetch calculation for wave exposure.

    Fetch is the unobstructed distance over which wind can generate waves.
    """
    position_lat: float
    position_lon: float

    # Fetch distances by direction (in meters)
    fetch_by_direction: Dict[float, float] = field(default_factory=dict)

    # Current wind exposure
    current_wind_direction: float = 0.0
    current_fetch_meters: float = 0.0

    # Wave height estimates
    estimated_wave_height_m: float = 0.0
    estimated_wave_period_s: float = 0.0

    # Exposure rating
    exposure_rating: str = "unknown"  # sheltered, moderate, exposed, dangerous

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def get_fetch_for_direction(self, direction: float) -> float:
        """Get fetch for a specific wind direction."""
        # Find closest calculated direction
        if not self.fetch_by_direction:
            return 0.0

        direction = direction % 360
        closest_dir = min(
            self.fetch_by_direction.keys(),
            key=lambda d: min(abs(d - direction), 360 - abs(d - direction))
        )

        return self.fetch_by_direction[closest_dir]


@dataclass
class CrowdingStatus:
    """
    Crowding analysis from AIS data.

    Monitors other vessels in the anchorage for collision avoidance.
    """
    position_lat: float
    position_lon: float
    analysis_radius_meters: float

    # Detected vessels
    vessels_in_range: int = 0
    nearest_vessel_distance_m: float = 0.0
    nearest_vessel_mmsi: str = ""

    # Crowding assessment
    crowding_level: CrowdingLevel = CrowdingLevel.EMPTY
    average_spacing_meters: float = 0.0

    # Swing conflicts
    potential_conflicts: List[Dict[str, Any]] = field(default_factory=list)

    # Vessel list
    vessels: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data['crowding_level'] = self.crowding_level.value
        return data


@dataclass
class AISVessel:
    """AIS vessel data for crowding analysis."""
    mmsi: str
    name: str = ""
    latitude: float = 0.0
    longitude: float = 0.0
    cog: float = 0.0  # Course over ground
    sog: float = 0.0  # Speed over ground
    heading: float = 0.0
    length: float = 0.0
    beam: float = 0.0
    timestamp: float = field(default_factory=time.time)

    # Calculated fields
    distance_meters: float = 0.0
    bearing: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class AnchorageAnalyzer:
    """
    Main anchorage analysis engine.

    Combines multiple data sources to provide comprehensive
    anchorage safety analysis.
    """

    def __init__(
        self,
        mqtt_client: Optional[Any] = None,
        signalk_client: Optional[Any] = None,
    ):
        """
        Initialize analyzer.

        Args:
            mqtt_client: MQTT client for data subscriptions
            signalk_client: Signal K client for vessel data
        """
        self.mqtt_client = mqtt_client
        self.signalk_client = signalk_client

        self._ais_vessels: Dict[str, AISVessel] = {}
        self._chart_data: Optional[Dict[str, Any]] = None
        self._wind_forecast: List[Dict[str, Any]] = []

    def analyze_swing_room(
        self,
        anchor_lat: float,
        anchor_lon: float,
        rode_length_meters: float,
        current_wind_direction: float,
        nearby_vessels: Optional[List[AISVessel]] = None,
        shore_positions: Optional[List[Tuple[float, float]]] = None,
        shallow_positions: Optional[List[Tuple[float, float]]] = None,
    ) -> SwingAnalysis:
        """
        Analyze swing room at current anchor position.

        Args:
            anchor_lat: Anchor latitude
            anchor_lon: Anchor longitude
            rode_length_meters: Length of rode deployed
            current_wind_direction: Current wind direction (degrees true)
            nearby_vessels: List of nearby AIS vessels
            shore_positions: List of (lat, lon) points representing shoreline
            shallow_positions: List of (lat, lon) points representing shoals

        Returns:
            SwingAnalysis with clearances and predictions
        """
        analysis = SwingAnalysis(
            anchor_lat=anchor_lat,
            anchor_lon=anchor_lon,
            rode_length_meters=rode_length_meters,
            current_wind_direction=current_wind_direction,
            current_position_bearing=(current_wind_direction + 180) % 360,
            swing_radius_meters=rode_length_meters,
        )

        # Calculate clearances to shore
        if shore_positions:
            min_shore_dist = float('inf')
            for lat, lon in shore_positions:
                dist = self._haversine_distance(anchor_lat, anchor_lon, lat, lon)
                # Subtract swing radius to get clearance
                clearance = dist - rode_length_meters
                min_shore_dist = min(min_shore_dist, clearance)

            analysis.clearance_to_shore_meters = max(0, min_shore_dist)

            if min_shore_dist < 0:
                analysis.is_safe = False
                analysis.warnings.append(
                    f"Swing circle overlaps shore by {abs(min_shore_dist):.0f}m"
                )
            elif min_shore_dist < 20:
                analysis.warnings.append(
                    f"Only {min_shore_dist:.0f}m clearance to shore at maximum swing"
                )

        # Calculate clearances to shallows
        if shallow_positions:
            min_shallow_dist = float('inf')
            for lat, lon in shallow_positions:
                dist = self._haversine_distance(anchor_lat, anchor_lon, lat, lon)
                clearance = dist - rode_length_meters
                min_shallow_dist = min(min_shallow_dist, clearance)

            analysis.clearance_to_shallow_meters = max(0, min_shallow_dist)

            if min_shallow_dist < 0:
                analysis.warnings.append(
                    f"Swing circle includes shallow water"
                )

        # Calculate clearances to other vessels
        if nearby_vessels:
            min_vessel_dist = float('inf')
            for vessel in nearby_vessels:
                dist = self._haversine_distance(
                    anchor_lat, anchor_lon,
                    vessel.latitude, vessel.longitude
                )
                # Assume other vessel also swinging similar radius
                clearance = dist - (rode_length_meters * 2)
                min_vessel_dist = min(min_vessel_dist, clearance)

                # Check for swing conflicts
                if clearance < 10:
                    analysis.swing_conflicts.append({
                        "vessel_mmsi": vessel.mmsi,
                        "vessel_name": vessel.name,
                        "distance_meters": dist,
                        "overlap_meters": abs(clearance) if clearance < 0 else 0,
                    })

            analysis.clearance_to_vessels_meters = max(0, min_vessel_dist)

            if min_vessel_dist < 0:
                analysis.is_safe = False
                analysis.warnings.append(
                    f"Swing circles overlap with nearby vessel"
                )

        # Add wind shift predictions
        analysis.predicted_wind_shifts = self._get_wind_shift_predictions()

        # Check predicted positions for conflicts
        for shift in analysis.predicted_wind_shifts:
            predicted_bearing = (shift['direction'] + 180) % 360
            # Check if predicted position has clearance issues
            if shore_positions:
                for lat, lon in shore_positions:
                    dist = self._haversine_distance(anchor_lat, anchor_lon, lat, lon)
                    if dist < rode_length_meters + 10:
                        bearing_to_shore = self._calculate_bearing(
                            anchor_lat, anchor_lon, lat, lon
                        )
                        # Check if wind shift could push vessel toward shore
                        bearing_diff = abs(predicted_bearing - bearing_to_shore)
                        if bearing_diff < 30 or bearing_diff > 330:
                            analysis.warnings.append(
                                f"Wind shift to {shift['direction']:.0f}° at "
                                f"{shift['time']} may push vessel toward shore"
                            )

        return analysis

    def calculate_fetch(
        self,
        position_lat: float,
        position_lon: float,
        wind_speed_knots: float,
        wind_direction: float,
        coastline_points: Optional[List[Tuple[float, float]]] = None,
    ) -> FetchCalculation:
        """
        Calculate fetch (wave exposure) for position.

        Args:
            position_lat: Position latitude
            position_lon: Position longitude
            wind_speed_knots: Current wind speed
            wind_direction: Current wind direction
            coastline_points: Points defining coastline for fetch calculation

        Returns:
            FetchCalculation with exposure analysis
        """
        calc = FetchCalculation(
            position_lat=position_lat,
            position_lon=position_lon,
            current_wind_direction=wind_direction,
        )

        # Calculate fetch for each 30-degree sector
        for direction in range(0, 360, 30):
            if coastline_points:
                fetch = self._calculate_directional_fetch(
                    position_lat, position_lon,
                    direction, coastline_points
                )
            else:
                # Default to open water if no coastline data
                fetch = 50 * NM_TO_METERS  # 50nm default

            calc.fetch_by_direction[direction] = fetch

        # Get fetch for current wind direction
        calc.current_fetch_meters = calc.get_fetch_for_direction(wind_direction)

        # Estimate wave height using simplified Bretschneider method
        if wind_speed_knots > 0 and calc.current_fetch_meters > 0:
            fetch_nm = calc.current_fetch_meters / NM_TO_METERS
            wind_ms = wind_speed_knots * 0.514444

            # Simplified wave height estimation
            # H = 0.0016 * sqrt(F * U^2) where F is fetch in m, U is wind in m/s
            calc.estimated_wave_height_m = (
                0.0016 * math.sqrt(calc.current_fetch_meters * wind_ms ** 2)
            )

            # Simplified wave period
            calc.estimated_wave_period_s = 0.45 * math.sqrt(calc.estimated_wave_height_m * 10)

        # Determine exposure rating
        calc.exposure_rating = self._rate_exposure(
            calc.current_fetch_meters,
            calc.estimated_wave_height_m
        )

        return calc

    def analyze_crowding(
        self,
        position_lat: float,
        position_lon: float,
        analysis_radius_meters: float = 500,
        ais_vessels: Optional[List[AISVessel]] = None,
    ) -> CrowdingStatus:
        """
        Analyze anchorage crowding from AIS data.

        Args:
            position_lat: Analysis center latitude
            position_lon: Analysis center longitude
            analysis_radius_meters: Radius to search for vessels
            ais_vessels: List of AIS vessels (uses stored if not provided)

        Returns:
            CrowdingStatus with crowding analysis
        """
        vessels = ais_vessels or list(self._ais_vessels.values())

        status = CrowdingStatus(
            position_lat=position_lat,
            position_lon=position_lon,
            analysis_radius_meters=analysis_radius_meters,
        )

        # Filter vessels in range and calculate distances
        vessels_in_range = []
        for vessel in vessels:
            distance = self._haversine_distance(
                position_lat, position_lon,
                vessel.latitude, vessel.longitude
            )
            vessel.distance_meters = distance
            vessel.bearing = self._calculate_bearing(
                position_lat, position_lon,
                vessel.latitude, vessel.longitude
            )

            if distance <= analysis_radius_meters:
                # Only include anchored or slow-moving vessels
                if vessel.sog < 0.5:  # Less than 0.5 knots
                    vessels_in_range.append(vessel)

        status.vessels_in_range = len(vessels_in_range)
        status.vessels = [v.to_dict() for v in vessels_in_range]

        if vessels_in_range:
            # Find nearest vessel
            nearest = min(vessels_in_range, key=lambda v: v.distance_meters)
            status.nearest_vessel_distance_m = nearest.distance_meters
            status.nearest_vessel_mmsi = nearest.mmsi

            # Calculate average spacing
            if len(vessels_in_range) > 1:
                total_spacing = sum(v.distance_meters for v in vessels_in_range)
                status.average_spacing_meters = total_spacing / len(vessels_in_range)

            # Identify potential swing conflicts
            for vessel in vessels_in_range:
                # Assume 100m swing radius (10:1 scope in 10m depth)
                assumed_swing_radius = 100
                if vessel.distance_meters < (assumed_swing_radius * 2):
                    status.potential_conflicts.append({
                        "mmsi": vessel.mmsi,
                        "name": vessel.name,
                        "distance_meters": vessel.distance_meters,
                        "bearing": vessel.bearing,
                        "risk": "high" if vessel.distance_meters < assumed_swing_radius else "moderate"
                    })

        # Determine crowding level
        status.crowding_level = self._assess_crowding_level(
            status.vessels_in_range,
            status.average_spacing_meters,
            len(status.potential_conflicts)
        )

        return status

    def update_ais_vessel(self, vessel: AISVessel) -> None:
        """
        Update AIS vessel data.

        Args:
            vessel: AIS vessel data
        """
        self._ais_vessels[vessel.mmsi] = vessel

    def remove_stale_vessels(self, max_age_seconds: float = 300) -> int:
        """
        Remove vessels not updated recently.

        Args:
            max_age_seconds: Maximum age before removal

        Returns:
            Number of vessels removed
        """
        now = time.time()
        stale_mmsis = [
            mmsi for mmsi, vessel in self._ais_vessels.items()
            if now - vessel.timestamp > max_age_seconds
        ]

        for mmsi in stale_mmsis:
            del self._ais_vessels[mmsi]

        return len(stale_mmsis)

    def set_wind_forecast(
        self,
        forecast: List[Dict[str, Any]]
    ) -> None:
        """
        Set wind forecast data for predictions.

        Args:
            forecast: List of forecast entries with direction, speed, time
        """
        self._wind_forecast = forecast

    def get_best_anchor_spot(
        self,
        center_lat: float,
        center_lon: float,
        search_radius_meters: float,
        wind_direction: float,
        depth_range: Tuple[float, float] = (3, 15),
        min_swing_room: float = 100,
    ) -> Optional[Dict[str, Any]]:
        """
        Find best anchor spot in area based on conditions.

        Args:
            center_lat: Search center latitude
            center_lon: Search center longitude
            search_radius_meters: Search radius
            wind_direction: Current/forecast wind direction
            depth_range: Acceptable depth range (min, max) in meters
            min_swing_room: Minimum required swing room

        Returns:
            Best spot analysis or None if no suitable spot found
        """
        # This would integrate with chart data if available
        # For now, return basic recommendation
        best_bearing = (wind_direction + 180) % 360  # Upwind of anchor

        return {
            "recommended_approach_bearing": best_bearing,
            "min_depth": depth_range[0],
            "max_depth": depth_range[1],
            "min_swing_room": min_swing_room,
            "notes": (
                f"Approach from {best_bearing:.0f}° to anchor facing into "
                f"the current wind from {wind_direction:.0f}°. Look for "
                f"depths between {depth_range[0]}-{depth_range[1]}m with "
                f"at least {min_swing_room}m clearance all around."
            )
        }

    def _calculate_directional_fetch(
        self,
        lat: float,
        lon: float,
        direction: float,
        coastline_points: List[Tuple[float, float]]
    ) -> float:
        """Calculate fetch distance in a specific direction."""
        # Simple ray-casting to find distance to shore
        max_fetch = 100 * NM_TO_METERS  # Maximum 100nm

        # Convert direction to radians
        direction_rad = math.radians(direction)

        # Step along ray checking for coastline intersection
        step_meters = 100
        for distance in range(0, int(max_fetch), step_meters):
            # Calculate point along ray
            check_lat = lat + (distance / EARTH_RADIUS_M) * math.cos(direction_rad) * (180 / math.pi)
            check_lon = lon + (distance / EARTH_RADIUS_M) * math.sin(direction_rad) * (180 / math.pi) / math.cos(math.radians(lat))

            # Check if point is "inside" coastline (very simplified)
            for coast_lat, coast_lon in coastline_points:
                if self._haversine_distance(check_lat, check_lon, coast_lat, coast_lon) < step_meters:
                    return distance

        return max_fetch

    def _rate_exposure(
        self,
        fetch_meters: float,
        wave_height_m: float
    ) -> str:
        """Rate exposure level based on fetch and waves."""
        if fetch_meters < 500 and wave_height_m < 0.3:
            return "sheltered"
        elif fetch_meters < 2000 and wave_height_m < 0.6:
            return "moderate"
        elif fetch_meters < 10000 and wave_height_m < 1.5:
            return "exposed"
        else:
            return "dangerous"

    def _assess_crowding_level(
        self,
        vessel_count: int,
        avg_spacing: float,
        conflict_count: int
    ) -> CrowdingLevel:
        """Assess crowding level based on vessel density."""
        if vessel_count == 0:
            return CrowdingLevel.EMPTY
        elif vessel_count <= 3 and avg_spacing > 150:
            return CrowdingLevel.LIGHT
        elif vessel_count <= 6 and avg_spacing > 100:
            return CrowdingLevel.MODERATE
        elif conflict_count > 2 or avg_spacing < 50:
            return CrowdingLevel.DANGEROUS
        else:
            return CrowdingLevel.CROWDED

    def _get_wind_shift_predictions(self) -> List[Dict[str, Any]]:
        """Get wind shift predictions from forecast."""
        predictions = []

        for entry in self._wind_forecast:
            predictions.append({
                "time": entry.get('time', ''),
                "direction": entry.get('direction', 0),
                "speed_knots": entry.get('speed', 0),
                "gust_knots": entry.get('gust', 0),
            })

        return predictions

    @staticmethod
    def _haversine_distance(
        lat1: float, lon1: float,
        lat2: float, lon2: float
    ) -> float:
        """Calculate distance between two points in meters."""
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

    @staticmethod
    def _calculate_bearing(
        lat1: float, lon1: float,
        lat2: float, lon2: float
    ) -> float:
        """Calculate bearing from point 1 to point 2."""
        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        dlon = math.radians(lon2 - lon1)

        x = math.sin(dlon) * math.cos(lat2_rad)
        y = (
            math.cos(lat1_rad) * math.sin(lat2_rad) -
            math.sin(lat1_rad) * math.cos(lat2_rad) * math.cos(dlon)
        )

        bearing = math.degrees(math.atan2(x, y))
        return (bearing + 360) % 360
