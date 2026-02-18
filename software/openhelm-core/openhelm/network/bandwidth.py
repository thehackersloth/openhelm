"""
Bandwidth Monitor for OpenHelm Smart Network.

Tracks data usage per interface with daily/monthly quotas,
usage alerts, and cost calculations for metered connections.
"""

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
import threading

logger = logging.getLogger(__name__)


@dataclass
class UsageQuota:
    """Data usage quota configuration."""
    daily_limit_mb: float = 0  # 0 = unlimited
    monthly_limit_mb: float = 0  # 0 = unlimited
    warning_threshold_percent: float = 80.0
    critical_threshold_percent: float = 95.0


@dataclass
class UsageStats:
    """Data usage statistics for an interface."""
    interface: str
    bytes_sent_total: int = 0
    bytes_received_total: int = 0
    bytes_sent_today: int = 0
    bytes_received_today: int = 0
    bytes_sent_month: int = 0
    bytes_received_month: int = 0
    last_reset_daily: float = field(default_factory=time.time)
    last_reset_monthly: float = field(default_factory=time.time)
    last_bytes_sent: int = 0
    last_bytes_received: int = 0

    @property
    def total_today_mb(self) -> float:
        """Total MB used today."""
        return (self.bytes_sent_today + self.bytes_received_today) / (1024 * 1024)

    @property
    def total_month_mb(self) -> float:
        """Total MB used this month."""
        return (self.bytes_sent_month + self.bytes_received_month) / (1024 * 1024)

    @property
    def total_today_gb(self) -> float:
        """Total GB used today."""
        return self.total_today_mb / 1024

    @property
    def total_month_gb(self) -> float:
        """Total GB used this month."""
        return self.total_month_mb / 1024


@dataclass
class CostTracker:
    """Track costs for metered connections."""
    interface: str
    cost_per_gb: float = 0.0
    currency: str = "USD"
    total_cost: float = 0.0
    cost_today: float = 0.0
    cost_month: float = 0.0


@dataclass
class BandwidthConfig:
    """Bandwidth monitor configuration."""
    check_interval: float = 10.0
    state_file: str = "/var/lib/openhelm/bandwidth_state.json"
    interfaces: Dict[str, UsageQuota] = field(default_factory=dict)
    costs: Dict[str, float] = field(default_factory=dict)  # cost per GB per interface


class AlertLevel:
    """Alert levels for quota warnings."""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class UsageAlert:
    """Usage alert event."""
    timestamp: float
    interface: str
    level: str
    message: str
    usage_percent: float
    limit_type: str  # "daily" or "monthly"


