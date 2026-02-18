"""
Hardware simulation tests for OpenHelm.

These tests simulate hardware interfaces for integration testing without
requiring actual hardware. They cover:
- Marine HAT NMEA interface
- Power HAT monitoring
- AIS transponder
- Sensor interfaces
"""

import pytest
import time
import threading
from unittest.mock import MagicMock, patch, PropertyMock
from dataclasses import dataclass
from typing import List, Optional, Callable


# =============================================================================
# Hardware Simulators
# =============================================================================

@dataclass
class NMEASentence:
    """Simulated NMEA sentence."""
    raw: str
    talker: str
    sentence_type: str
    fields: List[str]
    checksum: str


class NMEASimulator:
    """
    Simulates NMEA 0183 data stream.

    Generates realistic NMEA sentences for testing navigation systems.
    """

    def __init__(self):
        self.position = {"lat": 41.5236, "lon": -70.6711}
        self.sog = 6.5  # knots
        self.cog = 125.0  # degrees
        self.heading = 122.0
        self.depth = 12.5  # meters
        self.wind_speed = 15.0  # knots apparent
        self.wind_angle = 45.0  # degrees apparent
        self._running = False
        self._callbacks: List[Callable[[str], None]] = []

    def calculate_checksum(self, sentence: str) -> str:
        """Calculate NMEA checksum."""
        checksum = 0
        for char in sentence:
            checksum ^= ord(char)
        return f"{checksum:02X}"

    def format_sentence(self, talker: str, sentence_type: str, fields: List[str]) -> str:
        """Format a complete NMEA sentence with checksum."""
        body = f"{talker}{sentence_type},{','.join(fields)}"
        checksum = self.calculate_checksum(body)
        return f"${body}*{checksum}\r\n"

    def generate_rmc(self) -> str:
        """Generate RMC (Recommended Minimum) sentence."""
        lat_deg = int(abs(self.position["lat"]))
        lat_min = (abs(self.position["lat"]) - lat_deg) * 60
        lat_dir = "N" if self.position["lat"] >= 0 else "S"

        lon_deg = int(abs(self.position["lon"]))
        lon_min = (abs(self.position["lon"]) - lon_deg) * 60
        lon_dir = "E" if self.position["lon"] >= 0 else "W"

        now = time.gmtime()
        time_str = f"{now.tm_hour:02d}{now.tm_min:02d}{now.tm_sec:02d}.00"
        date_str = f"{now.tm_mday:02d}{now.tm_mon:02d}{str(now.tm_year)[2:]}"

        fields = [
            time_str,
            "A",  # Status: A=Active
            f"{lat_deg:02d}{lat_min:07.4f}",
            lat_dir,
            f"{lon_deg:03d}{lon_min:07.4f}",
            lon_dir,
            f"{self.sog:.1f}",
            f"{self.cog:.1f}",
            date_str,
            "",  # Magnetic variation
            "",  # Variation direction
            "A",  # Mode: A=Autonomous
        ]
        return self.format_sentence("GP", "RMC", fields)

    def generate_gga(self) -> str:
        """Generate GGA (GPS Fix) sentence."""
        lat_deg = int(abs(self.position["lat"]))
        lat_min = (abs(self.position["lat"]) - lat_deg) * 60
        lat_dir = "N" if self.position["lat"] >= 0 else "S"

        lon_deg = int(abs(self.position["lon"]))
        lon_min = (abs(self.position["lon"]) - lon_deg) * 60
        lon_dir = "E" if self.position["lon"] >= 0 else "W"

        now = time.gmtime()
        time_str = f"{now.tm_hour:02d}{now.tm_min:02d}{now.tm_sec:02d}.00"

        fields = [
            time_str,
            f"{lat_deg:02d}{lat_min:07.4f}",
            lat_dir,
            f"{lon_deg:03d}{lon_min:07.4f}",
            lon_dir,
            "1",  # Fix quality
            "12",  # Number of satellites
            "0.9",  # HDOP
            "2.5",  # Altitude
            "M",
            "-33.0",  # Geoid separation
            "M",
            "",  # DGPS age
            "",  # DGPS station
        ]
        return self.format_sentence("GP", "GGA", fields)

    def generate_dbt(self) -> str:
        """Generate DBT (Depth Below Transducer) sentence."""
        depth_feet = self.depth * 3.28084
        depth_fathoms = self.depth * 0.546807

        fields = [
            f"{depth_feet:.1f}",
            "f",
            f"{self.depth:.1f}",
            "M",
            f"{depth_fathoms:.1f}",
            "F",
        ]
        return self.format_sentence("II", "DBT", fields)

    def generate_mwv(self) -> str:
        """Generate MWV (Wind Speed and Angle) sentence."""
        fields = [
            f"{self.wind_angle:.1f}",
            "R",  # Relative
            f"{self.wind_speed:.1f}",
            "N",  # Knots
            "A",  # Valid
        ]
        return self.format_sentence("II", "MWV", fields)

    def generate_hdg(self) -> str:
        """Generate HDG (Heading) sentence."""
        fields = [
            f"{self.heading:.1f}",
            "",  # Deviation
            "",  # Deviation direction
            "15.0",  # Variation
            "W",  # Variation direction
        ]
        return self.format_sentence("II", "HDG", fields)

    def update_position(self, delta_time: float):
        """Update simulated position based on COG and SOG."""
        # Convert knots to degrees per second (very rough approximation)
        speed_deg = self.sog * 0.016667 / 3600  # degrees per second

        import math
        self.position["lat"] += speed_deg * math.cos(math.radians(self.cog)) * delta_time
        self.position["lon"] += speed_deg * math.sin(math.radians(self.cog)) * delta_time

    def add_callback(self, callback: Callable[[str], None]):
        """Add callback for received sentences."""
        self._callbacks.append(callback)

    def start(self, interval: float = 1.0):
        """Start generating sentences at given interval."""
        self._running = True

        def generate_loop():
            while self._running:
                sentences = [
                    self.generate_rmc(),
                    self.generate_gga(),
                    self.generate_dbt(),
                    self.generate_mwv(),
                    self.generate_hdg(),
                ]
                for sentence in sentences:
                    for callback in self._callbacks:
                        callback(sentence)
                self.update_position(interval)
                time.sleep(interval)

        self._thread = threading.Thread(target=generate_loop, daemon=True)
        self._thread.start()

    def stop(self):
        """Stop generating sentences."""
        self._running = False
        if hasattr(self, '_thread'):
            self._thread.join(timeout=2.0)


