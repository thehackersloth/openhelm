"""
WAN Manager for OpenHelm Smart Network.

Multi-WAN failover with priority-based switching, connection quality monitoring,
and automatic failover between shore WiFi and Starlink.
"""

import asyncio
import logging
import subprocess
import time
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
import threading

logger = logging.getLogger(__name__)


class WANState(Enum):
    """WAN connection states."""
    UNKNOWN = "unknown"
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    DEGRADED = "degraded"
    DISABLED = "disabled"


class WANType(Enum):
    """WAN connection types."""
    WIFI = "wifi"
    ETHERNET = "ethernet"
    CELLULAR = "cellular"
    STARLINK = "starlink"


@dataclass
class ConnectionQuality:
    """Connection quality metrics."""
    latency_ms: float = 0.0
    jitter_ms: float = 0.0
    packet_loss_percent: float = 0.0
    download_speed_mbps: float = 0.0
    upload_speed_mbps: float = 0.0
    signal_strength_dbm: Optional[int] = None
    last_check: float = field(default_factory=time.time)

    @property
    def score(self) -> float:
        """Calculate quality score 0-100."""
        score = 100.0

        # Penalize high latency (ideal < 50ms)
        if self.latency_ms > 50:
            score -= min(30, (self.latency_ms - 50) / 10)

        # Penalize jitter
        score -= min(20, self.jitter_ms / 5)

        # Penalize packet loss heavily
        score -= self.packet_loss_percent * 3

        return max(0, score)


@dataclass
class WANInterface:
    """WAN interface configuration and state."""
    name: str
    interface: str
    wan_type: WANType
    priority: int
    enabled: bool = True
    metered: bool = False
    cost_per_gb: float = 0.0
    ssid: Optional[str] = None
    password: Optional[str] = None
    gateway: Optional[str] = None
    dns_servers: List[str] = field(default_factory=list)
    metric: int = 100

    # Runtime state
    state: WANState = WANState.UNKNOWN
    quality: ConnectionQuality = field(default_factory=ConnectionQuality)
    last_connected: Optional[float] = None
    bytes_sent: int = 0
    bytes_received: int = 0

    def __post_init__(self):
        if not self.dns_servers:
            self.dns_servers = ["8.8.8.8", "1.1.1.1"]


@dataclass
class WANManagerConfig:
    """WAN Manager configuration."""
    check_interval: float = 30.0
    ping_timeout: float = 5.0
    ping_count: int = 3
    ping_targets: List[str] = field(default_factory=lambda: ["8.8.8.8", "1.1.1.1", "9.9.9.9"])
    min_quality_score: float = 30.0
    failover_delay: float = 10.0
    failback_delay: float = 60.0
    interfaces: List[WANInterface] = field(default_factory=list)
    state_file: str = "/var/lib/openhelm/wan_state.json"


