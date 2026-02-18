"""
Tests for OpenHelm power management module.

These tests cover power monitoring and budget calculations including:
- Battery state tracking
- Solar panel monitoring
- Load management
- Power budget calculations
"""

import pytest
from unittest.mock import MagicMock, patch

from openhelm.power.budget import PowerBudget, BatteryBank, SolarArray, LoadManager
from openhelm.power.energy import EnergyCalculator
from openhelm.power.loads import Load, LoadPriority


class TestBatteryBank:
    """Tests for BatteryBank class."""

    def test_battery_creation(self):
        """Test creating a battery bank."""
        battery = BatteryBank(
            id="house",
            name="House Bank",
            capacity_ah=400,
            nominal_voltage=12.0,
        )
        assert battery.id == "house"
        assert battery.name == "House Bank"
        assert battery.capacity_ah == 400
        assert battery.nominal_voltage == 12.0

    def test_battery_state_update(self):
        """Test updating battery state."""
        battery = BatteryBank(
            id="house",
            name="House Bank",
            capacity_ah=400,
            nominal_voltage=12.0,
        )
        battery.update(voltage=12.8, current=-5.0, temperature=25.0)

        assert battery.voltage == 12.8
        assert battery.current == -5.0
        assert battery.temperature == 25.0
        assert battery.is_discharging

    def test_battery_state_of_charge_voltage(self):
        """Test state of charge calculation from voltage."""
        battery = BatteryBank(
            id="house",
            name="House Bank",
            capacity_ah=400,
            nominal_voltage=12.0,
        )
        # Fully charged
        battery.update(voltage=12.7, current=0, temperature=25.0)
        assert battery.state_of_charge >= 90

        # Half charged
        battery.update(voltage=12.2, current=0, temperature=25.0)
        assert 40 <= battery.state_of_charge <= 60

        # Low
        battery.update(voltage=11.8, current=0, temperature=25.0)
        assert battery.state_of_charge <= 30

    def test_battery_energy_wh(self):
        """Test calculating available energy in Wh."""
        battery = BatteryBank(
            id="house",
            name="House Bank",
            capacity_ah=400,
            nominal_voltage=12.0,
        )
        battery.update(voltage=12.5, current=0, temperature=25.0)
        battery._soc = 80.0  # Set SOC directly for test

        energy = battery.available_energy_wh
        # 400Ah * 12V * 0.8 = 3840Wh
        assert 3800 <= energy <= 3900

    def test_battery_is_charging(self):
        """Test charging detection."""
        battery = BatteryBank(
            id="house",
            name="House Bank",
            capacity_ah=400,
            nominal_voltage=12.0,
        )
        battery.update(voltage=14.2, current=20.0, temperature=25.0)
        assert battery.is_charging
        assert not battery.is_discharging

    def test_battery_is_discharging(self):
        """Test discharging detection."""
        battery = BatteryBank(
            id="house",
            name="House Bank",
            capacity_ah=400,
            nominal_voltage=12.0,
        )
        battery.update(voltage=12.5, current=-10.0, temperature=25.0)
        assert battery.is_discharging
        assert not battery.is_charging


class TestSolarArray:
    """Tests for SolarArray class."""

    def test_solar_creation(self):
        """Test creating a solar array."""
        solar = SolarArray(
            id="main",
            name="Main Solar Array",
            rated_watts=400,
        )
        assert solar.id == "main"
        assert solar.name == "Main Solar Array"
        assert solar.rated_watts == 400

    def test_solar_update(self):
        """Test updating solar data."""
        solar = SolarArray(
            id="main",
            name="Main Solar Array",
            rated_watts=400,
        )
        solar.update(voltage=18.5, current=8.0)

        assert solar.voltage == 18.5
        assert solar.current == 8.0
        assert solar.power_watts == 148.0

    def test_solar_efficiency(self):
        """Test calculating solar efficiency."""
        solar = SolarArray(
            id="main",
            name="Main Solar Array",
            rated_watts=400,
        )
        solar.update(voltage=18.0, current=10.0)  # 180W

        efficiency = solar.efficiency
        assert efficiency == 45.0  # 180/400 * 100


