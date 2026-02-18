"""
Passage weather routing for OpenHelm.

Implements:
- Isochrone-based optimal route calculation
- Polar diagram integration (boat performance data)
- Weather window finder for departure timing
- Multi-day route optimization

All calculations work offline using downloaded GRIB data.
"""

import math
import json
import logging
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple, Set
from dataclasses import dataclass, field
from enum import Enum
from heapq import heappush, heappop

from .grib import GRIBForecast, GRIBDataPoint, GRIBRegion

logger = logging.getLogger(__name__)

# Constants
EARTH_RADIUS_NM = 3440.065
DEG_TO_RAD = math.pi / 180.0
RAD_TO_DEG = 180.0 / math.pi


class SailMode(Enum):
    """Sailing modes for polar selection."""
    FULL_SAILS = "full"
    REEFED = "reefed"
    STORM = "storm"
    MOTOR = "motor"
    MOTOR_SAIL = "motor_sail"


@dataclass
class PolarPoint:
    """Single point on polar diagram."""
    twa: float         # True wind angle (degrees, 0=head to wind)
    tws: float         # True wind speed (knots)
    boat_speed: float  # Boat speed (knots)
    sail_config: str = ""


@dataclass
class PolarDiagram:
    """
    Boat polar diagram for performance prediction.

    Contains boat speed data for various wind angles and speeds.
    """
    name: str
    boat_type: str
    data: Dict[float, Dict[float, float]] = field(default_factory=dict)
    # tws -> twa -> boat_speed

    # Limits
    max_wind_upwind: float = 40.0     # Max wind for beating (knots)
    max_wind_reaching: float = 45.0    # Max wind for reaching
    max_wind_running: float = 35.0     # Max wind for running
    min_twa: float = 35.0              # Minimum TWA (can't sail into wind)
    max_heel_angle: float = 25.0       # Max comfortable heel

    # Motoring
    motor_speed: float = 6.0           # Motoring speed in knots
    motor_range: float = 200.0         # Motor range in nm

    @classmethod
    def load(cls, filepath: Path) -> "PolarDiagram":
        """Load polar diagram from JSON file."""
        with open(filepath, 'r') as f:
            data = json.load(f)

        polar = cls(
            name=data.get('name', 'Unknown'),
            boat_type=data.get('boat_type', 'Unknown'),
            max_wind_upwind=data.get('max_wind_upwind', 40.0),
            max_wind_reaching=data.get('max_wind_reaching', 45.0),
            max_wind_running=data.get('max_wind_running', 35.0),
            min_twa=data.get('min_twa', 35.0),
            motor_speed=data.get('motor_speed', 6.0),
            motor_range=data.get('motor_range', 200.0),
        )

        # Parse polar data
        for tws_str, angles in data.get('polars', {}).items():
            tws = float(tws_str)
            polar.data[tws] = {}
            for twa_str, speed in angles.items():
                polar.data[tws][float(twa_str)] = float(speed)

        return polar

    @classmethod
    def default_cruiser(cls) -> "PolarDiagram":
        """Create a default cruising sailboat polar."""
        polar = cls(
            name="Generic Cruiser",
            boat_type="40ft Cruiser",
            motor_speed=6.0,
            motor_range=200.0,
        )

        # Simple polar data for typical cruiser
        # TWS: {TWA: boat_speed}
        polar.data = {
            6: {45: 3.5, 60: 4.2, 90: 4.8, 120: 4.5, 150: 3.8, 180: 3.2},
            8: {45: 4.5, 60: 5.2, 90: 5.8, 120: 5.5, 150: 4.8, 180: 4.0},
            10: {45: 5.2, 60: 6.0, 90: 6.5, 120: 6.2, 150: 5.5, 180: 4.5},
            12: {45: 5.8, 60: 6.5, 90: 7.0, 120: 6.8, 150: 6.0, 180: 5.0},
            15: {45: 6.2, 60: 6.8, 90: 7.2, 120: 7.0, 150: 6.2, 180: 5.2},
            20: {45: 6.5, 60: 7.0, 90: 7.5, 120: 7.2, 150: 6.5, 180: 5.5},
            25: {45: 6.2, 60: 6.8, 90: 7.0, 120: 6.8, 150: 6.0, 180: 5.0},
            30: {45: 5.5, 60: 6.0, 90: 6.5, 120: 6.2, 150: 5.5, 180: 4.5},
            35: {45: 4.5, 60: 5.0, 90: 5.5, 120: 5.2, 150: 4.5, 180: 3.8},
        }

        return polar

    def get_boat_speed(
        self,
        tws: float,
        twa: float,
        mode: SailMode = SailMode.FULL_SAILS
    ) -> float:
        """
        Get boat speed for given conditions.

        Args:
            tws: True wind speed in knots
            twa: True wind angle in degrees (0-180)

        Returns:
            Predicted boat speed in knots
        """
        if mode == SailMode.MOTOR:
            return self.motor_speed

        # Normalize TWA to 0-180
        twa = abs(twa)
        if twa > 180:
            twa = 360 - twa

        # Check if can sail this angle
        if twa < self.min_twa:
            return 0.0

        # Check wind limits based on point of sail
        if twa < 60 and tws > self.max_wind_upwind:
            # Reduce speed significantly in heavy upwind
            return self._interpolate_speed(self.max_wind_upwind, twa) * 0.5
        elif twa < 120 and tws > self.max_wind_reaching:
            return self._interpolate_speed(self.max_wind_reaching, twa) * 0.6
        elif tws > self.max_wind_running:
            return self._interpolate_speed(self.max_wind_running, twa) * 0.6

        return self._interpolate_speed(tws, twa)

    def _interpolate_speed(self, tws: float, twa: float) -> float:
        """Bilinear interpolation of polar data."""
        if not self.data:
            return 0.0

        tws_values = sorted(self.data.keys())

        # Find bracketing TWS values
        tws_low = tws_high = tws_values[0]
        for v in tws_values:
            if v <= tws:
                tws_low = v
            if v >= tws:
                tws_high = v
                break
        else:
            tws_high = tws_values[-1]

        # Get speeds at both TWS values
        speed_low = self._interpolate_angle(self.data.get(tws_low, {}), twa)
        speed_high = self._interpolate_angle(self.data.get(tws_high, {}), twa)

        # Linear interpolation between TWS values
        if tws_high == tws_low:
            return speed_low

        ratio = (tws - tws_low) / (tws_high - tws_low)
        return speed_low + (speed_high - speed_low) * ratio

    def _interpolate_angle(self, angle_data: Dict[float, float], twa: float) -> float:
        """Interpolate speed for specific TWA."""
        if not angle_data:
            return 0.0

        angles = sorted(angle_data.keys())

        # Find bracketing angles
        angle_low = angle_high = angles[0]
        for a in angles:
            if a <= twa:
                angle_low = a
            if a >= twa:
                angle_high = a
                break
        else:
            angle_high = angles[-1]

        speed_low = angle_data.get(angle_low, 0.0)
        speed_high = angle_data.get(angle_high, 0.0)

        if angle_high == angle_low:
            return speed_low

        ratio = (twa - angle_low) / (angle_high - angle_low)
        return speed_low + (speed_high - speed_low) * ratio

    def get_optimal_vmg_upwind(self, tws: float) -> Tuple[float, float]:
        """
        Get optimal VMG angle and speed for upwind sailing.

        Returns:
            (optimal_twa, vmg)
        """
        best_vmg = 0.0
        best_angle = 45.0

        for twa in range(int(self.min_twa), 90):
            speed = self.get_boat_speed(tws, twa)
            vmg = speed * math.cos(twa * DEG_TO_RAD)
            if vmg > best_vmg:
                best_vmg = vmg
                best_angle = twa

        return best_angle, best_vmg

    def get_optimal_vmg_downwind(self, tws: float) -> Tuple[float, float]:
        """
        Get optimal VMG angle and speed for downwind sailing.

        Returns:
            (optimal_twa, vmg)
        """
        best_vmg = 0.0
        best_angle = 150.0

        for twa in range(90, 181):
            speed = self.get_boat_speed(tws, twa)
            vmg = speed * math.cos((180 - twa) * DEG_TO_RAD)
            if vmg > best_vmg:
                best_vmg = vmg
                best_angle = twa

        return best_angle, best_vmg


