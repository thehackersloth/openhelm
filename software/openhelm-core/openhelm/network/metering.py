"""
Bandwidth Metering - Track usage on expensive connections (Starlink).
"""

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, date
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class UsagePeriod:
    """Usage for a specific time period."""
    date: str
    bytes_rx: int = 0
    bytes_tx: int = 0

    @property
    def total_bytes(self) -> int:
        return self.bytes_rx + self.bytes_tx

    @property
    def total_mb(self) -> float:
        return self.total_bytes / (1024 * 1024)

    @property
    def total_gb(self) -> float:
        return self.total_bytes / (1024 * 1024 * 1024)


@dataclass
class InterfaceUsage:
    """Usage statistics for an interface."""
    interface: str
    metered: bool = False
    cost_per_gb: float = 0.0
    monthly_cap_gb: float = 0.0
    daily: Dict[str, UsagePeriod] = field(default_factory=dict)

    def get_today(self) -> UsagePeriod:
        today = date.today().isoformat()
        if today not in self.daily:
            self.daily[today] = UsagePeriod(date=today)
        return self.daily[today]

    def get_month_total(self) -> float:
        """Get total GB used this month."""
        current_month = date.today().strftime("%Y-%m")
        total = sum(
            usage.total_bytes
            for day, usage in self.daily.items()
            if day.startswith(current_month)
        )
        return total / (1024 * 1024 * 1024)

    def get_month_cost(self) -> float:
        return self.get_month_total() * self.cost_per_gb

    def is_over_cap(self) -> bool:
        if self.monthly_cap_gb <= 0:
            return False
        return self.get_month_total() >= self.monthly_cap_gb


class BandwidthMeter:
    """Real-time bandwidth metering for Starlink and other metered connections."""

    def __init__(self, data_path: str = "/var/lib/openhelm/bandwidth"):
        self.data_path = Path(data_path)
        self.data_path.mkdir(parents=True, exist_ok=True)
        self.interfaces: Dict[str, InterfaceUsage] = {}
        self._last_readings: Dict[str, tuple] = {}
        self.warning_threshold = 0.8
        self.critical_threshold = 0.95
        self.callbacks: List = []

    async def initialize(self):
        await self._load_data()
        logger.info(f"Bandwidth meter initialized")

    async def _load_data(self):
        data_file = self.data_path / "usage.json"
        if not data_file.exists():
            return
        try:
            with open(data_file) as f:
                data = json.load(f)
            for name, iface_data in data.get("interfaces", {}).items():
                usage = InterfaceUsage(
                    interface=name,
                    metered=iface_data.get("metered", False),
                    cost_per_gb=iface_data.get("cost_per_gb", 0),
                    monthly_cap_gb=iface_data.get("monthly_cap_gb", 0),
                )
                for day, day_data in iface_data.get("daily", {}).items():
                    usage.daily[day] = UsagePeriod(
                        date=day,
                        bytes_rx=day_data.get("rx", 0),
                        bytes_tx=day_data.get("tx", 0),
                    )
                self.interfaces[name] = usage
        except Exception as e:
            logger.error(f"Failed to load usage data: {e}")

    async def _save_data(self):
        data = {
            "interfaces": {
                name: {
                    "metered": usage.metered,
                    "cost_per_gb": usage.cost_per_gb,
                    "monthly_cap_gb": usage.monthly_cap_gb,
                    "daily": {
                        day: {"rx": period.bytes_rx, "tx": period.bytes_tx}
                        for day, period in usage.daily.items()
                    },
                }
                for name, usage in self.interfaces.items()
            },
            "updated": time.time(),
        }
        with open(self.data_path / "usage.json", "w") as f:
            json.dump(data, f, indent=2)

    def configure_interface(self, name: str, metered: bool = False,
                          cost_per_gb: float = 0.0, monthly_cap_gb: float = 0.0):
        if name not in self.interfaces:
            self.interfaces[name] = InterfaceUsage(interface=name)
        usage = self.interfaces[name]
        usage.metered = metered
        usage.cost_per_gb = cost_per_gb
        usage.monthly_cap_gb = monthly_cap_gb

    async def update(self, interface: str, bytes_rx: int, bytes_tx: int):
        if interface not in self.interfaces:
            self.interfaces[interface] = InterfaceUsage(interface=interface)
        usage = self.interfaces[interface]
        if interface in self._last_readings:
            last_rx, last_tx = self._last_readings[interface]
            delta_rx = bytes_rx - last_rx if bytes_rx >= last_rx else bytes_rx
            delta_tx = bytes_tx - last_tx if bytes_tx >= last_tx else bytes_tx
            today = usage.get_today()
            today.bytes_rx += delta_rx
            today.bytes_tx += delta_tx
            if usage.metered and usage.monthly_cap_gb > 0:
                await self._check_thresholds(usage)
        self._last_readings[interface] = (bytes_rx, bytes_tx)

    async def _check_thresholds(self, usage: InterfaceUsage):
        ratio = usage.get_month_total() / usage.monthly_cap_gb
        if ratio >= self.critical_threshold:
            await self._notify("critical", usage, ratio)
        elif ratio >= self.warning_threshold:
            await self._notify("warning", usage, ratio)

    async def _notify(self, level: str, usage: InterfaceUsage, ratio: float):
        msg = {
            "type": "bandwidth_threshold",
            "level": level,
            "interface": usage.interface,
            "used_gb": usage.get_month_total(),
            "cap_gb": usage.monthly_cap_gb,
            "percent": ratio * 100,
        }
        for callback in self.callbacks:
            try:
                await callback(msg) if asyncio.iscoroutinefunction(callback) else callback(msg)
            except Exception as e:
                logger.error(f"Callback error: {e}")

    def get_usage_summary(self) -> dict:
        return {
            name: {
                "metered": usage.metered,
                "today_mb": usage.get_today().total_mb,
                "month_gb": usage.get_month_total(),
                "cap_gb": usage.monthly_cap_gb,
                "cost": usage.get_month_cost(),
                "over_cap": usage.is_over_cap(),
            }
            for name, usage in self.interfaces.items()
        }

    async def shutdown(self):
        await self._save_data()
