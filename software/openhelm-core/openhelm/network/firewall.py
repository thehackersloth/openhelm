"""
Firewall Manager for OpenHelm Smart Network.

Manages iptables/nftables rules for NAT between WAN interfaces and boat LAN,
port forwarding, and security policies.
"""

import asyncio
import json
import logging
import subprocess
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
import threading

logger = logging.getLogger(__name__)


class FirewallBackend(Enum):
    """Firewall backend type."""
    IPTABLES = "iptables"
    NFTABLES = "nftables"


class Protocol(Enum):
    """Network protocols."""
    TCP = "tcp"
    UDP = "udp"
    ICMP = "icmp"
    ALL = "all"


class Action(Enum):
    """Firewall rule actions."""
    ACCEPT = "accept"
    DROP = "drop"
    REJECT = "reject"
    LOG = "log"


@dataclass
class PortForward:
    """Port forwarding rule."""
    name: str
    external_port: int
    internal_ip: str
    internal_port: int
    protocol: Protocol = Protocol.TCP
    enabled: bool = True
    wan_interface: Optional[str] = None  # None = all WANs


@dataclass
class FirewallRule:
    """Custom firewall rule."""
    name: str
    chain: str  # INPUT, OUTPUT, FORWARD
    action: Action
    protocol: Protocol = Protocol.ALL
    source: Optional[str] = None
    destination: Optional[str] = None
    port: Optional[int] = None
    interface_in: Optional[str] = None
    interface_out: Optional[str] = None
    enabled: bool = True
    priority: int = 100  # Lower = earlier in chain


@dataclass
class FirewallConfig:
    """Firewall configuration."""
    backend: FirewallBackend = FirewallBackend.IPTABLES
    lan_interface: str = "eth0"
    wan_interfaces: List[str] = field(default_factory=list)
    lan_network: str = "192.168.1.0/24"
    enable_nat: bool = True
    enable_dhcp_dns: bool = True
    block_private_on_wan: bool = True
    log_dropped: bool = True
    port_forwards: List[PortForward] = field(default_factory=list)
    custom_rules: List[FirewallRule] = field(default_factory=list)
    state_file: str = "/var/lib/openhelm/firewall_state.json"