class WANManager:
    """
    Multi-WAN failover manager.

    Monitors multiple WAN connections and automatically switches between them
    based on priority and connection quality.
    """

    def __init__(
        self,
        config: WANManagerConfig,
        mqtt_client: Optional[Any] = None,
        on_wan_change: Optional[Callable[[WANInterface, WANInterface], None]] = None,
    ):
        """
        Initialize WAN Manager.

        Args:
            config: WAN manager configuration
            mqtt_client: Optional MQTT client for publishing status
            on_wan_change: Callback when active WAN changes (old, new)
        """
        self.config = config
        self.mqtt = mqtt_client
        self.on_wan_change = on_wan_change

        self.interfaces: Dict[str, WANInterface] = {}
        self.active_wan: Optional[str] = None
        self._running = False
        self._lock = threading.Lock()
        self._check_task: Optional[asyncio.Task] = None

        # Load interfaces from config
        for iface in config.interfaces:
            self.interfaces[iface.name] = iface

        logger.info(f"WANManager initialized with {len(self.interfaces)} interfaces")

    def add_interface(self, interface: WANInterface) -> None:
        """Add a WAN interface."""
        with self._lock:
            self.interfaces[interface.name] = interface
            logger.info(f"Added WAN interface: {interface.name} ({interface.interface})")

    def remove_interface(self, name: str) -> None:
        """Remove a WAN interface."""
        with self._lock:
            if name in self.interfaces:
                del self.interfaces[name]
                if self.active_wan == name:
                    self.active_wan = None
                logger.info(f"Removed WAN interface: {name}")

    def get_active_wan(self) -> Optional[WANInterface]:
        """Get the currently active WAN interface."""
        if self.active_wan and self.active_wan in self.interfaces:
            return self.interfaces[self.active_wan]
        return None

    def get_all_interfaces(self) -> List[WANInterface]:
        """Get all WAN interfaces sorted by priority."""
        return sorted(self.interfaces.values(), key=lambda x: x.priority)

    async def start(self) -> None:
        """Start the WAN manager."""
        self._running = True
        self._check_task = asyncio.create_task(self._monitor_loop())
        logger.info("WAN Manager started")

    async def stop(self) -> None:
        """Stop the WAN manager."""
        self._running = False
        if self._check_task:
            self._check_task.cancel()
            try:
                await self._check_task
            except asyncio.CancelledError:
                pass
        logger.info("WAN Manager stopped")

    async def _monitor_loop(self) -> None:
        """Main monitoring loop."""
        while self._running:
            try:
                await self._check_all_interfaces()
                await self._select_best_wan()
                await self._publish_status()
            except Exception as e:
                logger.error(f"Error in WAN monitor loop: {e}")

            await asyncio.sleep(self.config.check_interval)

    async def _check_all_interfaces(self) -> None:
        """Check connectivity and quality of all interfaces."""
        tasks = []
        for name, iface in self.interfaces.items():
            if iface.enabled:
                tasks.append(self._check_interface(iface))

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _check_interface(self, interface: WANInterface) -> None:
        """Check a single interface's connectivity and quality."""
        try:
            # Check if interface exists and is up
            if not await self._interface_exists(interface.interface):
                interface.state = WANState.DISCONNECTED
                return

            # For WiFi, check if connected to SSID
            if interface.wan_type == WANType.WIFI and interface.ssid:
                if not await self._check_wifi_connected(interface.interface, interface.ssid):
                    interface.state = WANState.DISCONNECTED
                    return

            # Check connectivity via ping
            quality = await self._measure_quality(interface)
            interface.quality = quality

            if quality.packet_loss_percent >= 100:
                interface.state = WANState.DISCONNECTED
            elif quality.packet_loss_percent > 30 or quality.score < self.config.min_quality_score:
                interface.state = WANState.DEGRADED
            else:
                interface.state = WANState.CONNECTED
                interface.last_connected = time.time()

            # Get traffic stats
            await self._update_traffic_stats(interface)

        except Exception as e:
            logger.error(f"Error checking interface {interface.name}: {e}")
            interface.state = WANState.UNKNOWN

    async def _interface_exists(self, interface: str) -> bool:
        """Check if network interface exists."""
        try:
            result = await asyncio.create_subprocess_exec(
                "ip", "link", "show", interface,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await result.communicate()
            return result.returncode == 0
        except Exception:
            return False

    async def _check_wifi_connected(self, interface: str, ssid: str) -> bool:
        """Check if WiFi interface is connected to expected SSID."""
        try:
            result = await asyncio.create_subprocess_exec(
                "iwgetid", interface, "-r",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await result.communicate()
            current_ssid = stdout.decode().strip()
            return current_ssid == ssid
        except Exception:
            return False

    async def _measure_quality(self, interface: WANInterface) -> ConnectionQuality:
        """Measure connection quality for an interface."""
        latencies = []
        packet_loss = 0

        for target in self.config.ping_targets[:3]:
            try:
                result = await asyncio.create_subprocess_exec(
                    "ping", "-c", str(self.config.ping_count),
                    "-W", str(int(self.config.ping_timeout)),
                    "-I", interface.interface,
                    target,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                stdout, _ = await result.communicate()
                output = stdout.decode()

                # Parse ping output
                rtt_match = re.search(r"rtt min/avg/max/mdev = ([\d.]+)/([\d.]+)/([\d.]+)/([\d.]+)", output)
                if rtt_match:
                    latencies.append(float(rtt_match.group(2)))

                loss_match = re.search(r"(\d+)% packet loss", output)
                if loss_match:
                    packet_loss = max(packet_loss, int(loss_match.group(1)))

            except Exception as e:
                logger.debug(f"Ping to {target} via {interface.interface} failed: {e}")
                packet_loss = 100

        # Get WiFi signal strength if applicable
        signal_strength = None
        if interface.wan_type == WANType.WIFI:
            signal_strength = await self._get_wifi_signal(interface.interface)

        return ConnectionQuality(
            latency_ms=sum(latencies) / len(latencies) if latencies else 9999,
            jitter_ms=max(latencies) - min(latencies) if len(latencies) > 1 else 0,
            packet_loss_percent=packet_loss,
            signal_strength_dbm=signal_strength,
            last_check=time.time(),
        )

    async def _get_wifi_signal(self, interface: str) -> Optional[int]:
        """Get WiFi signal strength in dBm."""
        try:
            result = await asyncio.create_subprocess_exec(
                "iwconfig", interface,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await result.communicate()
            output = stdout.decode()

            # Parse signal level
            match = re.search(r"Signal level[=:](-?\d+)", output)
            if match:
                return int(match.group(1))
        except Exception:
            pass
        return None

    async def _update_traffic_stats(self, interface: WANInterface) -> None:
        """Update interface traffic statistics."""
        try:
            stats_path = Path(f"/sys/class/net/{interface.interface}/statistics")
            rx_path = stats_path / "rx_bytes"
            tx_path = stats_path / "tx_bytes"

            if rx_path.exists() and tx_path.exists():
                interface.bytes_received = int(rx_path.read_text().strip())
                interface.bytes_sent = int(tx_path.read_text().strip())
        except Exception as e:
            logger.debug(f"Could not read traffic stats for {interface.interface}: {e}")

    async def _select_best_wan(self) -> None:
        """Select the best WAN interface and switch if needed."""
        best_wan: Optional[WANInterface] = None

        # Sort interfaces by priority (lower is better)
        sorted_interfaces = sorted(
            [i for i in self.interfaces.values() if i.enabled],
            key=lambda x: x.priority
        )

        for iface in sorted_interfaces:
            if iface.state == WANState.CONNECTED:
                best_wan = iface
                break
            elif iface.state == WANState.DEGRADED and not best_wan:
                best_wan = iface

        if not best_wan:
            logger.warning("No WAN interface available")
            if self.active_wan:
                old_wan = self.interfaces.get(self.active_wan)
                self.active_wan = None
                await self._publish_wan_change(old_wan, None)
            return

        # Check if we need to switch
        if self.active_wan != best_wan.name:
            old_wan = self.interfaces.get(self.active_wan) if self.active_wan else None

            # Apply failback delay if switching to lower priority (higher number)
            if old_wan and old_wan.priority < best_wan.priority:
                # Switching to lower priority - this is a failover
                await asyncio.sleep(self.config.failover_delay)
            elif old_wan and old_wan.priority > best_wan.priority:
                # Switching to higher priority - this is a failback
                await asyncio.sleep(self.config.failback_delay)

            await self._switch_wan(old_wan, best_wan)

    async def _switch_wan(self, old_wan: Optional[WANInterface], new_wan: WANInterface) -> None:
        """Switch to a new WAN interface."""
        logger.info(f"Switching WAN from {old_wan.name if old_wan else 'none'} to {new_wan.name}")

        try:
            # Update default route
            await self._set_default_route(new_wan)

            # Update DNS
            await self._update_dns(new_wan)

            self.active_wan = new_wan.name

            # Notify callback
            if self.on_wan_change:
                self.on_wan_change(old_wan, new_wan)

            await self._publish_wan_change(old_wan, new_wan)

        except Exception as e:
            logger.error(f"Failed to switch WAN: {e}")

    async def _set_default_route(self, interface: WANInterface) -> None:
        """Set default route via interface."""
        try:
            # Remove existing default routes
            await asyncio.create_subprocess_exec(
                "ip", "route", "del", "default",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            # Add new default route
            if interface.gateway:
                cmd = ["ip", "route", "add", "default", "via", interface.gateway,
                       "dev", interface.interface, "metric", str(interface.metric)]
            else:
                cmd = ["ip", "route", "add", "default", "dev", interface.interface,
                       "metric", str(interface.metric)]

            result = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            _, stderr = await result.communicate()

            if result.returncode != 0:
                raise Exception(f"Failed to set route: {stderr.decode()}")

        except Exception as e:
            logger.error(f"Error setting default route: {e}")
            raise

    async def _update_dns(self, interface: WANInterface) -> None:
        """Update DNS servers in resolv.conf."""
        try:
            resolv_content = "# Generated by OpenHelm WAN Manager\n"
            for dns in interface.dns_servers:
                resolv_content += f"nameserver {dns}\n"

            Path("/etc/resolv.conf").write_text(resolv_content)
        except Exception as e:
            logger.error(f"Error updating DNS: {e}")

    async def _publish_status(self) -> None:
        """Publish WAN status to MQTT."""
        if not self.mqtt:
            return

        try:
            status = {
                "active_wan": self.active_wan,
                "timestamp": time.time(),
                "interfaces": {},
            }

            for name, iface in self.interfaces.items():
                status["interfaces"][name] = {
                    "state": iface.state.value,
                    "type": iface.wan_type.value,
                    "priority": iface.priority,
                    "metered": iface.metered,
                    "quality": {
                        "latency_ms": iface.quality.latency_ms,
                        "packet_loss": iface.quality.packet_loss_percent,
                        "score": iface.quality.score,
                        "signal_dbm": iface.quality.signal_strength_dbm,
                    },
                    "bytes_sent": iface.bytes_sent,
                    "bytes_received": iface.bytes_received,
                }

            self.mqtt.publish(
                "openhelm/network/wan/status",
                status,
                retain=True,
            )
        except Exception as e:
            logger.error(f"Error publishing WAN status: {e}")

    async def _publish_wan_change(
        self,
        old_wan: Optional[WANInterface],
        new_wan: Optional[WANInterface]
    ) -> None:
        """Publish WAN change event."""
        if not self.mqtt:
            return

        try:
            event = {
                "timestamp": time.time(),
                "old_wan": old_wan.name if old_wan else None,
                "new_wan": new_wan.name if new_wan else None,
                "old_type": old_wan.wan_type.value if old_wan else None,
                "new_type": new_wan.wan_type.value if new_wan else None,
                "new_metered": new_wan.metered if new_wan else None,
            }

            self.mqtt.publish("openhelm/network/wan/change", event)

            # Also publish current connection for dashboard
            self.mqtt.publish(
                "openhelm/network/connection",
                {
                    "connected": new_wan is not None,
                    "interface": new_wan.name if new_wan else None,
                    "type": new_wan.wan_type.value if new_wan else None,
                    "metered": new_wan.metered if new_wan else None,
                    "cost_per_gb": new_wan.cost_per_gb if new_wan else 0,
                    "timestamp": time.time(),
                },
                retain=True,
            )
        except Exception as e:
            logger.error(f"Error publishing WAN change: {e}")

    async def connect_wifi(self, interface_name: str, ssid: str, password: str) -> bool:
        """Connect a WiFi interface to a network."""
        if interface_name not in self.interfaces:
            logger.error(f"Unknown interface: {interface_name}")
            return False

        iface = self.interfaces[interface_name]

        try:
            # Use wpa_supplicant or nmcli
            result = await asyncio.create_subprocess_exec(
                "nmcli", "device", "wifi", "connect", ssid,
                "password", password,
                "ifname", iface.interface,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await result.communicate()

            if result.returncode == 0:
                iface.ssid = ssid
                iface.password = password
                iface.state = WANState.CONNECTING
                logger.info(f"Connecting {interface_name} to {ssid}")
                return True
            else:
                logger.error(f"Failed to connect: {stderr.decode()}")
                return False

        except Exception as e:
            logger.error(f"Error connecting WiFi: {e}")
            return False

    async def scan_wifi(self, interface_name: str) -> List[Dict[str, Any]]:
        """Scan for available WiFi networks."""
        if interface_name not in self.interfaces:
            return []

        iface = self.interfaces[interface_name]
        networks = []

        try:
            result = await asyncio.create_subprocess_exec(
                "nmcli", "-t", "-f", "SSID,SIGNAL,SECURITY",
                "device", "wifi", "list", "ifname", iface.interface,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await result.communicate()

            for line in stdout.decode().strip().split("\n"):
                if line:
                    parts = line.split(":")
                    if len(parts) >= 3:
                        networks.append({
                            "ssid": parts[0],
                            "signal": int(parts[1]) if parts[1].isdigit() else 0,
                            "security": parts[2],
                        })
        except Exception as e:
            logger.error(f"Error scanning WiFi: {e}")

        return networks

    def force_wan(self, interface_name: str) -> bool:
        """Force use of a specific WAN interface."""
        if interface_name not in self.interfaces:
            return False

        # Disable all other interfaces temporarily
        for name, iface in self.interfaces.items():
            if name != interface_name:
                iface.enabled = False

        # Enable the target interface
        self.interfaces[interface_name].enabled = True
        logger.info(f"Forced WAN to {interface_name}")
        return True

    def reset_wan_preferences(self) -> None:
        """Reset all WAN interfaces to enabled."""
        for iface in self.interfaces.values():
            iface.enabled = True
        logger.info("Reset all WAN interfaces to enabled")
