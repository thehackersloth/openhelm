"""
Autopilot Gain Profiles and Adaptive Tuning

Manages PID gains for different conditions and provides
automatic gain adaptation based on sea state and boat response.
"""

import asyncio
import logging
import math
from dataclasses import dataclass, field
from typing import Optional, List, Dict
import json

logger = logging.getLogger(__name__)


@dataclass
class GainProfile:
    """
    PID gain profile for specific conditions.

    Attributes:
        name: Profile name (e.g., "calm", "moderate", "heavy")
        kp: Proportional gain
        ki: Integral gain
        kd: Derivative gain
        max_rate: Maximum rudder rate (degrees/second)
        deadband: Heading error deadband (degrees)
        wind_factor: Adjustment for wind mode
    """
    name: str
    kp: float = 1.0
    ki: float = 0.1
    kd: float = 0.5
    max_rate: float = 5.0
    deadband: float = 1.0
    wind_factor: float = 1.0
    description: str = ""

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "kp": self.kp,
            "ki": self.ki,
            "kd": self.kd,
            "max_rate": self.max_rate,
            "deadband": self.deadband,
            "wind_factor": self.wind_factor,
            "description": self.description
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'GainProfile':
        return cls(**data)


# Default profiles for different sea states
DEFAULT_PROFILES = {
    "calm": GainProfile(
        name="calm",
        kp=0.8,
        ki=0.15,
        kd=0.3,
        max_rate=3.0,
        deadband=0.5,
        description="Light winds, calm seas"
    ),
    "moderate": GainProfile(
        name="moderate",
        kp=1.2,
        ki=0.1,
        kd=0.6,
        max_rate=5.0,
        deadband=1.0,
        description="Moderate winds, some waves"
    ),
    "heavy": GainProfile(
        name="heavy",
        kp=1.5,
        ki=0.05,
        kd=0.8,
        max_rate=8.0,
        deadband=2.0,
        description="Strong winds, rough seas"
    ),
    "motor": GainProfile(
        name="motor",
        kp=1.0,
        ki=0.12,
        kd=0.4,
        max_rate=4.0,
        deadband=0.5,
        description="Motoring, no sails"
    ),
    "downwind": GainProfile(
        name="downwind",
        kp=0.6,
        ki=0.08,
        kd=0.4,
        max_rate=3.0,
        deadband=2.0,
        wind_factor=0.8,
        description="Running downwind, gentle steering"
    ),
}


@dataclass
class BoatResponse:
    """Measured boat response characteristics"""
    heading_error: float        # Current heading error
    heading_rate: float         # Rate of heading change (deg/s)
    rudder_position: float      # Current rudder position (-1 to +1)
    rudder_rate: float          # Rate of rudder movement
    roll: float                 # Roll angle
    roll_rate: float            # Roll rate
    timestamp: float