@dataclass
class RoutePoint:
    """Single point on a route."""
    lat: float
    lon: float
    time: datetime
    speed: float = 0.0           # Boat speed (knots)
    heading: float = 0.0         # Course over ground (degrees)
    twa: float = 0.0             # True wind angle
    tws: float = 0.0             # True wind speed
    twd: float = 0.0             # True wind direction
    wave_height: float = 0.0     # Significant wave height (m)
    distance_remaining: float = 0.0
    sail_mode: SailMode = SailMode.FULL_SAILS


@dataclass
class IsochonePoint:
    """Point on an isochrone (equal time curve)."""
    lat: float
    lon: float
    heading: float      # Heading to reach this point
    speed: float        # Speed to reach this point
    parent: Optional["IsochonePoint"] = None
    time: Optional[datetime] = None
    cost: float = 0.0   # Total cost/time to reach


@dataclass
class Route:
    """Complete calculated route."""
    start_lat: float
    start_lon: float
    end_lat: float
    end_lon: float
    departure_time: datetime
    arrival_time: datetime
    points: List[RoutePoint] = field(default_factory=list)
    total_distance: float = 0.0  # nm
    sailing_distance: float = 0.0
    motoring_distance: float = 0.0
    duration_hours: float = 0.0
    avg_speed: float = 0.0
    max_wind: float = 0.0
    max_waves: float = 0.0
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'start': {'lat': self.start_lat, 'lon': self.start_lon},
            'end': {'lat': self.end_lat, 'lon': self.end_lon},
            'departure_time': self.departure_time.isoformat(),
            'arrival_time': self.arrival_time.isoformat(),
            'total_distance': self.total_distance,
            'sailing_distance': self.sailing_distance,
            'motoring_distance': self.motoring_distance,
            'duration_hours': self.duration_hours,
            'avg_speed': self.avg_speed,
            'max_wind': self.max_wind,
            'max_waves': self.max_waves,
            'warnings': self.warnings,
            'points': [
                {
                    'lat': p.lat,
                    'lon': p.lon,
                    'time': p.time.isoformat(),
                    'speed': p.speed,
                    'heading': p.heading,
                    'twa': p.twa,
                    'tws': p.tws,
                    'twd': p.twd,
                    'wave_height': p.wave_height,
                }
                for p in self.points
            ]
        }


