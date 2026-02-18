"""
Route Following for Autopilot

Handles waypoint navigation and cross-track error calculation.
"""

import asyncio
import logging
import math
from dataclasses import dataclass
from typing import Optional, List, Callable
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class Waypoint:
    """Navigation waypoint"""
    name: str
    latitude: float      # Degrees
    longitude: float     # Degrees
    radius: float = 0.1  # Arrival radius in nautical miles

    def __str__(self):
        lat_dir = 'N' if self.latitude >= 0 else 'S'
        lon_dir = 'E' if self.longitude >= 0 else 'W'
        return f"{self.name}: {abs(self.latitude):.4f}°{lat_dir} {abs(self.longitude):.4f}°{lon_dir}"


@dataclass
class RouteProgress:
    """Current route progress information"""
    active_waypoint: Optional[Waypoint]
    next_waypoint: Optional[Waypoint]
    bearing_to_waypoint: float      # True bearing (degrees)
    distance_to_waypoint: float     # Nautical miles
    cross_track_error: float        # Nautical miles (positive = right of track)
    bearing_track: float            # Original track bearing
    velocity_made_good: float       # Knots towards waypoint
    time_to_waypoint: Optional[float]  # Hours
    waypoints_remaining: int


class RouteFollower:
    """
    Route following with cross-track error calculation.

    Calculates the steering command needed to follow a route
    of waypoints with cross-track error correction.

    Usage:
        route = RouteFollower()
        route.set_position_source(lambda: (lat, lon))

        # Add waypoints
        route.add_waypoint(Waypoint("Start", 42.0, -70.0))
        route.add_waypoint(Waypoint("Mark 1", 42.1, -70.1))
        route.add_waypoint(Waypoint("Finish", 42.2, -70.0))

        # Start route
        route.start()

        # In control loop:
        progress = route.update()
        heading_command = progress.bearing_to_waypoint + xte_correction
    """

    # Earth radius in nautical miles
    EARTH_RADIUS_NM = 3440.065

    def __init__(self):
        self._waypoints: List[Waypoint] = []
        self._current_index = 0
        self._active = False

        # Position source
        self._position_callback: Optional[Callable[[], tuple]] = None
        self._speed_callback: Optional[Callable[[], float]] = None
        self._heading_callback: Optional[Callable[[], float]] = None

        # Track history
        self._last_position: Optional[tuple] = None
        self._track_start: Optional[tuple] = None

        # XTE gain
        self.xte_gain = 30.0  # Degrees correction per NM of XTE
        self.max_xte_correction = 45.0  # Maximum correction angle

    def set_position_source(self, callback: Callable[[], tuple]):
        """Set callback to get current position (lat, lon)"""
        self._position_callback = callback

    def set_speed_source(self, callback: Callable[[], float]):
        """Set callback to get speed over ground (knots)"""
        self._speed_callback = callback

    def set_heading_source(self, callback: Callable[[], float]):
        """Set callback to get current heading"""
        self._heading_callback = callback

    def add_waypoint(self, waypoint: Waypoint):
        """Add waypoint to route"""
        self._waypoints.append(waypoint)

    def clear_waypoints(self):
        """Clear all waypoints"""
        self._waypoints = []
        self._current_index = 0
        self._active = False

    def start(self, from_index: int = 0):
        """Start following route from specified waypoint"""
        if not self._waypoints:
            logger.error("No waypoints in route")
            return

        self._current_index = from_index
        self._active = True

        # Record track start position
        if self._position_callback:
            self._track_start = self._position_callback()

        logger.info(f"Route started, heading to: {self._waypoints[self._current_index]}")

    def stop(self):
        """Stop following route"""
        self._active = False

    def skip_waypoint(self):
        """Skip to next waypoint"""
        if self._current_index < len(self._waypoints) - 1:
            self._current_index += 1

            # Update track start to current position
            if self._position_callback:
                self._track_start = self._position_callback()

            logger.info(f"Skipped to waypoint: {self._waypoints[self._current_index]}")

    def previous_waypoint(self):
        """Go back to previous waypoint"""
        if self._current_index > 0:
            self._current_index -= 1

            if self._position_callback:
                self._track_start = self._position_callback()

            logger.info(f"Returned to waypoint: {self._waypoints[self._current_index]}")

    def update(self) -> Optional[RouteProgress]:
        """Update route progress and check for waypoint arrival"""
        if not self._active or not self._waypoints:
            return None

        if not self._position_callback:
            return None

        try:
            lat, lon = self._position_callback()
        except Exception as e:
            logger.error(f"Failed to get position: {e}")
            return None

        current_wp = self._waypoints[self._current_index]

        # Calculate bearing and distance to waypoint
        bearing = self._calculate_bearing(lat, lon, current_wp.latitude, current_wp.longitude)
        distance = self._calculate_distance(lat, lon, current_wp.latitude, current_wp.longitude)

        # Calculate cross-track error
        xte = 0.0
        track_bearing = bearing

        if self._track_start:
            track_bearing = self._calculate_bearing(
                self._track_start[0], self._track_start[1],
                current_wp.latitude, current_wp.longitude
            )
            xte = self._calculate_xte(
                self._track_start[0], self._track_start[1],
                current_wp.latitude, current_wp.longitude,
                lat, lon
            )

        # Calculate VMG if we have speed
        vmg = 0.0
        if self._speed_callback and self._heading_callback:
            try:
                speed = self._speed_callback()
                heading = self._heading_callback()
                angle_diff = math.radians(bearing - heading)
                vmg = speed * math.cos(angle_diff)
            except Exception:
                pass

        # Calculate time to waypoint
        ttw = None
        if vmg > 0.1:
            ttw = distance / vmg

        # Check for waypoint arrival
        if distance <= current_wp.radius:
            logger.info(f"Arrived at waypoint: {current_wp.name}")

            if self._current_index < len(self._waypoints) - 1:
                # Advance to next waypoint
                self._track_start = (lat, lon)
                self._current_index += 1
                logger.info(f"Proceeding to: {self._waypoints[self._current_index]}")
            else:
                # Route complete
                logger.info("Route complete!")
                self._active = False

        # Get next waypoint if available
        next_wp = None
        if self._current_index < len(self._waypoints) - 1:
            next_wp = self._waypoints[self._current_index + 1]

        return RouteProgress(
            active_waypoint=current_wp,
            next_waypoint=next_wp,
            bearing_to_waypoint=bearing,
            distance_to_waypoint=distance,
            cross_track_error=xte,
            bearing_track=track_bearing,
            velocity_made_good=vmg,
            time_to_waypoint=ttw,
            waypoints_remaining=len(self._waypoints) - self._current_index - 1
        )

    def get_steering_command(self, progress: RouteProgress) -> float:
        """
        Calculate heading command with XTE correction.

        Returns: Heading to steer (degrees true)
        """
        # Base heading is bearing to waypoint
        heading = progress.bearing_to_waypoint

        # Apply XTE correction
        # Positive XTE = right of track = need to steer left
        xte_correction = -progress.cross_track_error * self.xte_gain
        xte_correction = max(min(xte_correction, self.max_xte_correction), -self.max_xte_correction)

        heading = (heading + xte_correction) % 360

        return heading

    def _calculate_bearing(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Calculate initial bearing between two points"""
        lat1_r = math.radians(lat1)
        lat2_r = math.radians(lat2)
        dlon = math.radians(lon2 - lon1)

        x = math.sin(dlon) * math.cos(lat2_r)
        y = math.cos(lat1_r) * math.sin(lat2_r) - math.sin(lat1_r) * math.cos(lat2_r) * math.cos(dlon)

        bearing = math.degrees(math.atan2(x, y))
        return bearing % 360

    def _calculate_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Calculate distance between two points in nautical miles (haversine)"""
        lat1_r = math.radians(lat1)
        lat2_r = math.radians(lat2)
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)

        a = math.sin(dlat/2)**2 + math.cos(lat1_r) * math.cos(lat2_r) * math.sin(dlon/2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

        return self.EARTH_RADIUS_NM * c

    def _calculate_xte(
        self,
        start_lat: float, start_lon: float,
        end_lat: float, end_lon: float,
        pos_lat: float, pos_lon: float
    ) -> float:
        """
        Calculate cross-track error (perpendicular distance from track line).

        Returns: XTE in nautical miles (positive = right of track)
        """
        # Convert to radians
        start_lat_r = math.radians(start_lat)
        start_lon_r = math.radians(start_lon)
        end_lat_r = math.radians(end_lat)
        end_lon_r = math.radians(end_lon)
        pos_lat_r = math.radians(pos_lat)
        pos_lon_r = math.radians(pos_lon)

        # Angular distance from start to position
        d13 = self._calculate_distance(start_lat, start_lon, pos_lat, pos_lon) / self.EARTH_RADIUS_NM

        # Bearing from start to end
        bearing_se = math.radians(self._calculate_bearing(start_lat, start_lon, end_lat, end_lon))

        # Bearing from start to position
        bearing_sp = math.radians(self._calculate_bearing(start_lat, start_lon, pos_lat, pos_lon))

        # Cross-track distance
        xte = math.asin(math.sin(d13) * math.sin(bearing_sp - bearing_se)) * self.EARTH_RADIUS_NM

        return xte

    def get_waypoints(self) -> List[Waypoint]:
        """Get all waypoints"""
        return list(self._waypoints)

    def get_current_waypoint_index(self) -> int:
        """Get current waypoint index"""
        return self._current_index

    def is_active(self) -> bool:
        """Check if route following is active"""
        return self._active
