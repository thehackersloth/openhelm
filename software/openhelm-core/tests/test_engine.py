"""
Tests for OpenHelm engine monitoring module.

These tests cover engine monitoring functionality including:
- Engine profiles
- Sensor reading interpretation
- Hours tracking
- Alarm thresholds
"""

import pytest
from unittest.mock import MagicMock, patch

from openhelm.engine.profile import EngineProfile, SensorType, AlarmThreshold
from openhelm.engine.monitor import EngineMonitor, EngineState
from openhelm.engine.hours import HoursTracker
from openhelm.engine.sender import SenderCalibration, VDOSender


class TestEngineProfile:
    """Tests for EngineProfile class."""

    def test_lehman_profile(self):
        """Test Ford Lehman 120 profile."""
        profile = EngineProfile.lehman_120()

        assert profile.name == "Ford Lehman 120"
        assert profile.cylinders == 4
        assert profile.max_rpm == 2500
        assert profile.idle_rpm == pytest.approx(700, rel=0.1)

    def test_yanmar_profile(self):
        """Test Yanmar 3GM profile."""
        profile = EngineProfile.yanmar_3gm()

        assert profile.name == "Yanmar 3GM30"
        assert profile.cylinders == 3
        assert profile.max_rpm == 3600

    def test_profile_alarm_thresholds(self):
        """Test alarm thresholds in profile."""
        profile = EngineProfile.lehman_120()

        # Check coolant temperature threshold
        coolant_alarm = profile.get_alarm(SensorType.COOLANT_TEMP)
        assert coolant_alarm is not None
        assert coolant_alarm.warning_high < coolant_alarm.critical_high

        # Check oil pressure threshold
        oil_alarm = profile.get_alarm(SensorType.OIL_PRESSURE)
        assert oil_alarm is not None
        assert oil_alarm.warning_low > oil_alarm.critical_low

    def test_custom_profile(self):
        """Test creating custom profile."""
        profile = EngineProfile(
            name="Custom Engine",
            cylinders=6,
            max_rpm=3000,
            idle_rpm=800,
            oil_pressure_idle=40,
            oil_pressure_running=60,
            coolant_temp_normal=85,
        )

        assert profile.cylinders == 6
        assert profile.max_rpm == 3000

    def test_profile_validate(self):
        """Test profile validation."""
        profile = EngineProfile.lehman_120()
        assert profile.validate() is True

        # Invalid profile
        invalid = EngineProfile(
            name="Invalid",
            cylinders=0,  # Invalid
            max_rpm=-100,  # Invalid
        )
        assert invalid.validate() is False


class TestAlarmThreshold:
    """Tests for AlarmThreshold class."""

    def test_threshold_creation(self):
        """Test creating alarm threshold."""
        threshold = AlarmThreshold(
            sensor_type=SensorType.COOLANT_TEMP,
            warning_low=None,
            warning_high=95,
            critical_low=None,
            critical_high=105,
        )
        assert threshold.warning_high == 95
        assert threshold.critical_high == 105

    def test_check_value_normal(self):
        """Test checking normal value."""
        threshold = AlarmThreshold(
            sensor_type=SensorType.COOLANT_TEMP,
            warning_high=95,
            critical_high=105,
        )
        status = threshold.check(85)
        assert status == "normal"

    def test_check_value_warning(self):
        """Test checking warning value."""
        threshold = AlarmThreshold(
            sensor_type=SensorType.COOLANT_TEMP,
            warning_high=95,
            critical_high=105,
        )
        status = threshold.check(98)
        assert status == "warning"

    def test_check_value_critical(self):
        """Test checking critical value."""
        threshold = AlarmThreshold(
            sensor_type=SensorType.COOLANT_TEMP,
            warning_high=95,
            critical_high=105,
        )
        status = threshold.check(110)
        assert status == "critical"

    def test_check_low_threshold(self):
        """Test checking low threshold (oil pressure)."""
        threshold = AlarmThreshold(
            sensor_type=SensorType.OIL_PRESSURE,
            warning_low=30,
            critical_low=15,
        )
        assert threshold.check(50) == "normal"
        assert threshold.check(25) == "warning"
        assert threshold.check(10) == "critical"


class TestEngineState:
    """Tests for EngineState class."""

    def test_state_creation(self):
        """Test creating engine state."""
        state = EngineState()
        assert state.running is False
        assert state.rpm == 0

    def test_state_update(self):
        """Test updating engine state."""
        state = EngineState()
        state.update(
            rpm=1800,
            coolant_temp=82,
            oil_pressure=55,
            alternator_voltage=14.2,
        )

        assert state.rpm == 1800
        assert state.coolant_temp == 82
        assert state.oil_pressure == 55
        assert state.running is True

    def test_state_running_detection(self):
        """Test running state detection."""
        state = EngineState()

        # Not running
        state.update(rpm=0)
        assert state.running is False

        # Running (above idle threshold)
        state.update(rpm=500)
        assert state.running is True


