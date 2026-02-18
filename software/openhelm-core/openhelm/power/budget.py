"""
Energy budget planning for OpenHelm.

Provides energy budget management and planning:
- Days of autonomy calculator
- Power budget planning
- Charging strategy recommendations
- Low battery warnings with load shedding suggestions
"""

import json
import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from openhelm.power.energy import (
    BatteryBank,
    BatteryReading,
    ChargingSource,
    ChargingReading,
    ChargeState,
    ChargingSourceType,
)
from openhelm.power.loads import (
    LoadMonitor,
    LoadPriority,
    Circuit,
)

logger = logging.getLogger(__name__)


class AlertLevel(Enum):
    """Alert severity levels."""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class ChargingMode(Enum):
    """Charging strategy modes."""
    NORMAL = "normal"  # Normal charging, no restrictions
    CONSERVATION = "conservation"  # Reduce non-essential loads
    EMERGENCY = "emergency"  # Critical loads only
    BULK_CHARGE = "bulk_charge"  # Maximize charging (e.g., generator running)


@dataclass
class AutonomyCalculation:
    """Result of autonomy calculation."""
    days_remaining: float  # Days until battery depleted
    hours_remaining: float  # Hours until battery depleted
    capacity_wh: float  # Total battery capacity in Wh
    usable_capacity_wh: float  # Usable capacity (considering min SOC)
    remaining_wh: float  # Current remaining energy
    average_load: float  # Average power consumption (Watts)
    average_charge: float  # Average charging power (Watts)
    net_power: float  # Net power flow (negative = discharging)
    min_soc: float  # Minimum SOC threshold
    timestamp: float = field(default_factory=time.time)


@dataclass
class ChargingStrategy:
    """Recommended charging strategy."""
    mode: ChargingMode
    reason: str
    recommended_actions: List[str]
    estimated_time_to_full: Optional[float] = None  # Hours
    target_soc: float = 100.0
    priority_loads: List[str] = field(default_factory=list)
    loads_to_shed: List[str] = field(default_factory=list)
    timestamp: float = field(default_factory=time.time)


@dataclass
class LoadSheddingPlan:
    """Plan for load shedding in low-power situations."""
    trigger_soc: float  # SOC that triggered this plan
    current_load: float  # Current total load (Watts)
    target_load: float  # Target load after shedding (Watts)
    circuits_to_shed: List[Tuple[str, str, float]]  # (id, name, power)
    estimated_savings: float  # Watts saved
    estimated_hours_gained: float  # Additional hours of autonomy
    priority_cutoff: LoadPriority  # Minimum priority to keep
    timestamp: float = field(default_factory=time.time)


@dataclass
class PowerBudget:
    """Daily power budget allocation."""
    total_budget_wh: float  # Total Wh available
    allocated: Dict[str, float]  # Wh allocated per category
    used: Dict[str, float]  # Wh used per category
    remaining: Dict[str, float]  # Wh remaining per category
    overage: Dict[str, float]  # Wh over budget per category
    timestamp: float = field(default_factory=time.time)