class BandwidthMonitor:
    """
    Monitor bandwidth usage per interface.

    Tracks data usage, enforces quotas, and publishes usage data to MQTT
    for dashboard display.
    """

    def __init__(
        self,
        config: BandwidthConfig,
        mqtt_client: Optional[Any] = None,
        on_alert: Optional[Callable[[UsageAlert], None]] = None,
    ):
        """
        Initialize bandwidth monitor.

        Args:
            config: Bandwidth monitor configuration
            mqtt_client: Optional MQTT client for publishing
            on_alert: Callback for usage alerts
        """
        self.config = config
        self.mqtt = mqtt_client
        self.on_alert = on_alert

        self.usage: Dict[str, UsageStats] = {}
        self.quotas: Dict[str, UsageQuota] = config.interfaces.copy()
        self.costs: Dict[str, CostTracker] = {}
        self.alerts_sent: Dict[str, Dict[str, bool]] = {}  # track sent alerts

        self._running = False
        self._lock = threading.Lock()
        self._monitor_task: Optional[asyncio.Task] = None

        # Initialize cost trackers
        for iface, cost_per_gb in config.costs.items():
            self.costs[iface] = CostTracker(
                interface=iface,
                cost_per_gb=cost_per_gb,
            )

        # Load persisted state
        self._load_state()

        logger.info("BandwidthMonitor initialized")

    def add_interface(self, interface: str, quota: Optional[UsageQuota] = None,
                      cost_per_gb: float = 0.0) -> None:
        """Add an interface to monitor."""
        with self._lock:
            if interface not in self.usage:
                self.usage[interface] = UsageStats(interface=interface)

            if quota:
                self.quotas[interface] = quota

            if cost_per_gb > 0:
                self.costs[interface] = CostTracker(
                    interface=interface,
                    cost_per_gb=cost_per_gb,
                )

            self.alerts_sent[interface] = {
                "daily_warning": False,
                "daily_critical": False,
                "monthly_warning": False,
                "monthly_critical": False,
            }

    async def start(self) -> None:
        """Start bandwidth monitoring."""
        self._running = True
        self._monitor_task = asyncio.create_task(self._monitor_loop())
        logger.info("Bandwidth monitor started")

    async def stop(self) -> None:
        """Stop bandwidth monitoring."""
        self._running = False
        if self._monitor_task:
            self._monitor_task.cancel()
            try:
                await self._monitor_task
            except asyncio.CancelledError:
                pass
        self._save_state()
        logger.info("Bandwidth monitor stopped")

    async def _monitor_loop(self) -> None:
        """Main monitoring loop."""
        while self._running:
            try:
                await self._update_all_usage()
                self._check_quota_limits()
                self._check_period_resets()
                await self._publish_usage()
                self._save_state()
            except Exception as e:
                logger.error(f"Error in bandwidth monitor loop: {e}")

            await asyncio.sleep(self.config.check_interval)

    async def _update_all_usage(self) -> None:
        """Update usage stats for all monitored interfaces."""
        for interface in list(self.usage.keys()):
            await self._update_interface_usage(interface)

    async def _update_interface_usage(self, interface: str) -> None:
        """Update usage stats for a single interface."""
        try:
            stats_path = Path(f"/sys/class/net/{interface}/statistics")
            rx_path = stats_path / "rx_bytes"
            tx_path = stats_path / "tx_bytes"

            if not rx_path.exists() or not tx_path.exists():
                return

            current_rx = int(rx_path.read_text().strip())
            current_tx = int(tx_path.read_text().strip())

            with self._lock:
                usage = self.usage[interface]

                # Calculate delta (handle counter wrap)
                if usage.last_bytes_received > 0:
                    rx_delta = current_rx - usage.last_bytes_received
                    tx_delta = current_tx - usage.last_bytes_sent

                    # Handle counter wrap
                    if rx_delta < 0:
                        rx_delta = current_rx
                    if tx_delta < 0:
                        tx_delta = current_tx

                    # Update totals
                    usage.bytes_received_total += rx_delta
                    usage.bytes_sent_total += tx_delta
                    usage.bytes_received_today += rx_delta
                    usage.bytes_sent_today += tx_delta
                    usage.bytes_received_month += rx_delta
                    usage.bytes_sent_month += tx_delta

                    # Update costs
                    if interface in self.costs:
                        data_gb = (rx_delta + tx_delta) / (1024 * 1024 * 1024)
                        cost = data_gb * self.costs[interface].cost_per_gb
                        self.costs[interface].total_cost += cost
                        self.costs[interface].cost_today += cost
                        self.costs[interface].cost_month += cost

                # Store current values for next iteration
                usage.last_bytes_received = current_rx
                usage.last_bytes_sent = current_tx

        except Exception as e:
            logger.debug(f"Error updating usage for {interface}: {e}")

    def _check_quota_limits(self) -> None:
        """Check if any interfaces have exceeded quota limits."""
        for interface, usage in self.usage.items():
            if interface not in self.quotas:
                continue

            quota = self.quotas[interface]
            alerts_sent = self.alerts_sent.get(interface, {})

            # Check daily limit
            if quota.daily_limit_mb > 0:
                daily_percent = (usage.total_today_mb / quota.daily_limit_mb) * 100

                if daily_percent >= quota.critical_threshold_percent:
                    if not alerts_sent.get("daily_critical"):
                        self._send_alert(
                            interface, AlertLevel.CRITICAL,
                            f"Daily data limit critical: {daily_percent:.1f}%",
                            daily_percent, "daily"
                        )
                        alerts_sent["daily_critical"] = True
                elif daily_percent >= quota.warning_threshold_percent:
                    if not alerts_sent.get("daily_warning"):
                        self._send_alert(
                            interface, AlertLevel.WARNING,
                            f"Daily data limit warning: {daily_percent:.1f}%",
                            daily_percent, "daily"
                        )
                        alerts_sent["daily_warning"] = True

            # Check monthly limit
            if quota.monthly_limit_mb > 0:
                monthly_percent = (usage.total_month_mb / quota.monthly_limit_mb) * 100

                if monthly_percent >= quota.critical_threshold_percent:
                    if not alerts_sent.get("monthly_critical"):
                        self._send_alert(
                            interface, AlertLevel.CRITICAL,
                            f"Monthly data limit critical: {monthly_percent:.1f}%",
                            monthly_percent, "monthly"
                        )
                        alerts_sent["monthly_critical"] = True
                elif monthly_percent >= quota.warning_threshold_percent:
                    if not alerts_sent.get("monthly_warning"):
                        self._send_alert(
                            interface, AlertLevel.WARNING,
                            f"Monthly data limit warning: {monthly_percent:.1f}%",
                            monthly_percent, "monthly"
                        )
                        alerts_sent["monthly_warning"] = True

            self.alerts_sent[interface] = alerts_sent

    def _send_alert(self, interface: str, level: str, message: str,
                    usage_percent: float, limit_type: str) -> None:
        """Send a usage alert."""
        alert = UsageAlert(
            timestamp=time.time(),
            interface=interface,
            level=level,
            message=message,
            usage_percent=usage_percent,
            limit_type=limit_type,
        )

        logger.warning(f"Bandwidth alert: {message}")

        if self.on_alert:
            self.on_alert(alert)

        if self.mqtt:
            self.mqtt.publish(
                f"openhelm/network/bandwidth/alert",
                {
                    "timestamp": alert.timestamp,
                    "interface": alert.interface,
                    "level": alert.level,
                    "message": alert.message,
                    "usage_percent": alert.usage_percent,
                    "limit_type": alert.limit_type,
                }
            )

    def _check_period_resets(self) -> None:
        """Check if daily/monthly counters need to be reset."""
        now = datetime.now()

        for interface, usage in self.usage.items():
            # Check daily reset (midnight)
            last_daily = datetime.fromtimestamp(usage.last_reset_daily)
            if now.date() > last_daily.date():
                logger.info(f"Resetting daily counters for {interface}")
                usage.bytes_sent_today = 0
                usage.bytes_received_today = 0
                usage.last_reset_daily = time.time()

                if interface in self.costs:
                    self.costs[interface].cost_today = 0.0

                # Reset daily alerts
                if interface in self.alerts_sent:
                    self.alerts_sent[interface]["daily_warning"] = False
                    self.alerts_sent[interface]["daily_critical"] = False

            # Check monthly reset (1st of month)
            last_monthly = datetime.fromtimestamp(usage.last_reset_monthly)
            if now.month != last_monthly.month or now.year != last_monthly.year:
                logger.info(f"Resetting monthly counters for {interface}")
                usage.bytes_sent_month = 0
                usage.bytes_received_month = 0
                usage.last_reset_monthly = time.time()

                if interface in self.costs:
                    self.costs[interface].cost_month = 0.0

                # Reset monthly alerts
                if interface in self.alerts_sent:
                    self.alerts_sent[interface]["monthly_warning"] = False
                    self.alerts_sent[interface]["monthly_critical"] = False

    async def _publish_usage(self) -> None:
        """Publish usage data to MQTT."""
        if not self.mqtt:
            return

        try:
            # Publish per-interface usage
            for interface, usage in self.usage.items():
                quota = self.quotas.get(interface)
                cost = self.costs.get(interface)

                data = {
                    "interface": interface,
                    "timestamp": time.time(),
                    "today": {
                        "sent_mb": usage.bytes_sent_today / (1024 * 1024),
                        "received_mb": usage.bytes_received_today / (1024 * 1024),
                        "total_mb": usage.total_today_mb,
                        "total_gb": usage.total_today_gb,
                    },
                    "month": {
                        "sent_mb": usage.bytes_sent_month / (1024 * 1024),
                        "received_mb": usage.bytes_received_month / (1024 * 1024),
                        "total_mb": usage.total_month_mb,
                        "total_gb": usage.total_month_gb,
                    },
                    "total": {
                        "sent_mb": usage.bytes_sent_total / (1024 * 1024),
                        "received_mb": usage.bytes_received_total / (1024 * 1024),
                    },
                }

                if quota:
                    data["quota"] = {
                        "daily_limit_mb": quota.daily_limit_mb,
                        "monthly_limit_mb": quota.monthly_limit_mb,
                        "daily_percent": (
                            (usage.total_today_mb / quota.daily_limit_mb) * 100
                            if quota.daily_limit_mb > 0 else 0
                        ),
                        "monthly_percent": (
                            (usage.total_month_mb / quota.monthly_limit_mb) * 100
                            if quota.monthly_limit_mb > 0 else 0
                        ),
                    }

                if cost:
                    data["cost"] = {
                        "cost_per_gb": cost.cost_per_gb,
                        "currency": cost.currency,
                        "today": round(cost.cost_today, 2),
                        "month": round(cost.cost_month, 2),
                        "total": round(cost.total_cost, 2),
                    }

                self.mqtt.publish(
                    f"openhelm/network/bandwidth/{interface}",
                    data,
                    retain=True,
                )

            # Publish summary
            summary = {
                "timestamp": time.time(),
                "interfaces": {},
                "total_cost_today": 0.0,
                "total_cost_month": 0.0,
            }

            for interface, usage in self.usage.items():
                summary["interfaces"][interface] = {
                    "today_gb": usage.total_today_gb,
                    "month_gb": usage.total_month_gb,
                }
                if interface in self.costs:
                    summary["total_cost_today"] += self.costs[interface].cost_today
                    summary["total_cost_month"] += self.costs[interface].cost_month

            summary["total_cost_today"] = round(summary["total_cost_today"], 2)
            summary["total_cost_month"] = round(summary["total_cost_month"], 2)

            self.mqtt.publish(
                "openhelm/network/bandwidth/summary",
                summary,
                retain=True,
            )

        except Exception as e:
            logger.error(f"Error publishing bandwidth data: {e}")

    def get_usage(self, interface: str) -> Optional[UsageStats]:
        """Get usage stats for an interface."""
        return self.usage.get(interface)

    def get_all_usage(self) -> Dict[str, UsageStats]:
        """Get usage stats for all interfaces."""
        return self.usage.copy()

    def get_cost(self, interface: str) -> Optional[CostTracker]:
        """Get cost tracker for an interface."""
        return self.costs.get(interface)

    def get_total_cost_today(self) -> float:
        """Get total cost across all metered interfaces today."""
        return sum(c.cost_today for c in self.costs.values())

    def get_total_cost_month(self) -> float:
        """Get total cost across all metered interfaces this month."""
        return sum(c.cost_month for c in self.costs.values())

    def is_over_quota(self, interface: str, limit_type: str = "both") -> bool:
        """Check if an interface is over its quota."""
        if interface not in self.usage or interface not in self.quotas:
            return False

        usage = self.usage[interface]
        quota = self.quotas[interface]

        if limit_type in ("daily", "both"):
            if quota.daily_limit_mb > 0:
                if usage.total_today_mb >= quota.daily_limit_mb:
                    return True

        if limit_type in ("monthly", "both"):
            if quota.monthly_limit_mb > 0:
                if usage.total_month_mb >= quota.monthly_limit_mb:
                    return True

        return False

    def set_quota(self, interface: str, quota: UsageQuota) -> None:
        """Set quota for an interface."""
        self.quotas[interface] = quota
        self._save_state()

    def _load_state(self) -> None:
        """Load persisted state from file."""
        try:
            state_path = Path(self.config.state_file)
            if state_path.exists():
                data = json.loads(state_path.read_text())

                for iface, stats in data.get("usage", {}).items():
                    self.usage[iface] = UsageStats(
                        interface=iface,
                        bytes_sent_total=stats.get("bytes_sent_total", 0),
                        bytes_received_total=stats.get("bytes_received_total", 0),
                        bytes_sent_today=stats.get("bytes_sent_today", 0),
                        bytes_received_today=stats.get("bytes_received_today", 0),
                        bytes_sent_month=stats.get("bytes_sent_month", 0),
                        bytes_received_month=stats.get("bytes_received_month", 0),
                        last_reset_daily=stats.get("last_reset_daily", time.time()),
                        last_reset_monthly=stats.get("last_reset_monthly", time.time()),
                    )

                for iface, cost_data in data.get("costs", {}).items():
                    if iface in self.costs:
                        self.costs[iface].total_cost = cost_data.get("total_cost", 0)
                        self.costs[iface].cost_today = cost_data.get("cost_today", 0)
                        self.costs[iface].cost_month = cost_data.get("cost_month", 0)

                logger.info("Loaded bandwidth state from file")
        except Exception as e:
            logger.warning(f"Could not load bandwidth state: {e}")

    def _save_state(self) -> None:
        """Save state to file."""
        try:
            state_path = Path(self.config.state_file)
            state_path.parent.mkdir(parents=True, exist_ok=True)

            data = {
                "usage": {},
                "costs": {},
                "saved_at": time.time(),
            }

            for iface, usage in self.usage.items():
                data["usage"][iface] = {
                    "bytes_sent_total": usage.bytes_sent_total,
                    "bytes_received_total": usage.bytes_received_total,
                    "bytes_sent_today": usage.bytes_sent_today,
                    "bytes_received_today": usage.bytes_received_today,
                    "bytes_sent_month": usage.bytes_sent_month,
                    "bytes_received_month": usage.bytes_received_month,
                    "last_reset_daily": usage.last_reset_daily,
                    "last_reset_monthly": usage.last_reset_monthly,
                }

            for iface, cost in self.costs.items():
                data["costs"][iface] = {
                    "total_cost": cost.total_cost,
                    "cost_today": cost.cost_today,
                    "cost_month": cost.cost_month,
                }

            state_path.write_text(json.dumps(data, indent=2))
        except Exception as e:
            logger.error(f"Could not save bandwidth state: {e}")
