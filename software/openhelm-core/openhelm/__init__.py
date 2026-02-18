"""
OpenHelm Core Library

A Python library for building marine IoT applications with support for:
- MQTT messaging
- Signal K integration
- Service discovery (mDNS/Avahi)
- Sensor reading (I2C, 1-Wire, ADC)
- Power management (INA3221, load switches)
- Watchdog management
"""

__version__ = "0.1.0"
__author__ = "OpenHelm Team"

from openhelm.config import Config, load_config
from openhelm.mqtt import MQTTClient
from openhelm.signalk import SignalKClient
from openhelm.discovery import ServiceDiscovery, ServiceRegistration
from openhelm.sensors import I2CSensor, OneWireTemperature, ADCReader
from openhelm.power import PowerMonitor, LoadSwitch, ShutdownHandler
from openhelm.watchdog import HardwareWatchdog, ServiceHealthCheck

__all__ = [
    # Version
    "__version__",
    # Config
    "Config",
    "load_config",
    # MQTT
    "MQTTClient",
    # Signal K
    "SignalKClient",
    # Discovery
    "ServiceDiscovery",
    "ServiceRegistration",
    # Sensors
    "I2CSensor",
    "OneWireTemperature",
    "ADCReader",
    # Power
    "PowerMonitor",
    "LoadSwitch",
    "ShutdownHandler",
    # Watchdog
    "HardwareWatchdog",
    "ServiceHealthCheck",
]