class EnergyBudget:
    """
    Energy budget manager.

    Provides autonomy calculations, budget planning, and
    recommendations for maintaining adequate power reserves.
    """

    # Default load shedding thresholds
    SHEDDING_THRESHOLDS = {
        LoadPriority.LUXURY: 50,  # Start shedding luxury at 50% SOC
        LoadPriority.LOW: 40,  # Low priority at 40%
        LoadPriority.MEDIUM: 30,  # Medium priority at 30%
        LoadPriority.HIGH: 20,  # High priority at 20%
        # CRITICAL never shed automatically
    }

    def __init__(
        self,
        battery_banks: Optional[Dict[str, BatteryBank]] = None,
        charging_sources: Optional[Dict[str, ChargingSource]] = None,
        load_monitor: Optional[LoadMonitor] = None,
        min_soc: float = 20.0,  # Minimum SOC to maintain
        data_path: Optional[Path] = None,
    ):
        """
        Initialize energy budget manager.

        Args:
            battery_banks: Battery banks to monitor
            charging_sources: Charging sources to track
            load_monitor: Load monitor for consumption data
            min_soc: Minimum SOC threshold (default 20%)
            data_path: Path for storing budget data
        """
        self.battery_banks = battery_banks or {}
        self.charging_sources = charging_sources or {}
        self.load_monitor = load_monitor
        self.min_soc = min_soc

        # Data storage
        self.data_path = data_path or Path.home() / ".openhelm" / "budget"
        self.data_path.mkdir(parents=True, exist_ok=True)

        # State tracking
        self._last_autonomy: Optional[AutonomyCalculation] = None
        self._last_strategy: Optional[ChargingStrategy] = None
        self._current_mode = ChargingMode.NORMAL

        # Historical power data for predictions
        self._load_history: List[Tuple[float, float]] = []  # (timestamp, watts)
        self._charge_history: List[Tuple[float, float]] = []  # (timestamp, watts)
        self._history_window = 3600 * 24  # 24 hours

        # Callbacks
        self._alert_callbacks: List[Callable[[AlertLevel, str, Any], None]] = []

        # Load saved budgets
        self._daily_budgets: Dict[str, float] = {}
        self._load_budgets()

    def _load_budgets(self) -> None:
        """Load saved budget allocations."""
        budgets_file = self.data_path / "budgets.json"
        if budgets_file.exists():
            try:
                with open(budgets_file, "r") as f:
                    self._daily_budgets = json.load(f)
            except Exception as e:
                logger.error(f"Failed to load budgets: {e}")

        # Create defaults if not loaded
        if not self._daily_budgets:
            self._daily_budgets = {
                "navigation": 200,  # Wh per day
                "refrigeration": 800,
                "lighting": 100,
                "pumps": 50,
                "entertainment": 100,
                "communication": 150,
                "watermaker": 300,
                "misc": 100,
            }
            self._save_budgets()

    def _save_budgets(self) -> None:
        """Save budget allocations."""
        budgets_file = self.data_path / "budgets.json"
        try:
            with open(budgets_file, "w") as f:
                json.dump(self._daily_budgets, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save budgets: {e}")

    def set_battery_banks(self, banks: Dict[str, BatteryBank]) -> None:
        """Update battery banks."""
        self.battery_banks = banks

    def set_charging_sources(self, sources: Dict[str, ChargingSource]) -> None:
        """Update charging sources."""
        self.charging_sources = sources

    def set_load_monitor(self, monitor: LoadMonitor) -> None:
        """Update load monitor."""
        self.load_monitor = monitor

    def calculate_autonomy(self) -> AutonomyCalculation:
        """
        Calculate days/hours of autonomy remaining.

        Returns:
            AutonomyCalculation with current status
        """
        now = time.time()

        # Get total battery capacity and current state
        total_capacity_ah = 0.0
        total_voltage = 0.0
        weighted_soc = 0.0
        bank_count = 0

        for bank in self.battery_banks.values():
            total_capacity_ah += bank.capacity_ah
            total_voltage += bank._last_voltage
            weighted_soc += bank._soc * bank.capacity_ah
            bank_count += 1

        if bank_count > 0:
            avg_voltage = total_voltage / bank_count
            weighted_soc /= total_capacity_ah if total_capacity_ah > 0 else 1
        else:
            avg_voltage = 12.0
            weighted_soc = 0.0

        # Convert to Wh
        capacity_wh = total_capacity_ah * avg_voltage

        # Usable capacity (above min SOC)
        usable_fraction = (weighted_soc - self.min_soc) / (100 - self.min_soc)
        usable_fraction = max(0, usable_fraction)
        usable_capacity_wh = capacity_wh * ((100 - self.min_soc) / 100)
        remaining_wh = usable_capacity_wh * usable_fraction

        # Get current load
        average_load = self._get_average_load()

        # Get current charging
        average_charge = self._get_average_charge()

        # Net power flow
        net_power = average_charge - average_load

        # Calculate time remaining
        if net_power >= 0:
            # Charging or balanced - infinite autonomy
            hours_remaining = float("inf")
            days_remaining = float("inf")
        elif remaining_wh <= 0:
            hours_remaining = 0
            days_remaining = 0
        else:
            hours_remaining = remaining_wh / abs(net_power)
            days_remaining = hours_remaining / 24

        result = AutonomyCalculation(
            days_remaining=days_remaining,
            hours_remaining=hours_remaining,
            capacity_wh=capacity_wh,
            usable_capacity_wh=usable_capacity_wh,
            remaining_wh=remaining_wh,
            average_load=average_load,
            average_charge=average_charge,
            net_power=net_power,
            min_soc=self.min_soc,
            timestamp=now,
        )

        self._last_autonomy = result
        self._check_autonomy_alerts(result)

        return result

    def _get_average_load(self, hours: float = 1.0) -> float:
        """Get average load over the specified period."""
        if self.load_monitor:
            load_data = self.load_monitor.get_total_load()
            return load_data.get("total_power", 0.0)

        # Fall back to historical data
        cutoff = time.time() - (hours * 3600)
        recent = [w for t, w in self._load_history if t >= cutoff]
        return sum(recent) / len(recent) if recent else 0.0

    def _get_average_charge(self, hours: float = 1.0) -> float:
        """Get average charging power over the specified period."""
        total = 0.0

        for source in self.charging_sources.values():
            reading = source.read()
            if reading and reading.is_active:
                total += reading.power

        return total

    def _check_autonomy_alerts(self, autonomy: AutonomyCalculation) -> None:
        """Check autonomy and send appropriate alerts."""
        # Get current SOC
        current_soc = 0.0
        for bank in self.battery_banks.values():
            current_soc = max(current_soc, bank._soc)

        # Critical: Less than 12 hours remaining
        if autonomy.hours_remaining < 12:
            self._send_alert(
                AlertLevel.CRITICAL,
                "low_autonomy",
                {
                    "hours_remaining": autonomy.hours_remaining,
                    "soc": current_soc,
                    "message": f"Critical: Only {autonomy.hours_remaining:.1f} hours of power remaining!",
                },
            )
        # Warning: Less than 24 hours remaining
        elif autonomy.hours_remaining < 24:
            self._send_alert(
                AlertLevel.WARNING,
                "low_autonomy",
                {
                    "hours_remaining": autonomy.hours_remaining,
                    "soc": current_soc,
                    "message": f"Warning: {autonomy.hours_remaining:.1f} hours of power remaining",
                },
            )
        # Info: Less than 48 hours remaining
        elif autonomy.hours_remaining < 48:
            self._send_alert(
                AlertLevel.INFO,
                "low_autonomy",
                {
                    "hours_remaining": autonomy.hours_remaining,
                    "soc": current_soc,
                    "message": f"Note: {autonomy.days_remaining:.1f} days of power remaining",
                },
            )

    def get_charging_strategy(self) -> ChargingStrategy:
        """
        Get recommended charging strategy based on current state.

        Returns:
            ChargingStrategy with recommendations
        """
        autonomy = self.calculate_autonomy()

        # Get current SOC
        current_soc = 0.0
        for bank in self.battery_banks.values():
            current_soc = max(current_soc, bank._soc)

        # Determine mode based on state
        if current_soc < 20:
            mode = ChargingMode.EMERGENCY
            reason = "Battery critically low - emergency mode"
        elif current_soc < 40 or autonomy.hours_remaining < 24:
            mode = ChargingMode.CONSERVATION
            reason = "Low battery or limited autonomy - conservation mode"
        elif self._is_bulk_charging():
            mode = ChargingMode.BULK_CHARGE
            reason = "High charging available - bulk charge mode"
        else:
            mode = ChargingMode.NORMAL
            reason = "Normal operating conditions"

        # Generate recommendations
        actions = self._generate_actions(mode, current_soc, autonomy)

        # Calculate time to full
        time_to_full = None
        if autonomy.net_power > 0:
            remaining_to_full = autonomy.capacity_wh * ((100 - current_soc) / 100)
            time_to_full = remaining_to_full / autonomy.net_power

        # Identify priority loads and loads to shed
        priority_loads = []
        loads_to_shed = []

        if self.load_monitor:
            for circuit in self.load_monitor.circuits.values():
                if circuit.priority in (LoadPriority.CRITICAL, LoadPriority.HIGH):
                    priority_loads.append(circuit.name)
                elif mode in (ChargingMode.EMERGENCY, ChargingMode.CONSERVATION):
                    if circuit.priority.value >= self._get_shedding_priority(current_soc).value:
                        loads_to_shed.append(circuit.name)

        strategy = ChargingStrategy(
            mode=mode,
            reason=reason,
            recommended_actions=actions,
            estimated_time_to_full=time_to_full,
            target_soc=100.0 if mode == ChargingMode.BULK_CHARGE else 80.0,
            priority_loads=priority_loads,
            loads_to_shed=loads_to_shed,
        )

        self._last_strategy = strategy
        self._current_mode = mode

        return strategy

    def _is_bulk_charging(self) -> bool:
        """Check if significant charging is available."""
        total_charge = 0.0
        for source in self.charging_sources.values():
            reading = source.read()
            if reading and reading.is_active:
                total_charge += reading.power

        # Consider bulk if charging at more than 30% of typical load
        average_load = self._get_average_load()
        return total_charge > average_load * 1.3

    def _generate_actions(
        self,
        mode: ChargingMode,
        soc: float,
        autonomy: AutonomyCalculation,
    ) -> List[str]:
        """Generate recommended actions for the given mode."""
        actions = []

        if mode == ChargingMode.EMERGENCY:
            actions.extend([
                "Reduce all non-critical loads immediately",
                "Consider running engine for alternator charging",
                "Prepare to shed refrigeration if SOC drops below 15%",
                "Ensure bilge pumps and navigation remain powered",
                "Check for unexpected power drains",
            ])
        elif mode == ChargingMode.CONSERVATION:
            actions.extend([
                "Reduce entertainment and convenience loads",
                "Optimize refrigerator cycling",
                "Minimize lighting usage",
                "Consider running watermaker only if solar available",
            ])

            # Check charging sources
            active_sources = []
            for source in self.charging_sources.values():
                reading = source.read()
                if reading and reading.is_active:
                    active_sources.append(source.source_type.value)

            if ChargingSourceType.SHORE_POWER.value not in active_sources:
                actions.append("Connect to shore power if available")

            if ChargingSourceType.SOLAR.value in active_sources:
                actions.append("Solar charging active - run high loads during peak sun")

        elif mode == ChargingMode.BULK_CHARGE:
            actions.extend([
                "Take advantage of high charging to run deferred loads",
                "Good time to run watermaker",
                "Consider topping up water tanks",
                "Run freezer to maximize cold storage",
            ])
        else:
            # Normal mode
            if soc < 80:
                actions.append("Consider optimizing charging opportunities")

            if autonomy.days_remaining < 5:
                actions.append("Plan for next charging opportunity")

        return actions

    def _get_shedding_priority(self, soc: float) -> LoadPriority:
        """Get the minimum priority level to keep at given SOC."""
        for priority, threshold in sorted(
            self.SHEDDING_THRESHOLDS.items(),
            key=lambda x: x[1],
            reverse=True,
        ):
            if soc <= threshold:
                return priority

        return LoadPriority.LUXURY

    def create_load_shedding_plan(self, target_power_reduction: float = 0.0) -> LoadSheddingPlan:
        """
        Create a load shedding plan for current conditions.

        Args:
            target_power_reduction: Specific power reduction target (Watts).
                                   If 0, calculate based on SOC.

        Returns:
            LoadSheddingPlan with shedding recommendations
        """
        # Get current state
        current_soc = 0.0
        for bank in self.battery_banks.values():
            current_soc = max(current_soc, bank._soc)

        # Get current load
        current_load = self._get_average_load()

        # Determine target based on SOC if not specified
        if target_power_reduction == 0:
            if current_soc < 20:
                # Emergency: reduce to critical only (estimate 50% reduction)
                target_power_reduction = current_load * 0.5
            elif current_soc < 40:
                # Conservation: 30% reduction
                target_power_reduction = current_load * 0.3
            else:
                # Just suggest luxury load reduction
                target_power_reduction = current_load * 0.15

        target_load = max(0, current_load - target_power_reduction)

        # Get shedding priority cutoff
        priority_cutoff = self._get_shedding_priority(current_soc)

        # Build shedding list
        circuits_to_shed = []
        estimated_savings = 0.0

        if self.load_monitor:
            candidates = self.load_monitor.get_shedding_candidates(target_power_reduction)
            for circuit_id, power in candidates:
                circuit = self.load_monitor.circuits.get(circuit_id)
                if circuit:
                    circuits_to_shed.append((circuit_id, circuit.name, power))
                    estimated_savings += power

        # Calculate hours gained
        autonomy = self.calculate_autonomy()
        hours_gained = 0.0
        if autonomy.remaining_wh > 0 and estimated_savings > 0:
            new_net = autonomy.net_power + estimated_savings
            if new_net < 0:
                new_hours = autonomy.remaining_wh / abs(new_net)
                hours_gained = new_hours - autonomy.hours_remaining

        return LoadSheddingPlan(
            trigger_soc=current_soc,
            current_load=current_load,
            target_load=target_load,
            circuits_to_shed=circuits_to_shed,
            estimated_savings=estimated_savings,
            estimated_hours_gained=hours_gained,
            priority_cutoff=priority_cutoff,
        )

    def get_power_budget(self) -> PowerBudget:
        """
        Get current power budget status.

        Returns:
            PowerBudget with allocations and usage
        """
        # Calculate total available budget based on autonomy goal
        autonomy = self.calculate_autonomy()

        # Target 3 days of autonomy by default
        target_days = 3.0
        total_budget_wh = autonomy.usable_capacity_wh / target_days

        # Get actual usage by category from load monitor
        used: Dict[str, float] = {}
        if self.load_monitor:
            for category in self._daily_budgets:
                used[category] = 0.0

            for circuit in self.load_monitor.circuits.values():
                # Map circuits to categories (simplified)
                category = self._circuit_to_category(circuit.circuit_id)
                if category:
                    used[category] = used.get(category, 0.0) + circuit._energy_today

        # Calculate remaining and overage
        remaining: Dict[str, float] = {}
        overage: Dict[str, float] = {}

        for category, allocated in self._daily_budgets.items():
            category_used = used.get(category, 0.0)
            remaining[category] = max(0, allocated - category_used)
            overage[category] = max(0, category_used - allocated)

        return PowerBudget(
            total_budget_wh=total_budget_wh,
            allocated=self._daily_budgets.copy(),
            used=used,
            remaining=remaining,
            overage=overage,
        )

    def _circuit_to_category(self, circuit_id: str) -> Optional[str]:
        """Map circuit ID to budget category."""
        # Simple mapping based on circuit ID prefixes
        mappings = {
            "nav": "navigation",
            "fridge": "refrigeration",
            "freezer": "refrigeration",
            "galley": "refrigeration",
            "light": "lighting",
            "lamp": "lighting",
            "pump": "pumps",
            "bilge": "pumps",
            "ent": "entertainment",
            "stereo": "entertainment",
            "comm": "communication",
            "radio": "communication",
            "water": "watermaker",
        }

        circuit_lower = circuit_id.lower()
        for prefix, category in mappings.items():
            if prefix in circuit_lower:
                return category

        return "misc"

    def update_budget(self, category: str, daily_wh: float) -> None:
        """Update budget allocation for a category."""
        self._daily_budgets[category] = daily_wh
        self._save_budgets()
        logger.info(f"Updated {category} budget to {daily_wh} Wh/day")

    def record_load(self, power: float) -> None:
        """Record current load for history."""
        now = time.time()
        self._load_history.append((now, power))

        # Trim old entries
        cutoff = now - self._history_window
        self._load_history = [(t, w) for t, w in self._load_history if t >= cutoff]

    def record_charge(self, power: float) -> None:
        """Record current charging for history."""
        now = time.time()
        self._charge_history.append((now, power))

        # Trim old entries
        cutoff = now - self._history_window
        self._charge_history = [(t, w) for t, w in self._charge_history if t >= cutoff]

    def add_alert_callback(self, callback: Callable[[AlertLevel, str, Any], None]) -> None:
        """Register an alert callback."""
        self._alert_callbacks.append(callback)

    def _send_alert(self, level: AlertLevel, alert_type: str, data: Any) -> None:
        """Send alert to registered callbacks."""
        for callback in self._alert_callbacks:
            try:
                callback(level, alert_type, data)
            except Exception as e:
                logger.error(f"Error in alert callback: {e}")

    def get_summary(self) -> Dict[str, Any]:
        """Get summary of current energy budget state."""
        autonomy = self.calculate_autonomy()
        strategy = self.get_charging_strategy()
        budget = self.get_power_budget()

        # Get current SOC
        current_soc = 0.0
        for bank in self.battery_banks.values():
            current_soc = max(current_soc, bank._soc)

        return {
            "current_soc": current_soc,
            "days_remaining": autonomy.days_remaining,
            "hours_remaining": autonomy.hours_remaining,
            "average_load": autonomy.average_load,
            "average_charge": autonomy.average_charge,
            "net_power": autonomy.net_power,
            "mode": strategy.mode.value,
            "mode_reason": strategy.reason,
            "daily_budget_wh": budget.total_budget_wh,
            "budget_used": sum(budget.used.values()),
            "timestamp": time.time(),
        }