class AISSimulator:
    """
    Simulates AIS targets.

    Generates realistic AIS position reports for testing collision
    avoidance and tracking systems.
    """

    def __init__(self):
        self.targets = []
        self._running = False

    def add_target(
        self,
        mmsi: str,
        name: str,
        lat: float,
        lon: float,
        cog: float,
        sog: float,
        ship_type: int = 70,  # Cargo
    ):
        """Add an AIS target."""
        self.targets.append({
            "mmsi": mmsi,
            "name": name,
            "lat": lat,
            "lon": lon,
            "cog": cog,
            "sog": sog,
            "ship_type": ship_type,
            "heading": cog,
        })

    def generate_position_report(self, target: dict) -> str:
        """Generate AIVDM position report sentence."""
        # This is a simplified representation
        # Real AIS encoding is more complex
        return f"!AIVDM,1,1,,A,SIMULATED_AIS_{target['mmsi']},0*00\r\n"

    def get_targets(self) -> List[dict]:
        """Get all current AIS targets."""
        return self.targets.copy()

    def update_targets(self, delta_time: float):
        """Update all target positions."""
        import math
        for target in self.targets:
            speed_deg = target["sog"] * 0.016667 / 3600
            target["lat"] += speed_deg * math.cos(math.radians(target["cog"])) * delta_time
            target["lon"] += speed_deg * math.sin(math.radians(target["cog"])) * delta_time


