"""
OpenHelm Autopilot Module

Integration with PyPilot and the OpenHelm PyPilot Controller HAT.
Provides high-level autopilot control with Signal K integration.
"""

from .controller import AutopilotController, MotorType, AutopilotMode
from .compass import CompassCalibration, HeadingSource
from .route import RouteFollower, Waypoint
from .gain import GainProfile, AdaptiveGain

__all__ = [
    'AutopilotController',
    'MotorType',
    'AutopilotMode',
    'CompassCalibration',
    'HeadingSource',
    'RouteFollower',
    'Waypoint',
    'GainProfile',
    'AdaptiveGain',
]
