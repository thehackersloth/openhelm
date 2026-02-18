"""
OpenHelm Network Manager
Multi-WAN management with metering, failover, and smart caching.

Supports:
- Long-range WiFi antenna (shore WiFi - priority 1, free)
- Starlink (priority 2, metered/expensive)
- Pi built-in WiFi as WAP (low power)
- Alpha USB WiFi as high-power WAP + firewall
"""

from .manager import NetworkManager, ConnectionType, ConnectionStatus
from .metering import BandwidthMeter, UsageTracker
from .failover import FailoverController
from .cache import OfflineCache, CachePolicy
from .firewall import Firewall, FirewallRule

__all__ = [
    'NetworkManager',
    'ConnectionType',
    'ConnectionStatus',
    'BandwidthMeter',
    'UsageTracker',
    'FailoverController',
    'OfflineCache',
    'CachePolicy',
    'Firewall',
    'FirewallRule',
]