class TestLoad:
    """Tests for Load class."""

    def test_load_creation(self):
        """Test creating a load."""
        load = Load(
            id="nav",
            name="Navigation",
            watts=25,
            priority=LoadPriority.CRITICAL,
        )
        assert load.id == "nav"
        assert load.name == "Navigation"
        assert load.watts == 25
        assert load.priority == LoadPriority.CRITICAL
        assert load.enabled is True

    def test_load_toggle(self):
        """Test toggling load on/off."""
        load = Load(
            id="lights",
            name="Cabin Lights",
            watts=15,
            priority=LoadPriority.LOW,
        )
        assert load.enabled is True

        load.disable()
        assert load.enabled is False

        load.enable()
        assert load.enabled is True

    def test_load_actual_watts(self):
        """Test actual watts calculation."""
        load = Load(
            id="lights",
            name="Cabin Lights",
            watts=15,
            priority=LoadPriority.LOW,
        )
        assert load.actual_watts == 15

        load.disable()
        assert load.actual_watts == 0


class TestLoadManager:
    """Tests for LoadManager class."""

    def test_load_manager_creation(self):
        """Test creating a load manager."""
        manager = LoadManager()
        assert len(manager.loads) == 0

    def test_add_load(self):
        """Test adding loads."""
        manager = LoadManager()
        load1 = Load("nav", "Navigation", 25, LoadPriority.CRITICAL)
        load2 = Load("radar", "Radar", 30, LoadPriority.NORMAL)

        manager.add_load(load1)
        manager.add_load(load2)

        assert len(manager.loads) == 2

    def test_total_watts(self):
        """Test calculating total watts."""
        manager = LoadManager()
        manager.add_load(Load("nav", "Navigation", 25, LoadPriority.CRITICAL))
        manager.add_load(Load("radar", "Radar", 30, LoadPriority.NORMAL))
        manager.add_load(Load("lights", "Lights", 15, LoadPriority.LOW, enabled=False))

        assert manager.total_watts == 55  # Only enabled loads

    def test_toggle_load(self):
        """Test toggling specific load."""
        manager = LoadManager()
        manager.add_load(Load("radar", "Radar", 30, LoadPriority.NORMAL))

        manager.toggle_load("radar")
        assert manager.get_load("radar").enabled is False

        manager.toggle_load("radar")
        assert manager.get_load("radar").enabled is True

    def test_shed_loads(self):
        """Test load shedding by priority."""
        manager = LoadManager()
        manager.add_load(Load("nav", "Navigation", 25, LoadPriority.CRITICAL))
        manager.add_load(Load("radar", "Radar", 30, LoadPriority.NORMAL))
        manager.add_load(Load("lights", "Lights", 15, LoadPriority.LOW))
        manager.add_load(Load("watermaker", "Watermaker", 180, LoadPriority.LOW))

        # Shed to 100W max
        shed = manager.shed_to_watts(100)

        # Should shed low priority first
        assert not manager.get_load("watermaker").enabled
        assert not manager.get_load("lights").enabled
        assert manager.get_load("radar").enabled  # Normal priority kept
        assert manager.get_load("nav").enabled  # Critical always kept

    def test_loads_by_priority(self):
        """Test getting loads by priority."""
        manager = LoadManager()
        manager.add_load(Load("nav", "Navigation", 25, LoadPriority.CRITICAL))
        manager.add_load(Load("autopilot", "Autopilot", 35, LoadPriority.CRITICAL))
        manager.add_load(Load("radar", "Radar", 30, LoadPriority.NORMAL))
        manager.add_load(Load("lights", "Lights", 15, LoadPriority.LOW))

        critical = manager.get_loads_by_priority(LoadPriority.CRITICAL)
        assert len(critical) == 2


