"""
Configuration loading from YAML files and environment variables.

Supports hierarchical configuration with environment variable overrides.
"""

import os
import logging
from pathlib import Path
from typing import Any, Dict, Optional, Union
from dataclasses import dataclass, field

import yaml

logger = logging.getLogger(__name__)

# Default configuration paths
DEFAULT_CONFIG_PATHS = [
    Path("/etc/openhelm/config.yaml"),
    Path("/etc/openhelm/config.yml"),
    Path.home() / ".config/openhelm/config.yaml",
    Path.home() / ".config/openhelm/config.yml",
    Path("config.yaml"),
    Path("config.yml"),
]

# Environment variable prefix
ENV_PREFIX = "OPENHELM_"


@dataclass
class MQTTConfig:
    """MQTT broker configuration."""
    host: str = "localhost"
    port: int = 1883
    username: Optional[str] = None
    password: Optional[str] = None
    client_id: Optional[str] = None
    keepalive: int = 60
    tls: bool = False
    tls_ca_certs: Optional[str] = None
    tls_certfile: Optional[str] = None
    tls_keyfile: Optional[str] = None
    topic_prefix: str = "openhelm"


@dataclass
class SignalKConfig:
    """Signal K server configuration."""
    host: str = "localhost"
    port: int = 3000
    use_ssl: bool = False
    token: Optional[str] = None
    self_id: str = "vessels.self"


@dataclass
class DiscoveryConfig:
    """Service discovery configuration."""
    enabled: bool = True
    service_name: Optional[str] = None
    service_type: str = "_openhelm._tcp.local."
    port: int = 8080
    properties: Dict[str, str] = field(default_factory=dict)


@dataclass
class SensorConfig:
    """Sensor configuration."""
    i2c_bus: int = 1
    one_wire_path: str = "/sys/bus/w1/devices"
    poll_interval: float = 1.0


@dataclass
class PowerConfig:
    """Power HAT configuration."""
    ina3221_address: int = 0x40
    load_switch_pins: Dict[str, int] = field(default_factory=dict)
    shutdown_gpio: Optional[int] = None
    low_voltage_threshold: float = 11.5
    critical_voltage_threshold: float = 11.0


@dataclass
class WatchdogConfig:
    """Watchdog configuration."""
    enabled: bool = True
    device: str = "/dev/watchdog"
    timeout: int = 60
    ping_interval: int = 30


@dataclass
class Config:
    """Main OpenHelm configuration."""
    mqtt: MQTTConfig = field(default_factory=MQTTConfig)
    signalk: SignalKConfig = field(default_factory=SignalKConfig)
    discovery: DiscoveryConfig = field(default_factory=DiscoveryConfig)
    sensor: SensorConfig = field(default_factory=SensorConfig)
    power: PowerConfig = field(default_factory=PowerConfig)
    watchdog: WatchdogConfig = field(default_factory=WatchdogConfig)
    node_id: Optional[str] = None
    log_level: str = "INFO"

    def __post_init__(self):
        """Apply environment variable overrides."""
        self._apply_env_overrides()

    def _apply_env_overrides(self):
        """Apply environment variable overrides to configuration."""
        env_mappings = {
            # MQTT
            f"{ENV_PREFIX}MQTT_HOST": ("mqtt", "host"),
            f"{ENV_PREFIX}MQTT_PORT": ("mqtt", "port", int),
            f"{ENV_PREFIX}MQTT_USERNAME": ("mqtt", "username"),
            f"{ENV_PREFIX}MQTT_PASSWORD": ("mqtt", "password"),
            f"{ENV_PREFIX}MQTT_CLIENT_ID": ("mqtt", "client_id"),
            f"{ENV_PREFIX}MQTT_TOPIC_PREFIX": ("mqtt", "topic_prefix"),
            # Signal K
            f"{ENV_PREFIX}SIGNALK_HOST": ("signalk", "host"),
            f"{ENV_PREFIX}SIGNALK_PORT": ("signalk", "port", int),
            f"{ENV_PREFIX}SIGNALK_TOKEN": ("signalk", "token"),
            # Discovery
            f"{ENV_PREFIX}DISCOVERY_ENABLED": ("discovery", "enabled", _parse_bool),
            f"{ENV_PREFIX}SERVICE_NAME": ("discovery", "service_name"),
            # General
            f"{ENV_PREFIX}NODE_ID": ("node_id",),
            f"{ENV_PREFIX}LOG_LEVEL": ("log_level",),
        }

        for env_var, path in env_mappings.items():
            value = os.environ.get(env_var)
            if value is not None:
                self._set_nested(path, value)

    def _set_nested(self, path: tuple, value: Any):
        """Set a nested attribute value."""
        if len(path) == 1:
            setattr(self, path[0], value)
        elif len(path) == 2:
            obj = getattr(self, path[0])
            setattr(obj, path[1], value)
        elif len(path) == 3:
            obj = getattr(self, path[0])
            converter = path[2]
            setattr(obj, path[1], converter(value))


