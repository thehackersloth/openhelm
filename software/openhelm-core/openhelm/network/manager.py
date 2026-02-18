"""
Network Manager - Multi-WAN with smart failover and metering.

Manages:
- Shore WiFi via long-range antenna (wlan1) - FREE, priority 1
- Starlink ethernet (eth1) - METERED, priority 2
- Pi built-in WiFi as WAP (wlan0) - low power mode
- Alpha USB WiFi as WAP (wlan2) - high power, firewall
"""

import asyncio
import logging
import subprocess
import json
import time
from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Callable
from pathlib import Path

logger = logging.getLogger(__name__)


class ConnectionType(Enum):
    """Types of network connections."""
    SHORE_WIFI = "shore_wifi"      # Long-range antenna to shore WiFi
    STARLINK = "starlink"          # Starlink satellite
    CELLULAR = "cellular"          # LTE/5G modem
    ETHERNET = "ethernet"          # Wired ethernet
    OFFLINE = "offline"            # No connection


class ConnectionStatus(Enum):
    """Connection status states."""
    CONNECTED = "connected"
    CONNECTING = "connecting"
    DISCONNECTED = "disconnected"
    FAILED = "failed"
    DISABLED = "disabled"


@dataclass
class NetworkInterface:
    """Represents a network interface."""
    name: str
    type: ConnectionType
    priority: int  # Lower = higher priority
    metered: bool = False
    cost_per_gb: float = 0.0  # Cost in currency per GB
    monthly_cap_gb: float = 0.0  # 0 = unlimited
    enabled: bool = True
    status: ConnectionStatus = ConnectionStatus.DISCONNECTED
    ip_address: Optional[str] = None
    gateway: Optional[str] = None
    signal_strength: Optional[int] = None  # dBm for WiFi
    ssid: Optional[str] = None
    bytes_today: int = 0
    bytes_month: int = 0
    last_check: float = 0


@dataclass
class WAPConfig:
    """Wireless Access Point configuration."""
    interface: str
    ssid: str = "OpenHelm"
    password: str = "sailsafe"
    channel: int = 6
    hidden: bool = False
    enabled: bool = True
    high_power: bool = False  # Use Alpha card high-power mode