class TestPowerBudget:
    """Tests for PowerBudget class."""

    def test_budget_creation(self):
        """Test creating a power budget."""
        budget = PowerBudget()
        assert budget is not None

    def test_add_battery(self):
        """Test adding battery to budget."""
        budget = PowerBudget()
        battery = BatteryBank("house", "House Bank", 400, 12.0)
        budget.add_battery(battery)

        assert len(budget.batteries) == 1

    def test_add_solar(self):
        """Test adding solar to budget."""
        budget = PowerBudget()
        solar = SolarArray("main", "Main Array", 400)
        budget.add_solar(solar)

        assert len(budget.solar_arrays) == 1

    def test_total_battery_capacity(self):
        """Test calculating total battery capacity."""
        budget = PowerBudget()
        budget.add_battery(BatteryBank("house", "House", 400, 12.0))
        budget.add_battery(BatteryBank("start", "Start", 100, 12.0))

        # Update with SOC
        budget.batteries[0]._soc = 80.0
        budget.batteries[0].voltage = 12.5
        budget.batteries[1]._soc = 100.0
        budget.batteries[1].voltage = 12.8

        total = budget.total_available_energy_wh
        # House: 400*12*0.8 = 3840, Start: 100*12*1.0 = 1200
        # Total should be around 5000Wh
        assert total > 4000

    def test_total_solar_watts(self):
        """Test calculating total solar watts."""
        budget = PowerBudget()
        solar1 = SolarArray("port", "Port Panel", 200)
        solar1.update(voltage=18.0, current=5.0)  # 90W
        solar2 = SolarArray("stbd", "Starboard Panel", 200)
        solar2.update(voltage=18.5, current=4.5)  # 83.25W

        budget.add_solar(solar1)
        budget.add_solar(solar2)

        assert budget.total_solar_watts == pytest.approx(173.25, rel=0.01)

    def test_net_power(self):
        """Test calculating net power (solar - loads)."""
        budget = PowerBudget()

        solar = SolarArray("main", "Main", 400)
        solar.update(voltage=18.0, current=10.0)  # 180W
        budget.add_solar(solar)

        budget.load_manager.add_load(Load("nav", "Nav", 25, LoadPriority.CRITICAL))
        budget.load_manager.add_load(Load("fridge", "Fridge", 45, LoadPriority.NORMAL))

        net = budget.net_power_watts
        assert net == pytest.approx(110.0, rel=0.01)  # 180 - 70

    def test_hours_remaining(self):
        """Test calculating hours remaining."""
        budget = PowerBudget()

        battery = BatteryBank("house", "House", 400, 12.0)
        battery._soc = 80.0
        battery.voltage = 12.5
        budget.add_battery(battery)

        budget.load_manager.add_load(Load("nav", "Nav", 25, LoadPriority.CRITICAL))
        budget.load_manager.add_load(Load("fridge", "Fridge", 45, LoadPriority.NORMAL))

        hours = budget.hours_remaining
        # 3840Wh / 70W = ~55h
        assert 50 < hours < 60


class TestEnergyCalculator:
    """Tests for EnergyCalculator utility."""

    def test_wh_to_ah(self):
        """Test Wh to Ah conversion."""
        ah = EnergyCalculator.wh_to_ah(120, 12.0)
        assert ah == 10.0

    def test_ah_to_wh(self):
        """Test Ah to Wh conversion."""
        wh = EnergyCalculator.ah_to_wh(10, 12.0)
        assert wh == 120.0

    def test_hours_at_load(self):
        """Test calculating hours at given load."""
        hours = EnergyCalculator.hours_at_load(
            capacity_wh=1200,
            load_watts=100,
        )
        assert hours == 12.0

    def test_hours_at_load_with_efficiency(self):
        """Test hours calculation with efficiency factor."""
        hours = EnergyCalculator.hours_at_load(
            capacity_wh=1200,
            load_watts=100,
            efficiency=0.85,
        )
        assert hours == pytest.approx(10.2, rel=0.01)

    def test_peukert_effect(self):
        """Test Peukert effect calculation."""
        # High discharge rate reduces effective capacity
        effective = EnergyCalculator.peukert_capacity(
            capacity_ah=100,
            discharge_rate=50,  # 50A discharge
            peukert_exponent=1.2,
        )
        assert effective < 100

    def test_charge_time(self):
        """Test estimating charge time."""
        hours = EnergyCalculator.charge_time(
            current_soc=20,
            target_soc=80,
            capacity_ah=400,
            charge_amps=30,
        )
        # 60% of 400Ah = 240Ah / 30A = 8h
        assert hours == pytest.approx(8.0, rel=0.1)