def _parse_bool(value: str) -> bool:
    """Parse a string to boolean."""
    return value.lower() in ("true", "1", "yes", "on")


def _dict_to_dataclass(data: Dict[str, Any], cls: type) -> Any:
    """Convert a dictionary to a dataclass instance."""
    if not data:
        return cls()

    field_names = {f.name for f in cls.__dataclass_fields__.values()}
    filtered_data = {k: v for k, v in data.items() if k in field_names}
    return cls(**filtered_data)


def load_config(
    config_path: Optional[Union[str, Path]] = None,
    config_dict: Optional[Dict[str, Any]] = None
) -> Config:
    """
    Load configuration from YAML file and/or dictionary.

    Environment variables override file/dict values.

    Args:
        config_path: Path to YAML config file. If None, searches default paths.
        config_dict: Dictionary with configuration values.

    Returns:
        Config object with loaded configuration.
    """
    data: Dict[str, Any] = {}

    # Load from file
    if config_path:
        path = Path(config_path)
        if path.exists():
            data = _load_yaml(path)
        else:
            logger.warning(f"Config file not found: {config_path}")
    else:
        # Search default paths
        for default_path in DEFAULT_CONFIG_PATHS:
            if default_path.exists():
                logger.info(f"Loading config from: {default_path}")
                data = _load_yaml(default_path)
                break

    # Merge with provided dictionary
    if config_dict:
        data = _deep_merge(data, config_dict)

    # Build config object
    config = Config(
        mqtt=_dict_to_dataclass(data.get("mqtt", {}), MQTTConfig),
        signalk=_dict_to_dataclass(data.get("signalk", {}), SignalKConfig),
        discovery=_dict_to_dataclass(data.get("discovery", {}), DiscoveryConfig),
        sensor=_dict_to_dataclass(data.get("sensor", {}), SensorConfig),
        power=_dict_to_dataclass(data.get("power", {}), PowerConfig),
        watchdog=_dict_to_dataclass(data.get("watchdog", {}), WatchdogConfig),
        node_id=data.get("node_id"),
        log_level=data.get("log_level", "INFO"),
    )

    return config


def _load_yaml(path: Path) -> Dict[str, Any]:
    """Load YAML file."""
    try:
        with open(path, "r") as f:
            return yaml.safe_load(f) or {}
    except Exception as e:
        logger.error(f"Failed to load YAML file {path}: {e}")
        return {}


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """Deep merge two dictionaries."""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def save_config(config: Config, path: Union[str, Path]) -> None:
    """
    Save configuration to a YAML file.

    Args:
        config: Config object to save.
        path: Path to save the configuration to.
    """
    from dataclasses import asdict

    data = asdict(config)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w") as f:
        yaml.safe_dump(data, f, default_flow_style=False, sort_keys=False)

    logger.info(f"Configuration saved to: {path}")