class PowerHATSimulator:
    """
    Simulates Power HAT readings.

    Generates realistic battery and solar data for testing
    power management systems.
    """

    def __init__(self):
        self.batteries = {
            "house": {
                "voltage": 12.8,
                "current": -5.0,
                "temperature": 25.0,
                "soc": 85.0,
            },
            "start": {
                "voltage": 12.9,
                "current": 0.0,
                "temperature": 23.0,
                "soc": 100.0,
            },
        }
        self.solar = {
            "port": {"voltage": 18.5, "current": 4.5},
            "starboard": {"voltage": 18.2, "current": 4.3},
        }
        self.shore_power = False

    def read_battery(self, bank: str) -> dict:
        """Read battery state."""
        return self.batteries.get(bank, {})

    def read_solar(self, panel: str) -> dict:
        """Read solar panel state."""
        return self.solar.get(panel, {})

    def set_load(self, channel: int, enabled: bool) -> bool:
        """Enable/disable load channel."""
        return True

    def simulate_charging(self, amps: float):
        """Simulate battery charging."""
        self.batteries["house"]["current"] = amps
        self.batteries["house"]["voltage"] = min(14.4, self.batteries["house"]["voltage"] + 0.01)

    def simulate_discharging(self, amps: float):
        """Simulate battery discharging."""
        self.batteries["house"]["current"] = -amps
        self.batteries["house"]["voltage"] = max(11.0, self.batteries["house"]["voltage"] - 0.01)

    def simulate_solar_output(self, watts: float):
        """Simulate solar output (distributed across panels)."""
        per_panel = watts / 2
        # Assume ~18V
        current = per_panel / 18.0
        self.solar["port"]["current"] = current
        self.solar["starboard"]["current"] = current


# =============================================================================
# Tests
# =============================================================================

class TestNMEASimulator:
    """Tests for NMEA simulator."""

    def test_checksum_calculation(self):
        """Test NMEA checksum calculation."""
        sim = NMEASimulator()
        # Known checksum
        checksum = sim.calculate_checksum("GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,47.0,M,,")
        assert len(checksum) == 2

    def test_rmc_generation(self):
        """Test RMC sentence generation."""
        sim = NMEASimulator()
        sentence = sim.generate_rmc()

        assert sentence.startswith("$GPRMC")
        assert sentence.endswith("\r\n")
        assert "*" in sentence  # Has checksum

    def test_gga_generation(self):
        """Test GGA sentence generation."""
        sim = NMEASimulator()
        sentence = sim.generate_gga()

        assert sentence.startswith("$GPGGA")
        assert sentence.endswith("\r\n")

    def test_dbt_generation(self):
        """Test DBT sentence generation."""
        sim = NMEASimulator()
        sim.depth = 10.0
        sentence = sim.generate_dbt()

        assert sentence.startswith("$IIDBT")
        assert "10.0" in sentence  # Depth in meters

    def test_mwv_generation(self):
        """Test MWV sentence generation."""
        sim = NMEASimulator()
        sim.wind_speed = 20.0
        sim.wind_angle = 60.0
        sentence = sim.generate_mwv()

        assert sentence.startswith("$IIMWV")
        assert "20.0" in sentence
        assert "60.0" in sentence

    def test_position_update(self):
        """Test position updating."""
        sim = NMEASimulator()
        initial_lat = sim.position["lat"]
        initial_lon = sim.position["lon"]

        sim.sog = 10.0
        sim.cog = 90.0  # East
        sim.update_position(3600)  # 1 hour

        # Should have moved east
        assert sim.position["lon"] != initial_lon

    def test_callback_system(self):
        """Test sentence callback system."""
        sim = NMEASimulator()
        received = []

        def callback(sentence):
            received.append(sentence)

        sim.add_callback(callback)
        sim.start(interval=0.1)
        time.sleep(0.3)
        sim.stop()

        assert len(received) > 0


class TestAISSimulator:
    """Tests for AIS simulator."""

    def test_add_target(self):
        """Test adding AIS targets."""
        sim = AISSimulator()
        sim.add_target(
            mmsi="123456789",
            name="Test Vessel",
            lat=41.5,
            lon=-70.6,
            cog=180.0,
            sog=12.0,
        )

        assert len(sim.targets) == 1
        assert sim.targets[0]["mmsi"] == "123456789"

    def test_get_targets(self):
        """Test getting AIS targets."""
        sim = AISSimulator()
        sim.add_target("111111111", "Vessel 1", 41.5, -70.6, 180, 10)
        sim.add_target("222222222", "Vessel 2", 41.6, -70.5, 270, 8)

        targets = sim.get_targets()
        assert len(targets) == 2

    def test_target_update(self):
        """Test target position updates."""
        sim = AISSimulator()
        sim.add_target("123456789", "Test", 41.5, -70.6, 90, 10)

        initial_lon = sim.targets[0]["lon"]
        sim.update_targets(3600)  # 1 hour

        # Should have moved east
        assert sim.targets[0]["lon"] != initial_lon