class FirewallManager:
    """
    Firewall manager for boat network.

    Handles NAT, port forwarding, and security rules between multiple
    WAN interfaces and the boat's local network.
    """

    def __init__(
        self,
        config: FirewallConfig,
        mqtt_client: Optional[Any] = None,
    ):
        """
        Initialize firewall manager.

        Args:
            config: Firewall configuration
            mqtt_client: Optional MQTT client
        """
        self.config = config
        self.mqtt = mqtt_client

        self._lock = threading.Lock()
        self._active_rules: Set[str] = set()
        self._initialized = False

        # Detect backend if not specified
        if not self._check_backend():
            logger.warning(f"Firewall backend {config.backend.value} not available")

        logger.info(f"FirewallManager initialized with {config.backend.value}")

    def _check_backend(self) -> bool:
        """Check if firewall backend is available."""
        try:
            if self.config.backend == FirewallBackend.IPTABLES:
                result = subprocess.run(
                    ["iptables", "--version"],
                    capture_output=True,
                )
                return result.returncode == 0
            else:
                result = subprocess.run(
                    ["nft", "--version"],
                    capture_output=True,
                )
                return result.returncode == 0
        except FileNotFoundError:
            return False

    async def initialize(self) -> bool:
        """Initialize firewall with base rules."""
        try:
            if self.config.backend == FirewallBackend.IPTABLES:
                await self._init_iptables()
            else:
                await self._init_nftables()

            self._initialized = True
            logger.info("Firewall initialized successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to initialize firewall: {e}")
            return False

    async def _init_iptables(self) -> None:
        """Initialize iptables rules."""
        # Flush existing rules
        await self._run_iptables(["-F"])
        await self._run_iptables(["-X"])
        await self._run_iptables(["-t", "nat", "-F"])
        await self._run_iptables(["-t", "nat", "-X"])
        await self._run_iptables(["-t", "mangle", "-F"])
        await self._run_iptables(["-t", "mangle", "-X"])

        # Set default policies
        await self._run_iptables(["-P", "INPUT", "DROP"])
        await self._run_iptables(["-P", "FORWARD", "DROP"])
        await self._run_iptables(["-P", "OUTPUT", "ACCEPT"])

        # Allow loopback
        await self._run_iptables(["-A", "INPUT", "-i", "lo", "-j", "ACCEPT"])
        await self._run_iptables(["-A", "OUTPUT", "-o", "lo", "-j", "ACCEPT"])

        # Allow established connections
        await self._run_iptables([
            "-A", "INPUT", "-m", "state",
            "--state", "ESTABLISHED,RELATED", "-j", "ACCEPT"
        ])
        await self._run_iptables([
            "-A", "FORWARD", "-m", "state",
            "--state", "ESTABLISHED,RELATED", "-j", "ACCEPT"
        ])

        # Allow LAN traffic
        await self._run_iptables([
            "-A", "INPUT", "-i", self.config.lan_interface,
            "-s", self.config.lan_network, "-j", "ACCEPT"
        ])

        # Allow ICMP (ping) from LAN
        await self._run_iptables([
            "-A", "INPUT", "-p", "icmp", "--icmp-type", "echo-request",
            "-s", self.config.lan_network, "-j", "ACCEPT"
        ])

        # Allow forwarding from LAN to WAN
        for wan in self.config.wan_interfaces:
            await self._run_iptables([
                "-A", "FORWARD", "-i", self.config.lan_interface,
                "-o", wan, "-j", "ACCEPT"
            ])

        # Enable NAT for each WAN
        if self.config.enable_nat:
            for wan in self.config.wan_interfaces:
                await self._run_iptables([
                    "-t", "nat", "-A", "POSTROUTING",
                    "-o", wan, "-j", "MASQUERADE"
                ])

        # Block private addresses on WAN
        if self.config.block_private_on_wan:
            for wan in self.config.wan_interfaces:
                for private in ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"]:
                    await self._run_iptables([
                        "-A", "FORWARD", "-i", wan,
                        "-s", private, "-j", "DROP"
                    ])

        # Allow DHCP and DNS on LAN
        if self.config.enable_dhcp_dns:
            await self._run_iptables([
                "-A", "INPUT", "-i", self.config.lan_interface,
                "-p", "udp", "--dport", "67:68", "-j", "ACCEPT"
            ])
            await self._run_iptables([
                "-A", "INPUT", "-i", self.config.lan_interface,
                "-p", "udp", "--dport", "53", "-j", "ACCEPT"
            ])
            await self._run_iptables([
                "-A", "INPUT", "-i", self.config.lan_interface,
                "-p", "tcp", "--dport", "53", "-j", "ACCEPT"
            ])

        # Log dropped packets
        if self.config.log_dropped:
            await self._run_iptables([
                "-A", "INPUT", "-j", "LOG",
                "--log-prefix", "OPENHELM-DROP: ",
                "--log-level", "4"
            ])

        # Apply port forwards
        for pf in self.config.port_forwards:
            if pf.enabled:
                await self.add_port_forward(pf)

        # Apply custom rules
        for rule in self.config.custom_rules:
            if rule.enabled:
                await self.add_rule(rule)

        # Enable IP forwarding
        await self._enable_ip_forwarding()

    async def _init_nftables(self) -> None:
        """Initialize nftables rules."""
        # Flush existing rules
        await self._run_nft(["flush", "ruleset"])

        # Create tables and chains
        nft_rules = f"""
table inet filter {{
    chain input {{
        type filter hook input priority 0; policy drop;

        # Allow loopback
        iif lo accept

        # Allow established
        ct state established,related accept

        # Allow LAN
        iifname "{self.config.lan_interface}" ip saddr {self.config.lan_network} accept

        # Allow ICMP from LAN
        iifname "{self.config.lan_interface}" icmp type echo-request accept

        # DHCP and DNS
        {"" if not self.config.enable_dhcp_dns else f'''
        iifname "{self.config.lan_interface}" udp dport {{ 67, 68, 53 }} accept
        iifname "{self.config.lan_interface}" tcp dport 53 accept
        '''}

        # Log dropped
        {"log prefix \"OPENHELM-DROP: \"" if self.config.log_dropped else ""}
    }}

    chain forward {{
        type filter hook forward priority 0; policy drop;

        # Allow established
        ct state established,related accept

        # Allow LAN to WAN
        iifname "{self.config.lan_interface}" accept
    }}

    chain output {{
        type filter hook output priority 0; policy accept;
    }}
}}

table ip nat {{
    chain prerouting {{
        type nat hook prerouting priority -100;
    }}

    chain postrouting {{
        type nat hook postrouting priority 100;

        # Masquerade for each WAN
        {chr(10).join([f'oifname "{wan}" masquerade' for wan in self.config.wan_interfaces])}
    }}
}}
"""

        # Write and apply rules
        rules_path = Path("/tmp/openhelm-nft.conf")
        rules_path.write_text(nft_rules)
        await self._run_nft(["-f", str(rules_path)])
        rules_path.unlink()

        # Apply port forwards and custom rules
        for pf in self.config.port_forwards:
            if pf.enabled:
                await self.add_port_forward(pf)

        for rule in self.config.custom_rules:
            if rule.enabled:
                await self.add_rule(rule)

        await self._enable_ip_forwarding()

    async def _enable_ip_forwarding(self) -> None:
        """Enable IP forwarding in kernel."""
        try:
            Path("/proc/sys/net/ipv4/ip_forward").write_text("1")
            logger.info("IP forwarding enabled")
        except Exception as e:
            logger.error(f"Failed to enable IP forwarding: {e}")

    async def add_port_forward(self, pf: PortForward) -> bool:
        """Add a port forwarding rule."""
        try:
            if self.config.backend == FirewallBackend.IPTABLES:
                return await self._add_port_forward_iptables(pf)
            else:
                return await self._add_port_forward_nftables(pf)
        except Exception as e:
            logger.error(f"Failed to add port forward: {e}")
            return False

    async def _add_port_forward_iptables(self, pf: PortForward) -> bool:
        """Add port forward using iptables."""
        wan_interfaces = [pf.wan_interface] if pf.wan_interface else self.config.wan_interfaces

        for wan in wan_interfaces:
            # DNAT rule
            await self._run_iptables([
                "-t", "nat", "-A", "PREROUTING",
                "-i", wan,
                "-p", pf.protocol.value,
                "--dport", str(pf.external_port),
                "-j", "DNAT",
                "--to-destination", f"{pf.internal_ip}:{pf.internal_port}"
            ])

            # Allow forwarding
            await self._run_iptables([
                "-A", "FORWARD",
                "-i", wan,
                "-p", pf.protocol.value,
                "-d", pf.internal_ip,
                "--dport", str(pf.internal_port),
                "-j", "ACCEPT"
            ])

        with self._lock:
            self._active_rules.add(f"pf:{pf.name}")

        logger.info(f"Added port forward: {pf.name} ({pf.external_port} -> {pf.internal_ip}:{pf.internal_port})")
        return True

    async def _add_port_forward_nftables(self, pf: PortForward) -> bool:
        """Add port forward using nftables."""
        wan_interfaces = [pf.wan_interface] if pf.wan_interface else self.config.wan_interfaces

        for wan in wan_interfaces:
            await self._run_nft([
                "add", "rule", "ip", "nat", "prerouting",
                "iifname", wan,
                pf.protocol.value, "dport", str(pf.external_port),
                "dnat", "to", f"{pf.internal_ip}:{pf.internal_port}"
            ])

        with self._lock:
            self._active_rules.add(f"pf:{pf.name}")

        logger.info(f"Added port forward: {pf.name}")
        return True

    async def remove_port_forward(self, name: str) -> bool:
        """Remove a port forwarding rule."""
        # Find the port forward
        pf = None
        for p in self.config.port_forwards:
            if p.name == name:
                pf = p
                break

        if not pf:
            return False

        try:
            if self.config.backend == FirewallBackend.IPTABLES:
                wan_interfaces = [pf.wan_interface] if pf.wan_interface else self.config.wan_interfaces

                for wan in wan_interfaces:
                    await self._run_iptables([
                        "-t", "nat", "-D", "PREROUTING",
                        "-i", wan,
                        "-p", pf.protocol.value,
                        "--dport", str(pf.external_port),
                        "-j", "DNAT",
                        "--to-destination", f"{pf.internal_ip}:{pf.internal_port}"
                    ])

            with self._lock:
                self._active_rules.discard(f"pf:{name}")

            logger.info(f"Removed port forward: {name}")
            return True

        except Exception as e:
            logger.error(f"Failed to remove port forward: {e}")
            return False

    async def add_rule(self, rule: FirewallRule) -> bool:
        """Add a custom firewall rule."""
        try:
            if self.config.backend == FirewallBackend.IPTABLES:
                return await self._add_rule_iptables(rule)
            else:
                return await self._add_rule_nftables(rule)
        except Exception as e:
            logger.error(f"Failed to add rule: {e}")
            return False

    async def _add_rule_iptables(self, rule: FirewallRule) -> bool:
        """Add rule using iptables."""
        cmd = ["-A", rule.chain]

        if rule.interface_in:
            cmd.extend(["-i", rule.interface_in])
        if rule.interface_out:
            cmd.extend(["-o", rule.interface_out])
        if rule.protocol != Protocol.ALL:
            cmd.extend(["-p", rule.protocol.value])
        if rule.source:
            cmd.extend(["-s", rule.source])
        if rule.destination:
            cmd.extend(["-d", rule.destination])
        if rule.port:
            cmd.extend(["--dport", str(rule.port)])

        action_map = {
            Action.ACCEPT: "ACCEPT",
            Action.DROP: "DROP",
            Action.REJECT: "REJECT",
            Action.LOG: "LOG",
        }
        cmd.extend(["-j", action_map[rule.action]])

        await self._run_iptables(cmd)

        with self._lock:
            self._active_rules.add(f"rule:{rule.name}")

        logger.info(f"Added rule: {rule.name}")
        return True

    async def _add_rule_nftables(self, rule: FirewallRule) -> bool:
        """Add rule using nftables."""
        chain_map = {
            "INPUT": "input",
            "OUTPUT": "output",
            "FORWARD": "forward",
        }
        chain = chain_map.get(rule.chain, rule.chain.lower())

        cmd = ["add", "rule", "inet", "filter", chain]

        if rule.interface_in:
            cmd.extend(["iifname", rule.interface_in])
        if rule.interface_out:
            cmd.extend(["oifname", rule.interface_out])
        if rule.protocol != Protocol.ALL:
            cmd.append(rule.protocol.value)
        if rule.source:
            cmd.extend(["ip", "saddr", rule.source])
        if rule.destination:
            cmd.extend(["ip", "daddr", rule.destination])
        if rule.port:
            cmd.extend(["dport", str(rule.port)])

        cmd.append(rule.action.value)

        await self._run_nft(cmd)

        with self._lock:
            self._active_rules.add(f"rule:{rule.name}")

        logger.info(f"Added rule: {rule.name}")
        return True

    async def _run_iptables(self, args: List[str]) -> Tuple[int, str, str]:
        """Run iptables command."""
        cmd = ["iptables"] + args
        result = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await result.communicate()

        if result.returncode != 0:
            logger.debug(f"iptables command failed: {' '.join(cmd)} - {stderr.decode()}")

        return result.returncode, stdout.decode(), stderr.decode()

    async def _run_nft(self, args: List[str]) -> Tuple[int, str, str]:
        """Run nft command."""
        cmd = ["nft"] + args
        result = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await result.communicate()

        if result.returncode != 0:
            logger.debug(f"nft command failed: {' '.join(cmd)} - {stderr.decode()}")

        return result.returncode, stdout.decode(), stderr.decode()

    async def set_active_wan(self, interface: str) -> bool:
        """Update firewall for active WAN interface."""
        # This could be used to prioritize traffic or update metrics
        logger.info(f"Active WAN set to {interface}")

        if self.mqtt:
            self.mqtt.publish(
                "openhelm/network/firewall/active_wan",
                {"interface": interface, "timestamp": time.time()},
            )

        return True

    async def block_interface(self, interface: str) -> bool:
        """Block all traffic on an interface."""
        try:
            if self.config.backend == FirewallBackend.IPTABLES:
                await self._run_iptables([
                    "-I", "INPUT", "-i", interface, "-j", "DROP"
                ])
                await self._run_iptables([
                    "-I", "FORWARD", "-i", interface, "-j", "DROP"
                ])
            else:
                await self._run_nft([
                    "insert", "rule", "inet", "filter", "input",
                    "iifname", interface, "drop"
                ])

            logger.info(f"Blocked interface: {interface}")
            return True
        except Exception as e:
            logger.error(f"Failed to block interface: {e}")
            return False

    async def unblock_interface(self, interface: str) -> bool:
        """Unblock traffic on an interface."""
        try:
            if self.config.backend == FirewallBackend.IPTABLES:
                await self._run_iptables([
                    "-D", "INPUT", "-i", interface, "-j", "DROP"
                ])
                await self._run_iptables([
                    "-D", "FORWARD", "-i", interface, "-j", "DROP"
                ])

            logger.info(f"Unblocked interface: {interface}")
            return True
        except Exception as e:
            logger.error(f"Failed to unblock interface: {e}")
            return False

    async def get_status(self) -> Dict[str, Any]:
        """Get firewall status."""
        status = {
            "initialized": self._initialized,
            "backend": self.config.backend.value,
            "active_rules": len(self._active_rules),
            "lan_interface": self.config.lan_interface,
            "wan_interfaces": self.config.wan_interfaces,
            "nat_enabled": self.config.enable_nat,
            "port_forwards": [
                {"name": pf.name, "external": pf.external_port,
                 "internal": f"{pf.internal_ip}:{pf.internal_port}",
                 "enabled": pf.enabled}
                for pf in self.config.port_forwards
            ],
        }

        # Get current rules
        if self.config.backend == FirewallBackend.IPTABLES:
            _, stdout, _ = await self._run_iptables(["-L", "-n", "-v", "--line-numbers"])
            status["rules_raw"] = stdout
        else:
            _, stdout, _ = await self._run_nft(["list", "ruleset"])
            status["rules_raw"] = stdout

        return status

    async def publish_status(self) -> None:
        """Publish firewall status to MQTT."""
        if not self.mqtt:
            return

        try:
            status = {
                "initialized": self._initialized,
                "backend": self.config.backend.value,
                "active_rules": len(self._active_rules),
                "nat_enabled": self.config.enable_nat,
                "timestamp": time.time(),
            }

            self.mqtt.publish(
                "openhelm/network/firewall/status",
                status,
                retain=True,
            )
        except Exception as e:
            logger.error(f"Error publishing firewall status: {e}")

    def save_rules(self) -> bool:
        """Save current rules to persist across reboots."""
        try:
            if self.config.backend == FirewallBackend.IPTABLES:
                result = subprocess.run(
                    ["iptables-save"],
                    capture_output=True,
                )
                if result.returncode == 0:
                    Path("/etc/iptables/rules.v4").write_text(result.stdout.decode())
            else:
                result = subprocess.run(
                    ["nft", "list", "ruleset"],
                    capture_output=True,
                )
                if result.returncode == 0:
                    Path("/etc/nftables.conf").write_text(result.stdout.decode())

            logger.info("Firewall rules saved")
            return True
        except Exception as e:
            logger.error(f"Failed to save firewall rules: {e}")
            return False