@dataclass
class WeatherWindow:
    """A favorable weather window for departure."""
    start_time: datetime
    end_time: datetime
    avg_wind: float
    max_wind: float
    avg_waves: float
    max_waves: float
    direction_favorable: bool
    confidence: float  # 0-1
    notes: List[str] = field(default_factory=list)


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great circle distance in nautical miles."""
    lat1_rad = lat1 * DEG_TO_RAD
    lat2_rad = lat2 * DEG_TO_RAD
    dlat = (lat2 - lat1) * DEG_TO_RAD
    dlon = (lon2 - lon1) * DEG_TO_RAD

    a = math.sin(dlat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon/2)**2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

    return EARTH_RADIUS_NM * c


def calculate_bearing(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate initial bearing from point 1 to point 2 in degrees."""
    lat1_rad = lat1 * DEG_TO_RAD
    lat2_rad = lat2 * DEG_TO_RAD
    dlon = (lon2 - lon1) * DEG_TO_RAD

    x = math.sin(dlon) * math.cos(lat2_rad)
    y = math.cos(lat1_rad) * math.sin(lat2_rad) - \
        math.sin(lat1_rad) * math.cos(lat2_rad) * math.cos(dlon)

    bearing = math.atan2(x, y) * RAD_TO_DEG
    return (bearing + 360) % 360


def destination_point(lat: float, lon: float, bearing: float, distance_nm: float) -> Tuple[float, float]:
    """
    Calculate destination point given start, bearing and distance.

    Args:
        lat: Starting latitude
        lon: Starting longitude
        bearing: Bearing in degrees
        distance_nm: Distance in nautical miles

    Returns:
        (lat, lon) of destination
    """
    lat_rad = lat * DEG_TO_RAD
    lon_rad = lon * DEG_TO_RAD
    bearing_rad = bearing * DEG_TO_RAD
    angular_dist = distance_nm / EARTH_RADIUS_NM

    lat2 = math.asin(
        math.sin(lat_rad) * math.cos(angular_dist) +
        math.cos(lat_rad) * math.sin(angular_dist) * math.cos(bearing_rad)
    )

    lon2 = lon_rad + math.atan2(
        math.sin(bearing_rad) * math.sin(angular_dist) * math.cos(lat_rad),
        math.cos(angular_dist) - math.sin(lat_rad) * math.sin(lat2)
    )

    return lat2 * RAD_TO_DEG, lon2 * RAD_TO_DEG


def calculate_twa(boat_heading: float, wind_direction: float) -> float:
    """
    Calculate true wind angle.

    Args:
        boat_heading: Boat heading in degrees
        wind_direction: Wind direction (from) in degrees

    Returns:
        True wind angle (0-180 degrees)
    """
    twa = wind_direction - boat_heading
    twa = ((twa + 180) % 360) - 180  # Normalize to -180 to 180
    return abs(twa)


