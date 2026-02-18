"""
OpenHelm Engine Monitoring Module

Universal engine monitoring for marine diesels.
Supports NMEA 2000, legacy analog senders, and custom calibration.
"""

from .monitor import EngineMonitor, EngineData, EngineAlarm
from .profile import EngineProfile, SensorCalibration, BUILTIN_PROFILES
from .sender import SenderType, TemperatureSender, PressureSender, FuelSender
from .hours import EngineHoursTracker

__all__ = [
    'EngineMonitor',
    'EngineData',
    'EngineAlarm',
    'EngineProfile',
    'SensorCalibration',
    'BUILTIN_PROFILES',
    'SenderType',
    'TemperatureSender',
    'PressureSender',
    'FuelSender',
    'EngineHoursTracker',
]