class NetworkManager:
    """
    Smart multi-WAN network manager.

    Features:
    - Automatic failover between connections
    - Bandwidth metering for expensive connections (Starlink)
    - Shore WiFi prioritization (free!)
    - Dual WAP support (low power Pi WiFi + high power Alpha)
    - Offline caching for critical data
    - Firewall management
    """

    def __init__(
        self,
        config_path: str = "/etc/openhelm/network.yml",
        mqtt_client = None,
    ):
        self.config_path = Path(config_path)
        self.mqtt_client = mqtt_client

        # Default interface configuration
        self.interfaces: Dict[str, NetworkInterface] = {
            # Shore WiFi - long range antenna (priority 1, FREE)
            "wlan1": NetworkInterface(
                name="wlan1",
                type=ConnectionType.SHORE_WIFI,
                priority=1,
                metered=False,
                cost_per_gb=0.0,
            ),
            # Starlink - metered satellite (priority 2)
            "eth1": NetworkInterface(
                name="eth1",
                type=ConnectionType.STARLINK,
                priority=2,
                metered=True,
                cost_per_gb=0.50,  # $0.50/GB estimate
                monthly_cap_gb=100,  # 100GB soft cap
            ),
        }

        # WAP configurations
        self.waps: Dict[str, WAPConfig] = {
            # Pi built-in WiFi - low power WAP
            "wlan0": WAPConfig(
                interface="wlan0",
                ssid="OpenHelm",
                high_power=False,
            ),
            # Alpha USB - high power WAP with firewall
            "wlan2": WAPConfig(
                interface="wlan2",
                ssid="OpenHelm-Deck",
                high_power=True,
            ),
        }

        self.active_interface: Optional[str] = None
        self.active_wap: Optional[str] = None
        self.running = False
        self.callbacks: List[Callable] = []

        # Metering state
        self.metering_enabled = True
        self.block_expensive_when_free_available = True

        # Statistics
        self.stats = {
            "failovers": 0,
            "shore_wifi_time": 0,
            "starlink_time": 0,
            "bytes_saved": 0,  # Bytes not sent over metered connection
        }

    async def initialize(self):
        """Initialize the network manager."""
        logger.info("Initializing network manager")

        # Load saved configuration
        await self._load_config()

        # Detect available interfaces
        await self._detect_interfaces()

        # Start monitoring
        self.running = True
        asyncio.create_task(self._monitor_loop())

        logger.info(f"Network manager initialized with {len(self.interfaces)} interfaces")

    async def _load_config(self):
        """Load configuration from file."""
        if not self.config_path.exists():
            return

        try:
            import yaml
            with open(self.config_path) as f:
                config = yaml.safe_load(f)

            # Apply interface configs
            for name, iface_config in config.get("interfaces", {}).items():
                if name in self.interfaces:
                    iface = self.interfaces[name]
                    iface.priority = iface_config.get("priority", iface.priority)
                    iface.metered = iface_config.get("metered", iface.metered)
                    iface.cost_per_gb = iface_config.get("cost_per_gb", iface.cost_per_gb)
                    iface.monthly_cap_gb = iface_config.get("monthly_cap_gb", iface.monthly_cap_gb)
                    iface.enabled = iface_config.get("enabled", iface.enabled)

            # Apply WAP configs
            for name, wap_config in config.get("waps", {}).items():
                if name in self.waps:
                    wap = self.waps[name]
                    wap.ssid = wap_config.get("ssid", wap.ssid)
                    wap.password = wap_config.get("password", wap.password)
                    wap.channel = wap_config.get("channel", wap.channel)
                    wap.enabled = wap_config.get("enabled", wap.enabled)

        except Exception as e:
            logger.error(f"Failed to load config: {e}")

    async def _detect_interfaces(self):
        """Detect available network interfaces."""
        try:
            result = subprocess.run(
                ["ip", "-j", "link", "show"],
                capture_output=True, text=True, timeout=5
            )
            links = json.loads(result.stdout)

            available = {link["ifname"] for link in links if link.get("operstate") != "DOWN"}

            for name, iface in self.interfaces.items():
                if name not in available:
                    iface.status = ConnectionStatus.DISABLED
                    logger.info(f"Interface {name} not available")

        except Exception as e:
            logger.warning(f"Failed to detect interfaces: {e}")

    async def _monitor_loop(self):
        """Main monitoring loop."""
        while self.running:
            try:
                await self._check_connections()
                await self._update_metrics()
                await self._handle_failover()
                await self._publish_status()

            except Exception as e:
                logger.error(f"Monitor error: {e}")

            await asyncio.sleep(5)

    async def _check_connections(self):
        """Check status of all connections."""
        for name, iface in self.interfaces.items():
            if not iface.enabled:
                continue

            try:
                # Check if interface is up
                result = subprocess.run(
                    ["ip", "-j", "addr", "show", name],
                    capture_output=True, text=True, timeout=5
                )

                if result.returncode != 0:
                    iface.status = ConnectionStatus.DISCONNECTED
                    continue

                data = json.loads(result.stdout)
                if not data:
                    iface.status = ConnectionStatus.DISCONNECTED
                    continue

                # Extract IP address
                for addr_info in data[0].get("addr_info", []):
                    if addr_info.get("family") == "inet":
                        iface.ip_address = addr_info.get("local")
                        break

                # For WiFi, get signal strength
                if iface.type == ConnectionType.SHORE_WIFI:
                    await self._check_wifi_signal(iface)

                # Check internet connectivity
                if await self._check_connectivity(name):
                    iface.status = ConnectionStatus.CONNECTED
                else:
                    iface.status = ConnectionStatus.DISCONNECTED

                iface.last_check = time.time()

            except Exception as e:
                logger.debug(f"Error checking {name}: {e}")
                iface.status = ConnectionStatus.FAILED

    async def _check_wifi_signal(self, iface: NetworkInterface):
        """Check WiFi signal strength and SSID."""
        try:
            result = subprocess.run(
                ["iw", iface.name, "link"],
                capture_output=True, text=True, timeout=5
            )

            for line in result.stdout.split("\n"):
                if "SSID:" in line:
                    iface.ssid = line.split("SSID:")[1].strip()
                elif "signal:" in line:
                    # Parse signal like "-65 dBm"
                    sig = line.split("signal:")[1].strip().split()[0]
                    iface.signal_strength = int(sig)

        except Exception as e:
            logger.debug(f"WiFi signal check failed: {e}")

    async def _check_connectivity(self, interface: str) -> bool:
        """Check internet connectivity through specific interface."""
        try:
            # Ping through specific interface
            result = subprocess.run(
                ["ping", "-c", "1", "-W", "3", "-I", interface, "8.8.8.8"],
                capture_output=True, timeout=5
            )
            return result.returncode == 0
        except:
            return False

    async def _update_metrics(self):
        """Update bandwidth metrics for each interface."""
        try:
            result = subprocess.run(
                ["cat", "/proc/net/dev"],
                capture_output=True, text=True, timeout=5
            )

            for line in result.stdout.split("\n"):
                for name, iface in self.interfaces.items():
                    if f"{name}:" in line:
                        parts = line.split()
                        # Bytes received + transmitted
                        rx = int(parts[1])
                        tx = int(parts[9])
                        # This is cumulative, need to track delta

        except Exception as e:
            logger.debug(f"Metrics update failed: {e}")

    async def _handle_failover(self):
        """Handle automatic failover between connections."""
        # Get connected interfaces sorted by priority
        connected = [
            (name, iface) for name, iface in self.interfaces.items()
            if iface.status == ConnectionStatus.CONNECTED and iface.enabled
        ]
        connected.sort(key=lambda x: x[1].priority)

        if not connected:
            if self.active_interface:
                logger.warning("All connections lost!")
                self.active_interface = None
                await self._notify_callbacks("offline", None)
            return

        best_name, best_iface = connected[0]

        # Check if we should switch
        if self.active_interface != best_name:
            old = self.active_interface
            self.active_interface = best_name

            logger.info(f"Switching from {old} to {best_name} ({best_iface.type.value})")
            self.stats["failovers"] += 1

            # Update routing
            await self._set_default_route(best_name, best_iface.gateway)

            # Notify callbacks
            await self._notify_callbacks("failover", {
                "old": old,
                "new": best_name,
                "type": best_iface.type.value,
                "metered": best_iface.metered,
            })

    async def _set_default_route(self, interface: str, gateway: Optional[str]):
        """Set the default route to use specific interface."""
        try:
            # Remove existing default route
            subprocess.run(["ip", "route", "del", "default"], capture_output=True)

            # Add new default route
            if gateway:
                subprocess.run([
                    "ip", "route", "add", "default",
                    "via", gateway, "dev", interface
                ], capture_output=True)
            else:
                subprocess.run([
                    "ip", "route", "add", "default", "dev", interface
                ], capture_output=True)

            logger.info(f"Default route set to {interface}")

        except Exception as e:
            logger.error(f"Failed to set route: {e}")

    async def _notify_callbacks(self, event: str, data):
        """Notify registered callbacks."""
        for callback in self.callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(event, data)
                else:
                    callback(event, data)
            except Exception as e:
                logger.error(f"Callback error: {e}")

    async def _publish_status(self):
        """Publish status to MQTT."""
        if not self.mqtt_client:
            return

        status = {
            "timestamp": time.time(),
            "active_interface": self.active_interface,
            "interfaces": {
                name: {
                    "type": iface.type.value,
                    "status": iface.status.value,
                    "metered": iface.metered,
                    "ip": iface.ip_address,
                    "signal": iface.signal_strength,
                    "ssid": iface.ssid,
                }
                for name, iface in self.interfaces.items()
            },
            "waps": {
                name: {
                    "ssid": wap.ssid,
                    "enabled": wap.enabled,
                    "high_power": wap.high_power,
                }
                for name, wap in self.waps.items()
            },
            "stats": self.stats,
        }

        await self.mqtt_client.publish(
            "openhelm/network/status",
            json.dumps(status),
            retain=True
        )

    # === Public API ===

    def register_callback(self, callback: Callable):
        """Register a callback for network events."""
        self.callbacks.append(callback)

    async def scan_wifi_networks(self, interface: str = "wlan1") -> List[dict]:
        """Scan for available WiFi networks."""
        try:
            result = subprocess.run(
                ["iw", interface, "scan"],
                capture_output=True, text=True, timeout=30
            )

            networks = []
            current = {}

            for line in result.stdout.split("\n"):
                if "BSS " in line:
                    if current:
                        networks.append(current)
                    current = {"bssid": line.split("BSS ")[1].split("(")[0].strip()}
                elif "SSID:" in line:
                    current["ssid"] = line.split("SSID:")[1].strip()
                elif "signal:" in line:
                    sig = line.split("signal:")[1].strip().split()[0]
                    current["signal"] = int(float(sig))
                elif "freq:" in line:
                    current["frequency"] = int(line.split("freq:")[1].strip())

            if current:
                networks.append(current)

            return networks

        except Exception as e:
            logger.error(f"WiFi scan failed: {e}")
            return []

    async def connect_wifi(
        self,
        interface: str,
        ssid: str,
        password: Optional[str] = None,
    ) -> bool:
        """Connect to a WiFi network."""
        try:
            # Generate wpa_supplicant config
            config = f'network={{\n    ssid="{ssid}"\n'
            if password:
                config += f'    psk="{password}"\n'
            else:
                config += '    key_mgmt=NONE\n'
            config += '}\n'

            config_path = f"/tmp/wpa_{interface}.conf"
            with open(config_path, "w") as f:
                f.write(config)

            # Connect using wpa_supplicant
            subprocess.run(["killall", "-9", "wpa_supplicant"], capture_output=True)
            subprocess.run([
                "wpa_supplicant", "-B",
                "-i", interface,
                "-c", config_path,
            ], capture_output=True)

            # Get DHCP lease
            subprocess.run(["dhclient", interface], capture_output=True, timeout=30)

            logger.info(f"Connected to {ssid} on {interface}")
            return True

        except Exception as e:
            logger.error(f"WiFi connection failed: {e}")
            return False

    async def start_wap(self, interface: str = "wlan0") -> bool:
        """Start wireless access point."""
        if interface not in self.waps:
            logger.error(f"Unknown WAP interface: {interface}")
            return False

        wap = self.waps[interface]

        try:
            # Create hostapd config
            config = f"""interface={interface}
driver=nl80211
ssid={wap.ssid}
hw_mode=g
channel={wap.channel}
wmm_enabled=0
macaddr_acl=0
auth_algs=1
ignore_broadcast_ssid={'1' if wap.hidden else '0'}
wpa=2
wpa_passphrase={wap.password}
wpa_key_mgmt=WPA-PSK
rsn_pairwise=CCMP
"""
            if wap.high_power:
                # Enable high-power mode for Alpha card
                config += "ieee80211n=1\n"
                config += "ht_capab=[HT40+][SHORT-GI-40]\n"

            config_path = f"/tmp/hostapd_{interface}.conf"
            with open(config_path, "w") as f:
                f.write(config)

            # Start hostapd
            subprocess.run([
                "hostapd", "-B", config_path
            ], capture_output=True)

            # Configure interface IP
            subprocess.run([
                "ip", "addr", "add", "192.168.4.1/24", "dev", interface
            ], capture_output=True)

            self.active_wap = interface
            logger.info(f"WAP started on {interface} (SSID: {wap.ssid})")
            return True

        except Exception as e:
            logger.error(f"Failed to start WAP: {e}")
            return False

    async def stop_wap(self, interface: str = "wlan0"):
        """Stop wireless access point."""
        try:
            subprocess.run(["killall", "hostapd"], capture_output=True)
            subprocess.run(["ip", "addr", "flush", "dev", interface], capture_output=True)

            if self.active_wap == interface:
                self.active_wap = None

            logger.info(f"WAP stopped on {interface}")

        except Exception as e:
            logger.error(f"Failed to stop WAP: {e}")

    def is_metered(self) -> bool:
        """Check if current connection is metered."""
        if not self.active_interface:
            return False
        return self.interfaces[self.active_interface].metered

    def get_usage_today_mb(self) -> float:
        """Get data usage today in MB."""
        if not self.active_interface:
            return 0
        return self.interfaces[self.active_interface].bytes_today / (1024 * 1024)

    def get_usage_month_mb(self) -> float:
        """Get data usage this month in MB."""
        if not self.active_interface:
            return 0
        return self.interfaces[self.active_interface].bytes_month / (1024 * 1024)

    def get_status(self) -> dict:
        """Get current network status."""
        return {
            "active": self.active_interface,
            "metered": self.is_metered(),
            "interfaces": {
                name: {
                    "type": iface.type.value,
                    "status": iface.status.value,
                    "metered": iface.metered,
                    "signal": iface.signal_strength,
                    "ssid": iface.ssid,
                }
                for name, iface in self.interfaces.items()
            },
        }

    async def shutdown(self):
        """Shutdown the network manager."""
        self.running = False
        logger.info("Network manager shutdown")