class TestEngineMonitor:
    """Tests for EngineMonitor class."""

    def test_monitor_creation(self):
        """Test creating engine monitor."""
        profile = EngineProfile.lehman_120()
        monitor = EngineMonitor(profile)

        assert monitor.profile == profile
        assert monitor.state.running is False

    def test_monitor_update(self):
        """Test updating monitor with sensor data."""
        profile = EngineProfile.lehman_120()
        monitor = EngineMonitor(profile)

        monitor.update(
            rpm=1500,
            coolant_temp=85,
            oil_pressure=50,
        )

        assert monitor.state.rpm == 1500
        assert monitor.state.running is True

    def test_monitor_alarm_generation(self):
        """Test alarm generation on threshold violation."""
        profile = EngineProfile.lehman_120()
        monitor = EngineMonitor(profile)

        # High coolant temp should trigger alarm
        alarms = monitor.update(
            rpm=1500,
            coolant_temp=100,  # Above warning threshold
            oil_pressure=50,
        )

        assert len(alarms) > 0
        assert any(a.sensor_type == SensorType.COOLANT_TEMP for a in alarms)

    def test_monitor_critical_alarm(self):
        """Test critical alarm generation."""
        profile = EngineProfile.lehman_120()
        monitor = EngineMonitor(profile)

        # Very low oil pressure
        alarms = monitor.update(
            rpm=1500,
            coolant_temp=85,
            oil_pressure=10,  # Critical
        )

        critical_alarms = [a for a in alarms if a.severity == "critical"]
        assert len(critical_alarms) > 0

    def test_monitor_fuel_consumption(self):
        """Test fuel consumption calculation."""
        profile = EngineProfile.lehman_120()
        monitor = EngineMonitor(profile)

        monitor.update(rpm=1800, coolant_temp=85, oil_pressure=50)
        consumption = monitor.estimated_fuel_consumption_lph

        # Should be reasonable for this engine at this RPM
        assert 2 < consumption < 10


class TestHoursTracker:
    """Tests for HoursTracker class."""

    def test_tracker_creation(self):
        """Test creating hours tracker."""
        tracker = HoursTracker(initial_hours=1234.5)
        assert tracker.total_hours == 1234.5

    def test_tracker_running(self):
        """Test tracking running time."""
        tracker = HoursTracker(initial_hours=100.0)

        # Start running
        tracker.start()
        assert tracker.is_running is True

        # Simulate some time passing (this would normally use real time)
        tracker._running_since -= 3600  # 1 hour ago

        # Check hours
        hours = tracker.total_hours
        assert hours >= 101.0

    def test_tracker_stop(self):
        """Test stopping tracker."""
        tracker = HoursTracker(initial_hours=100.0)

        tracker.start()
        tracker._running_since -= 3600  # 1 hour
        tracker.stop()

        assert tracker.is_running is False
        assert tracker.total_hours >= 101.0

    def test_tracker_session_hours(self):
        """Test session hours tracking."""
        tracker = HoursTracker(initial_hours=100.0)

        tracker.start()
        tracker._running_since -= 7200  # 2 hours

        session = tracker.session_hours
        assert session >= 2.0

    def test_tracker_persistence(self):
        """Test hours persistence format."""
        tracker = HoursTracker(initial_hours=1234.5)
        data = tracker.to_dict()

        assert data["total_hours"] == 1234.5
        assert "last_updated" in data

        # Test restoration
        restored = HoursTracker.from_dict(data)
        assert restored.total_hours == 1234.5


class TestSenderCalibration:
    """Tests for sender calibration."""

    def test_vdo_temperature_sender(self):
        """Test VDO temperature sender calibration."""
        sender = VDOSender.temperature()

        # Test known resistance to temperature mapping
        # VDO senders have characteristic resistance curves
        temp = sender.resistance_to_value(100)  # ~80°C for typical VDO
        assert 70 < temp < 90

    def test_vdo_pressure_sender(self):
        """Test VDO pressure sender calibration."""
        sender = VDOSender.pressure_10bar()

        # At 10 ohms, should be low pressure
        low = sender.resistance_to_value(10)
        assert low < 2

        # At 180 ohms, should be high pressure
        high = sender.resistance_to_value(180)
        assert high > 8

    def test_custom_calibration(self):
        """Test custom sender calibration."""
        # Create calibration from known points
        cal = SenderCalibration.from_points([
            (10, 0),
            (50, 5),
            (90, 10),
        ])

        assert cal.resistance_to_value(10) == pytest.approx(0, abs=0.5)
        assert cal.resistance_to_value(50) == pytest.approx(5, abs=0.5)
        assert cal.resistance_to_value(90) == pytest.approx(10, abs=0.5)

    def test_interpolation(self):
        """Test value interpolation between calibration points."""
        cal = SenderCalibration.from_points([
            (10, 0),
            (100, 100),
        ])

        # Should interpolate linearly
        assert cal.resistance_to_value(55) == pytest.approx(50, abs=1)


class TestEngineProfiles:
    """Tests for predefined engine profiles."""

    def test_all_profiles_valid(self):
        """Test that all predefined profiles are valid."""
        profiles = [
            EngineProfile.lehman_120(),
            EngineProfile.lehman_135(),
            EngineProfile.yanmar_3gm(),
            EngineProfile.yanmar_3ym(),
            EngineProfile.volvo_d1_30(),
            EngineProfile.westerbeke_30b(),
        ]

        for profile in profiles:
            assert profile.validate() is True
            assert profile.name != ""
            assert profile.cylinders > 0
            assert profile.max_rpm > 0

    def test_profiles_have_alarms(self):
        """Test that profiles have alarm thresholds defined."""
        profile = EngineProfile.lehman_120()

        required_sensors = [
            SensorType.COOLANT_TEMP,
            SensorType.OIL_PRESSURE,
        ]

        for sensor in required_sensors:
            alarm = profile.get_alarm(sensor)
            assert alarm is not None