class IsochromeRouter:
    """
    Isochrone-based weather routing algorithm.

    Calculates optimal route by expanding wavefronts (isochrones)
    of equal sailing time, considering weather forecasts and boat performance.
    """

    def __init__(
        self,
        polar: PolarDiagram,
        forecast: GRIBForecast,
        time_step_hours: float = 1.0,
        heading_step: float = 10.0,
        safety_margin: float = 1.2,
    ):
        """
        Initialize router.

        Args:
            polar: Boat polar diagram
            forecast: Weather forecast data
            time_step_hours: Time step for isochrone expansion
            heading_step: Angular step for heading options (degrees)
            safety_margin: Safety factor for conditions (1.0 = nominal)
        """
        self.polar = polar
        self.forecast = forecast
        self.time_step_hours = time_step_hours
        self.heading_step = heading_step
        self.safety_margin = safety_margin
        self.logger = logging.getLogger(__name__ + ".IsochromeRouter")

    def calculate_route(
        self,
        start_lat: float,
        start_lon: float,
        end_lat: float,
        end_lon: float,
        departure_time: datetime,
        max_hours: int = 240,
        avoid_regions: Optional[List[GRIBRegion]] = None,
    ) -> Optional[Route]:
        """
        Calculate optimal route using isochrone method.

        Args:
            start_lat: Starting latitude
            start_lon: Starting longitude
            end_lat: Destination latitude
            end_lon: Destination longitude
            departure_time: Departure time
            max_hours: Maximum route duration
            avoid_regions: Regions to avoid (exclusion zones)

        Returns:
            Optimal route or None if no route found
        """
        self.logger.info(
            f"Calculating route from ({start_lat:.2f}, {start_lon:.2f}) "
            f"to ({end_lat:.2f}, {end_lon:.2f})"
        )

        # Calculate direct distance for reference
        direct_distance = haversine_distance(start_lat, start_lon, end_lat, end_lon)
        direct_bearing = calculate_bearing(start_lat, start_lon, end_lat, end_lon)

        self.logger.info(f"Direct distance: {direct_distance:.1f} nm, bearing: {direct_bearing:.0f}")

        # Initialize starting isochrone
        start_point = IsochonePoint(
            lat=start_lat,
            lon=start_lon,
            heading=direct_bearing,
            speed=0.0,
            time=departure_time,
            cost=0.0,
        )

        current_isochrone = [start_point]
        current_time = departure_time

        # Track best point for reaching destination
        best_arrival: Optional[IsochonePoint] = None
        best_arrival_distance = float('inf')

        # Arrival radius (nm)
        arrival_radius = 2.0

        # Expand isochrones
        for step in range(int(max_hours / self.time_step_hours)):
            next_time = current_time + timedelta(hours=self.time_step_hours)
            next_isochrone = []

            for point in current_isochrone:
                # Get weather at this point and time
                weather = self.forecast.get_data_at_position(
                    point.lat, point.lon, current_time
                )

                if weather is None:
                    # Use last known weather or default
                    tws = 10.0
                    twd = 0.0
                else:
                    tws = weather.wind_speed or 10.0
                    twd = weather.wind_direction or 0.0

                # Try different headings
                for heading_offset in range(-90, 91, int(self.heading_step)):
                    heading = (point.heading + heading_offset) % 360

                    # Calculate TWA for this heading
                    twa = calculate_twa(heading, twd)

                    # Get boat speed from polar
                    boat_speed = self.polar.get_boat_speed(tws, twa)

                    if boat_speed < 0.5:
                        continue

                    # Calculate new position
                    distance = boat_speed * self.time_step_hours
                    new_lat, new_lon = destination_point(
                        point.lat, point.lon, heading, distance
                    )

                    # Check if in avoid region
                    if avoid_regions:
                        in_avoid = False
                        for region in avoid_regions:
                            if (region.lat_south <= new_lat <= region.lat_north and
                                region.lon_west <= new_lon <= region.lon_east):
                                in_avoid = True
                                break
                        if in_avoid:
                            continue

                    # Check if reached destination
                    dist_to_dest = haversine_distance(new_lat, new_lon, end_lat, end_lon)

                    new_point = IsochonePoint(
                        lat=new_lat,
                        lon=new_lon,
                        heading=heading,
                        speed=boat_speed,
                        parent=point,
                        time=next_time,
                        cost=point.cost + self.time_step_hours,
                    )

                    if dist_to_dest < arrival_radius:
                        # Reached destination
                        if best_arrival is None or new_point.cost < best_arrival.cost:
                            best_arrival = new_point
                            best_arrival_distance = dist_to_dest

                    next_isochrone.append(new_point)

            if best_arrival:
                break

            # Prune isochrone to keep only best points
            current_isochrone = self._prune_isochrone(next_isochrone, end_lat, end_lon)
            current_time = next_time

            if not current_isochrone:
                self.logger.warning("Isochrone expansion failed - no valid points")
                break

        if best_arrival is None:
            self.logger.warning("Could not find route to destination")
            return None

        # Reconstruct route from best arrival point
        route = self._reconstruct_route(
            best_arrival, start_lat, start_lon, end_lat, end_lon, departure_time
        )

        return route

    def _prune_isochrone(
        self,
        points: List[IsochonePoint],
        dest_lat: float,
        dest_lon: float,
        max_points: int = 72
    ) -> List[IsochonePoint]:
        """
        Prune isochrone to keep only the best points.

        Uses sector-based pruning to maintain diverse heading options.
        """
        if len(points) <= max_points:
            return points

        # Divide into angular sectors
        sectors: Dict[int, List[IsochonePoint]] = {}
        sector_size = 5  # degrees

        for point in points:
            bearing = calculate_bearing(point.lat, point.lon, dest_lat, dest_lon)
            sector = int(bearing / sector_size) % (360 // sector_size)

            if sector not in sectors:
                sectors[sector] = []
            sectors[sector].append(point)

        # Keep best point from each sector (closest to destination)
        pruned = []
        for sector_points in sectors.values():
            best = min(
                sector_points,
                key=lambda p: haversine_distance(p.lat, p.lon, dest_lat, dest_lon)
            )
            pruned.append(best)

        return pruned

    def _reconstruct_route(
        self,
        arrival: IsochonePoint,
        start_lat: float,
        start_lon: float,
        end_lat: float,
        end_lon: float,
        departure_time: datetime
    ) -> Route:
        """Reconstruct full route from arrival point by following parent chain."""
        # Follow parent chain backward
        points_reversed = []
        current = arrival

        while current is not None:
            weather = self.forecast.get_data_at_position(
                current.lat, current.lon, current.time
            ) if current.time else None

            tws = weather.wind_speed if weather and weather.wind_speed else 10.0
            twd = weather.wind_direction if weather and weather.wind_direction else 0.0
            wave_height = weather.wave_height if weather and weather.wave_height else 0.0

            twa = calculate_twa(current.heading, twd)

            route_point = RoutePoint(
                lat=current.lat,
                lon=current.lon,
                time=current.time or departure_time,
                speed=current.speed,
                heading=current.heading,
                twa=twa,
                tws=tws,
                twd=twd,
                wave_height=wave_height,
            )

            points_reversed.append(route_point)
            current = current.parent

        # Reverse to get chronological order
        route_points = list(reversed(points_reversed))

        # Calculate totals
        total_distance = 0.0
        sailing_distance = 0.0
        motoring_distance = 0.0
        max_wind = 0.0
        max_waves = 0.0

        for i in range(1, len(route_points)):
            prev = route_points[i-1]
            curr = route_points[i]

            dist = haversine_distance(prev.lat, prev.lon, curr.lat, curr.lon)
            total_distance += dist

            if curr.sail_mode == SailMode.MOTOR:
                motoring_distance += dist
            else:
                sailing_distance += dist

            max_wind = max(max_wind, curr.tws)
            max_waves = max(max_waves, curr.wave_height)

            curr.distance_remaining = haversine_distance(
                curr.lat, curr.lon, end_lat, end_lon
            )

        duration_hours = (arrival.time - departure_time).total_seconds() / 3600

        route = Route(
            start_lat=start_lat,
            start_lon=start_lon,
            end_lat=end_lat,
            end_lon=end_lon,
            departure_time=departure_time,
            arrival_time=arrival.time,
            points=route_points,
            total_distance=total_distance,
            sailing_distance=sailing_distance,
            motoring_distance=motoring_distance,
            duration_hours=duration_hours,
            avg_speed=total_distance / duration_hours if duration_hours > 0 else 0,
            max_wind=max_wind,
            max_waves=max_waves,
        )

        # Add warnings
        if max_wind > 30:
            route.warnings.append(f"Strong winds forecast: up to {max_wind:.0f} knots")
        if max_waves > 3.0:
            route.warnings.append(f"Large waves forecast: up to {max_waves:.1f}m")

        return route


class WeatherWindowFinder:
    """
    Finds optimal weather windows for departure.

    Analyzes forecast to identify periods with:
    - Favorable wind conditions
    - Manageable wave heights
    - Consistent weather patterns
    """

    def __init__(
        self,
        forecast: GRIBForecast,
        polar: Optional[PolarDiagram] = None
    ):
        """
        Initialize weather window finder.

        Args:
            forecast: Weather forecast data
            polar: Optional polar for performance analysis
        """
        self.forecast = forecast
        self.polar = polar or PolarDiagram.default_cruiser()
        self.logger = logging.getLogger(__name__ + ".WeatherWindowFinder")

    def find_windows(
        self,
        lat: float,
        lon: float,
        destination_bearing: float,
        min_duration_hours: int = 12,
        max_wind: float = 25.0,
        max_waves: float = 2.5,
        favorable_angle_range: float = 90.0,
    ) -> List[WeatherWindow]:
        """
        Find favorable weather windows.

        Args:
            lat: Position latitude
            lon: Position longitude
            destination_bearing: Bearing to destination
            min_duration_hours: Minimum window duration
            max_wind: Maximum acceptable wind speed
            max_waves: Maximum acceptable wave height
            favorable_angle_range: Angle range considered favorable for sailing

        Returns:
            List of weather windows sorted by quality
        """
        windows = []
        times = self.forecast.get_forecast_times()

        if not times:
            return windows

        current_window_start: Optional[datetime] = None
        window_conditions: List[Dict[str, Any]] = []

        for time in times:
            weather = self.forecast.get_data_at_position(lat, lon, time)

            if weather is None:
                continue

            wind = weather.wind_speed or 0.0
            waves = weather.wave_height or 0.0
            wind_dir = weather.wind_direction or 0.0

            # Check if conditions are favorable
            angle_diff = abs(((wind_dir - destination_bearing) + 180) % 360 - 180)
            direction_favorable = angle_diff <= favorable_angle_range

            conditions_ok = (
                wind <= max_wind and
                waves <= max_waves and
                wind >= 5  # Minimum wind for sailing
            )

            if conditions_ok:
                if current_window_start is None:
                    current_window_start = time
                    window_conditions = []

                window_conditions.append({
                    'time': time,
                    'wind': wind,
                    'waves': waves,
                    'direction_favorable': direction_favorable,
                })

            else:
                # Window ended
                if current_window_start and window_conditions:
                    duration = (time - current_window_start).total_seconds() / 3600

                    if duration >= min_duration_hours:
                        window = self._create_window(
                            current_window_start,
                            time,
                            window_conditions
                        )
                        windows.append(window)

                current_window_start = None
                window_conditions = []

        # Check final window
        if current_window_start and window_conditions:
            end_time = times[-1]
            duration = (end_time - current_window_start).total_seconds() / 3600

            if duration >= min_duration_hours:
                window = self._create_window(
                    current_window_start,
                    end_time,
                    window_conditions
                )
                windows.append(window)

        # Sort by confidence
        windows.sort(key=lambda w: w.confidence, reverse=True)

        return windows

    def _create_window(
        self,
        start: datetime,
        end: datetime,
        conditions: List[Dict[str, Any]]
    ) -> WeatherWindow:
        """Create weather window from condition data."""
        winds = [c['wind'] for c in conditions]
        waves = [c['waves'] for c in conditions]
        favorable_count = sum(1 for c in conditions if c['direction_favorable'])

        avg_wind = sum(winds) / len(winds)
        max_wind = max(winds)
        avg_waves = sum(waves) / len(waves)
        max_waves = max(waves)
        direction_favorable = favorable_count > len(conditions) / 2

        # Calculate confidence
        confidence = 1.0

        # Lower confidence for variable conditions
        wind_variability = max_wind - min(winds)
        if wind_variability > 15:
            confidence *= 0.7

        # Lower confidence for unfavorable direction
        if not direction_favorable:
            confidence *= 0.8

        # Lower confidence for marginal conditions
        if max_wind > 20:
            confidence *= 0.9
        if max_waves > 2.0:
            confidence *= 0.9

        notes = []
        if direction_favorable:
            notes.append("Wind direction favorable for destination")
        else:
            notes.append("May need to tack frequently")

        if avg_wind < 10:
            notes.append("Light winds - consider motor-sailing")
        elif avg_wind > 20:
            notes.append("Fresh winds - reef early")

        return WeatherWindow(
            start_time=start,
            end_time=end,
            avg_wind=avg_wind,
            max_wind=max_wind,
            avg_waves=avg_waves,
            max_waves=max_waves,
            direction_favorable=direction_favorable,
            confidence=confidence,
            notes=notes,
        )


class PassageRouter:
    """
    High-level passage routing manager.

    Combines all routing functionality:
    - Optimal route calculation
    - Weather window finding
    - Multi-day route planning
    - Alternative route comparison
    """

    def __init__(
        self,
        data_dir: Optional[Path] = None,
        polar: Optional[PolarDiagram] = None
    ):
        """
        Initialize passage router.

        Args:
            data_dir: Directory for storing routing data
            polar: Boat polar diagram
        """
        self.data_dir = data_dir or Path.home() / ".openhelm" / "weather" / "routing"
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.polar = polar or PolarDiagram.default_cruiser()
        self.current_forecast: Optional[GRIBForecast] = None
        self.logger = logging.getLogger(__name__ + ".PassageRouter")

    def set_forecast(self, forecast: GRIBForecast) -> None:
        """Set the weather forecast to use for routing."""
        self.current_forecast = forecast

    def set_polar(self, polar: PolarDiagram) -> None:
        """Set the boat polar diagram."""
        self.polar = polar

    def load_polar(self, filepath: Path) -> bool:
        """Load polar diagram from file."""
        try:
            self.polar = PolarDiagram.load(filepath)
            self.logger.info(f"Loaded polar: {self.polar.name}")
            return True
        except Exception as e:
            self.logger.error(f"Failed to load polar: {e}")
            return False

    def calculate_optimal_route(
        self,
        start_lat: float,
        start_lon: float,
        end_lat: float,
        end_lon: float,
        departure_time: Optional[datetime] = None,
        waypoints: Optional[List[Tuple[float, float]]] = None,
    ) -> Optional[Route]:
        """
        Calculate optimal route considering weather.

        Args:
            start_lat: Starting latitude
            start_lon: Starting longitude
            end_lat: Destination latitude
            end_lon: Destination longitude
            departure_time: Departure time (default: now)
            waypoints: Optional intermediate waypoints

        Returns:
            Optimal route
        """
        if not self.current_forecast:
            self.logger.error("No forecast loaded")
            return None

        departure_time = departure_time or datetime.now(timezone.utc)

        router = IsochromeRouter(
            polar=self.polar,
            forecast=self.current_forecast,
        )

        if waypoints:
            # Route through waypoints
            full_route = None
            current_lat, current_lon = start_lat, start_lon
            current_time = departure_time

            all_points = waypoints + [(end_lat, end_lon)]

            for wp_lat, wp_lon in all_points:
                segment = router.calculate_route(
                    current_lat, current_lon,
                    wp_lat, wp_lon,
                    current_time,
                )

                if segment is None:
                    return None

                if full_route is None:
                    full_route = segment
                else:
                    # Append segment
                    full_route.points.extend(segment.points[1:])
                    full_route.total_distance += segment.total_distance
                    full_route.sailing_distance += segment.sailing_distance
                    full_route.motoring_distance += segment.motoring_distance
                    full_route.duration_hours += segment.duration_hours
                    full_route.max_wind = max(full_route.max_wind, segment.max_wind)
                    full_route.max_waves = max(full_route.max_waves, segment.max_waves)
                    full_route.warnings.extend(segment.warnings)
                    full_route.arrival_time = segment.arrival_time

                current_lat, current_lon = wp_lat, wp_lon
                current_time = segment.arrival_time

            if full_route:
                full_route.avg_speed = (
                    full_route.total_distance / full_route.duration_hours
                    if full_route.duration_hours > 0 else 0
                )

            return full_route

        else:
            return router.calculate_route(
                start_lat, start_lon,
                end_lat, end_lon,
                departure_time,
            )

    def calculate_rhumb_line_route(
        self,
        start_lat: float,
        start_lon: float,
        end_lat: float,
        end_lon: float,
        departure_time: Optional[datetime] = None,
    ) -> Route:
        """
        Calculate simple rhumb line (constant heading) route.

        Useful for comparison with optimal route.
        """
        departure_time = departure_time or datetime.now(timezone.utc)

        distance = haversine_distance(start_lat, start_lon, end_lat, end_lon)
        bearing = calculate_bearing(start_lat, start_lon, end_lat, end_lon)

        # Estimate with average speed
        avg_speed = 5.5  # knots
        duration_hours = distance / avg_speed

        arrival_time = departure_time + timedelta(hours=duration_hours)

        # Generate points along route
        points = []
        num_points = max(int(duration_hours / 4), 10)

        for i in range(num_points + 1):
            fraction = i / num_points
            point_distance = distance * fraction
            lat, lon = destination_point(start_lat, start_lon, bearing, point_distance)
            time = departure_time + timedelta(hours=duration_hours * fraction)

            # Get weather at this point
            weather = None
            if self.current_forecast:
                weather = self.current_forecast.get_data_at_position(lat, lon, time)

            tws = weather.wind_speed if weather and weather.wind_speed else 10.0
            twd = weather.wind_direction if weather and weather.wind_direction else 0.0
            wave_height = weather.wave_height if weather and weather.wave_height else 0.0

            twa = calculate_twa(bearing, twd)
            boat_speed = self.polar.get_boat_speed(tws, twa)

            points.append(RoutePoint(
                lat=lat,
                lon=lon,
                time=time,
                speed=boat_speed,
                heading=bearing,
                twa=twa,
                tws=tws,
                twd=twd,
                wave_height=wave_height,
                distance_remaining=distance * (1 - fraction),
            ))

        return Route(
            start_lat=start_lat,
            start_lon=start_lon,
            end_lat=end_lat,
            end_lon=end_lon,
            departure_time=departure_time,
            arrival_time=arrival_time,
            points=points,
            total_distance=distance,
            sailing_distance=distance,
            motoring_distance=0.0,
            duration_hours=duration_hours,
            avg_speed=avg_speed,
            max_wind=max(p.tws for p in points) if points else 0,
            max_waves=max(p.wave_height for p in points) if points else 0,
        )

    def find_weather_windows(
        self,
        lat: float,
        lon: float,
        destination_bearing: float,
    ) -> List[WeatherWindow]:
        """Find favorable weather windows for departure."""
        if not self.current_forecast:
            return []

        finder = WeatherWindowFinder(self.current_forecast, self.polar)
        return finder.find_windows(lat, lon, destination_bearing)

    def compare_departure_times(
        self,
        start_lat: float,
        start_lon: float,
        end_lat: float,
        end_lon: float,
        departure_times: List[datetime],
    ) -> List[Dict[str, Any]]:
        """
        Compare routes for different departure times.

        Useful for finding optimal departure window.
        """
        results = []

        for departure in departure_times:
            route = self.calculate_optimal_route(
                start_lat, start_lon,
                end_lat, end_lon,
                departure,
            )

            if route:
                results.append({
                    'departure_time': departure.isoformat(),
                    'arrival_time': route.arrival_time.isoformat(),
                    'duration_hours': route.duration_hours,
                    'distance': route.total_distance,
                    'avg_speed': route.avg_speed,
                    'max_wind': route.max_wind,
                    'max_waves': route.max_waves,
                    'warnings': route.warnings,
                })

        # Sort by duration
        results.sort(key=lambda r: r['duration_hours'])

        return results

    def save_route(self, route: Route, filename: str) -> Path:
        """Save route to file."""
        filepath = self.data_dir / f"{filename}.json"

        with open(filepath, 'w') as f:
            json.dump(route.to_dict(), f, indent=2)

        self.logger.info(f"Route saved to {filepath}")
        return filepath

    def load_route(self, filename: str) -> Optional[Route]:
        """Load route from file."""
        filepath = self.data_dir / f"{filename}.json"

        if not filepath.exists():
            return None

        try:
            with open(filepath, 'r') as f:
                data = json.load(f)

            route = Route(
                start_lat=data['start']['lat'],
                start_lon=data['start']['lon'],
                end_lat=data['end']['lat'],
                end_lon=data['end']['lon'],
                departure_time=datetime.fromisoformat(data['departure_time']),
                arrival_time=datetime.fromisoformat(data['arrival_time']),
                total_distance=data['total_distance'],
                sailing_distance=data['sailing_distance'],
                motoring_distance=data['motoring_distance'],
                duration_hours=data['duration_hours'],
                avg_speed=data['avg_speed'],
                max_wind=data['max_wind'],
                max_waves=data['max_waves'],
                warnings=data.get('warnings', []),
            )

            route.points = [
                RoutePoint(
                    lat=p['lat'],
                    lon=p['lon'],
                    time=datetime.fromisoformat(p['time']),
                    speed=p['speed'],
                    heading=p['heading'],
                    twa=p['twa'],
                    tws=p['tws'],
                    twd=p['twd'],
                    wave_height=p.get('wave_height', 0),
                )
                for p in data['points']
            ]

            return route

        except Exception as e:
            self.logger.error(f"Error loading route: {e}")
            return None
