"""
OpenHelm HF Radio and Winlink Integration.

Provides comprehensive HF radio capabilities for offshore communication:
- Winlink email gateway (Pactor, VARA HF/FM)
- HF weatherfax reception and decoding
- SSB net schedules and check-in logging
- HF propagation prediction
- Frequency database and coast stations

All modules support COMPLETELY OFFLINE operation with scheduling
and automatic propagation-based optimization.
"""

from .winlink import (
    WinlinkGateway,
    ModemType,
    WinlinkMessage,
    WinlinkSession,
    PropagationScheduler,
)
from .weatherfax import (
    WeatherfaxDecoder,
    FaxSchedule,
    FaxArchive,
    FaxImageProcessor,
)
from .nets import (
    NetDatabase,
    NetSchedule,
    NetCheckIn,
    NetReminder,
)
from .propagation import (
    PropagationPredictor,
    SolarConditions,
    BandConditions,
    GreyLineCalculator,
)
from .frequencies import (
    FrequencyDatabase,
    CoastStation,
    WeatherBroadcast,
    BandPlan,
)

__all__ = [
    # Winlink
    "WinlinkGateway",
    "ModemType",
    "WinlinkMessage",
    "WinlinkSession",
    "PropagationScheduler",
    # Weatherfax
    "WeatherfaxDecoder",
    "FaxSchedule",
    "FaxArchive",
    "FaxImageProcessor",
    # Nets
    "NetDatabase",
    "NetSchedule",
    "NetCheckIn",
    "NetReminder",
    # Propagation
    "PropagationPredictor",
    "SolarConditions",
    "BandConditions",
    "GreyLineCalculator",
    # Frequencies
    "FrequencyDatabase",
    "CoastStation",
    "WeatherBroadcast",
    "BandPlan",
]

__version__ = "1.0.0"