class AdaptiveGain:
    """
    Adaptive gain adjustment based on boat behavior.

    Monitors autopilot performance and adjusts gains to:
    - Reduce hunting (excessive corrections)
    - Improve response to waves
    - Minimize rudder activity (saves energy)
    - Adapt to changing conditions

    Usage:
        adaptive = AdaptiveGain()
        adaptive.set_base_profile(GainProfile.moderate)

        # In control loop:
        gains = adaptive.get_adjusted_gains(boat_response)
    """

    def __init__(self):
        self._base_profile = DEFAULT_PROFILES["moderate"]
        self._current_gains = (
            self._base_profile.kp,
            self._base_profile.ki,
            self._base_profile.kd
        )

        # Performance history
        self._response_history: List[BoatResponse] = []
        self._max_history = 100

        # Adaptation parameters
        self._adaptation_rate = 0.1
        self._enabled = True

        # Performance metrics
        self._avg_heading_error = 0.0
        self._rudder_activity = 0.0
        self._overshoot_count = 0

    def set_base_profile(self, profile: GainProfile):
        """Set the base gain profile"""
        self._base_profile = profile
        self._current_gains = (profile.kp, profile.ki, profile.kd)

    def enable(self, enabled: bool = True):
        """Enable or disable adaptive adjustment"""
        self._enabled = enabled

    def record_response(self, response: BoatResponse):
        """Record boat response for analysis"""
        self._response_history.append(response)

        # Trim history
        if len(self._response_history) > self._max_history:
            self._response_history = self._response_history[-self._max_history:]

        # Update metrics
        self._update_metrics()

    def get_adjusted_gains(self) -> tuple:
        """Get current (possibly adjusted) gains"""
        if not self._enabled or len(self._response_history) < 10:
            return self._current_gains

        kp, ki, kd = self._current_gains

        # Analyze recent performance
        if self._avg_heading_error > 5.0:
            # Large errors - increase proportional
            kp *= (1 + self._adaptation_rate)
        elif self._avg_heading_error < 1.0 and self._rudder_activity > 0.5:
            # Small error but lots of activity - reduce proportional
            kp *= (1 - self._adaptation_rate * 0.5)

        if self._overshoot_count > 5:
            # Overshooting - reduce derivative, increase kd
            ki *= (1 - self._adaptation_rate)
            kd *= (1 + self._adaptation_rate)
            self._overshoot_count = 0

        # Clamp gains to reasonable range
        kp = max(0.2, min(3.0, kp))
        ki = max(0.01, min(0.5, ki))
        kd = max(0.1, min(2.0, kd))

        self._current_gains = (kp, ki, kd)
        return self._current_gains

    def _update_metrics(self):
        """Update performance metrics from history"""
        if len(self._response_history) < 2:
            return

        recent = self._response_history[-20:]

        # Average heading error
        errors = [abs(r.heading_error) for r in recent]
        self._avg_heading_error = sum(errors) / len(errors)

        # Rudder activity (average rate of change)
        rudder_changes = []
        for i in range(1, len(recent)):
            dt = recent[i].timestamp - recent[i-1].timestamp
            if dt > 0:
                change = abs(recent[i].rudder_position - recent[i-1].rudder_position) / dt
                rudder_changes.append(change)

        if rudder_changes:
            self._rudder_activity = sum(rudder_changes) / len(rudder_changes)

        # Detect overshoots (sign changes in heading error)
        for i in range(1, len(recent)):
            if recent[i].heading_error * recent[i-1].heading_error < 0:
                # Sign changed - crossed the target
                if abs(recent[i].heading_error) > 2.0:
                    self._overshoot_count += 1

    def get_statistics(self) -> dict:
        """Get current performance statistics"""
        return {
            "avg_heading_error": self._avg_heading_error,
            "rudder_activity": self._rudder_activity,
            "overshoot_count": self._overshoot_count,
            "current_gains": {
                "kp": self._current_gains[0],
                "ki": self._current_gains[1],
                "kd": self._current_gains[2]
            },
            "adaptation_enabled": self._enabled
        }

    def reset(self):
        """Reset adaptation to base profile"""
        self._current_gains = (
            self._base_profile.kp,
            self._base_profile.ki,
            self._base_profile.kd
        )
        self._response_history = []
        self._overshoot_count = 0


class GainManager:
    """
    Manages multiple gain profiles and automatic selection.
    """

    def __init__(self):
        self._profiles: Dict[str, GainProfile] = dict(DEFAULT_PROFILES)
        self._active_profile = "moderate"
        self._auto_select = False
        self._wind_speed_callback = None
        self._wave_height_callback = None

    def add_profile(self, profile: GainProfile):
        """Add or update a gain profile"""
        self._profiles[profile.name] = profile

    def get_profile(self, name: str) -> Optional[GainProfile]:
        """Get a gain profile by name"""
        return self._profiles.get(name)

    def list_profiles(self) -> List[str]:
        """List available profile names"""
        return list(self._profiles.keys())

    def set_active(self, name: str) -> bool:
        """Set the active profile"""
        if name in self._profiles:
            self._active_profile = name
            return True
        return False

    def get_active(self) -> GainProfile:
        """Get the active profile"""
        return self._profiles[self._active_profile]

    def enable_auto_select(
        self,
        wind_callback=None,
        wave_callback=None
    ):
        """
        Enable automatic profile selection based on conditions.

        Args:
            wind_callback: Function returning wind speed (knots)
            wave_callback: Function returning wave height (meters)
        """
        self._auto_select = True
        self._wind_speed_callback = wind_callback
        self._wave_height_callback = wave_callback

    def disable_auto_select(self):
        """Disable automatic profile selection"""
        self._auto_select = False

    def update_auto_select(self) -> str:
        """Update profile based on conditions (call periodically)"""
        if not self._auto_select:
            return self._active_profile

        wind_speed = 0
        wave_height = 0

        if self._wind_speed_callback:
            try:
                wind_speed = self._wind_speed_callback()
            except Exception:
                pass

        if self._wave_height_callback:
            try:
                wave_height = self._wave_height_callback()
            except Exception:
                pass

        # Simple selection logic
        if wind_speed < 10 and wave_height < 0.5:
            new_profile = "calm"
        elif wind_speed < 20 and wave_height < 1.5:
            new_profile = "moderate"
        else:
            new_profile = "heavy"

        if new_profile != self._active_profile:
            logger.info(f"Auto-selecting gain profile: {new_profile}")
            self._active_profile = new_profile

        return self._active_profile

    def save_profiles(self) -> str:
        """Save all profiles to JSON"""
        data = {name: profile.to_dict() for name, profile in self._profiles.items()}
        return json.dumps(data)

    def load_profiles(self, json_data: str):
        """Load profiles from JSON"""
        data = json.loads(json_data)
        for name, profile_dict in data.items():
            self._profiles[name] = GainProfile.from_dict(profile_dict)