class TestPowerHATSimulator:
    """Tests for Power HAT simulator."""

    def test_read_battery(self):
        """Test reading battery state."""
        sim = PowerHATSimulator()
        house = sim.read_battery("house")

        assert "voltage" in house
        assert "current" in house
        assert "temperature" in house
        assert house["voltage"] > 11.0

    def test_read_solar(self):
        """Test reading solar panel state."""
        sim = PowerHATSimulator()
        panel = sim.read_solar("port")

        assert "voltage" in panel
        assert "current" in panel

    def test_simulate_charging(self):
        """Test simulating battery charging."""
        sim = PowerHATSimulator()
        initial_voltage = sim.batteries["house"]["voltage"]

        sim.simulate_charging(20.0)

        assert sim.batteries["house"]["current"] > 0
        assert sim.batteries["house"]["voltage"] >= initial_voltage

    def test_simulate_discharging(self):
        """Test simulating battery discharging."""
        sim = PowerHATSimulator()
        initial_voltage = sim.batteries["house"]["voltage"]

        sim.simulate_discharging(10.0)

        assert sim.batteries["house"]["current"] < 0
        assert sim.batteries["house"]["voltage"] <= initial_voltage

    def test_simulate_solar(self):
        """Test simulating solar output."""
        sim = PowerHATSimulator()
        sim.simulate_solar_output(200)  # 200W total

        port_watts = sim.solar["port"]["voltage"] * sim.solar["port"]["current"]
        starboard_watts = sim.solar["starboard"]["voltage"] * sim.solar["starboard"]["current"]

        total = port_watts + starboard_watts
        assert abs(total - 200) < 20  # Allow some variance


class TestIntegratedSimulation:
    """Integration tests using multiple simulators."""

    def test_navigation_data_flow(self):
        """Test complete navigation data flow."""
        nmea_sim = NMEASimulator()
        nmea_sim.position = {"lat": 41.5236, "lon": -70.6711}
        nmea_sim.sog = 6.5
        nmea_sim.cog = 125.0

        # Generate sentences
        rmc = nmea_sim.generate_rmc()
        gga = nmea_sim.generate_gga()

        # Verify position is encoded
        assert "41" in rmc  # Latitude degrees
        assert "70" in rmc  # Longitude degrees

    def test_ais_collision_scenario(self):
        """Test AIS collision detection scenario."""
        ais_sim = AISSimulator()

        # Add converging vessels
        ais_sim.add_target("111111111", "Vessel 1", 41.6, -70.5, 225, 10)  # SW
        ais_sim.add_target("222222222", "Vessel 2", 41.4, -70.7, 45, 8)   # NE

        # Own ship position
        own_position = {"lat": 41.5, "lon": -70.6}

        # Check for close targets
        close_targets = []
        for target in ais_sim.get_targets():
            dist = ((target["lat"] - own_position["lat"])**2 +
                    (target["lon"] - own_position["lon"])**2)**0.5
            if dist < 0.2:  # ~12nm
                close_targets.append(target)

        assert len(close_targets) > 0

    def test_power_management_scenario(self):
        """Test power management scenario."""
        power_sim = PowerHATSimulator()

        # Start with high load
        initial_voltage = power_sim.batteries["house"]["voltage"]

        # Simulate heavy discharge
        for _ in range(10):
            power_sim.simulate_discharging(20.0)

        # Voltage should have dropped
        assert power_sim.batteries["house"]["voltage"] < initial_voltage

        # Now simulate solar charging
        power_sim.simulate_solar_output(400)  # Strong sun
        power_sim.simulate_charging(25.0)

        # Current should be positive (charging)
        assert power_sim.batteries["house"]["current"] > 0

    def test_full_system_simulation(self):
        """Test full system with all simulators."""
        nmea = NMEASimulator()
        ais = AISSimulator()
        power = PowerHATSimulator()

        # Set up scenario
        nmea.position = {"lat": 41.5, "lon": -70.6}
        nmea.sog = 7.0
        nmea.cog = 90.0

        ais.add_target("123456789", "Tanker", 41.55, -70.5, 270, 12)

        power.simulate_solar_output(150)
        power.simulate_discharging(100 / 12.8)  # 100W load

        # Generate data
        sentences = [
            nmea.generate_rmc(),
            nmea.generate_gga(),
            nmea.generate_dbt(),
        ]

        targets = ais.get_targets()
        battery_state = power.read_battery("house")

        # Verify all systems produced data
        assert len(sentences) == 3
        assert len(targets) == 1
        assert battery_state["voltage"] > 0
