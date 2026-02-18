"""
OpenHelm Satellite Communication System.

Provides comprehensive satellite communication capabilities for offshore operation:
- Iridium GO integration (SMS, email, position reporting)
- Offshore email gateway with compression
- Position tracking and reporting
- Weather data requests via satellite
- Starlink management

All modules support COMPLETELY OFFLINE operation with message queuing
for when connectivity returns.
"""

from .base import (
    SatcomProvider,
    ConnectionStatus,
    Message,
    MessageQueue,
    CompressionEngine,
)
from .iridium import IridiumGO
from .email import OffshoreEmailGateway
from .tracking import PositionTracker
from .weather_request import WeatherRequestManager
from .starlink import StarlinkManager

__all__ = [
    # Base classes
    "SatcomProvider",
    "ConnectionStatus",
    "Message",
    "MessageQueue",
    "CompressionEngine",
    # Providers
    "IridiumGO",
    "OffshoreEmailGateway",
    "PositionTracker",
    "WeatherRequestManager",
    "StarlinkManager",
]

__version__ = "1.0.0"
