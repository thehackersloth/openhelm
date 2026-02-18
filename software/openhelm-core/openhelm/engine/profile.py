"""
Engine Profiles - Calibration data for different engines

Each profile contains sensor calibration curves and alarm thresholds
for a specific engine type.
"""

import math
import logging
from dataclasses import dataclass, field
from typing import Dict, List, Tuple, Optional
import json

logger = logging.getLogger(__name__)


@dataclass
class SensorCalibration:
    """Calibration data for a single sensor"""
    # Steinhart-Hart coefficients for NTC thermistors
    sh_a: float = 0.0
    sh_b: float = 0.0
    sh_c: float = 0.0

    # Linear calibration for resistive senders
    # Maps resistance to value: value = slope * R + offset
    resistance_points: List[Tuple[float, float]] = field(default_factory=list)

    # Reference resistor value (for voltage divider)
    reference_resistance: float = 2490.0  # 2.49K standard

    # ADC parameters
    adc_bits: int = 12
    adc_vref: float = 3.3

    def resistance_from_adc(self, adc_value: int) -> float:
        """Calculate sensor resistance from ADC reading"""
        if adc_value <= 0:
            return 999999.0  # Open circuit
        if adc_value >= (2 ** self.adc_bits - 1):
            return 0.0  # Short circuit

        # Voltage divider with sensor on low side
        v_ratio = adc_value / (2 ** self.adc_bits)
        return self.reference_resistance * v_ratio / (1.0 - v_ratio)

    def temperature_from_resistance(self, resistance: float) -> float:
        """Calculate temperature using Steinhart-Hart equation"""
        if resistance <= 0:
            return -273.15

        log_r = math.log(resistance)
        temp_k = 1.0 / (self.sh_a + self.sh_b * log_r + self.sh_c * log_r ** 3)
        return temp_k - 273.15  # Celsius

    def value_from_resistance(self, resistance: float) -> float:
        """Linear interpolation for resistive senders (pressure, fuel, etc.)"""
        if not self.resistance_points:
            return 0.0

        points = sorted(self.resistance_points, key=lambda x: x[0])

        # Handle out of range
        if resistance <= points[0][0]:
            return points[0][1]
        if resistance >= points[-1][0]:
            return points[-1][1]

        # Find surrounding points
        for i in range(len(points) - 1):
            r1, v1 = points[i]
            r2, v2 = points[i + 1]
            if r1 <= resistance <= r2:
                # Linear interpolation
                t = (resistance - r1) / (r2 - r1)
                return v1 + t * (v2 - v1)

        return points[-1][1]


@dataclass
class EngineProfile:
    """Complete engine calibration profile"""
    name: str
    description: str = ""
    cylinders: int = 4
    strokes: int = 4
    pulses_per_rev: float = 2.0  # W-terminal pulses

    # Sensor calibrations
    coolant_sensor: SensorCalibration = field(default_factory=SensorCalibration)
    oil_temp_sensor: SensorCalibration = field(default_factory=SensorCalibration)
    oil_pressure_sensor: SensorCalibration = field(default_factory=SensorCalibration)
    fuel_sensor: SensorCalibration = field(default_factory=SensorCalibration)

    # Alarm thresholds
    coolant_warn: float = 85.0      # Celsius
    coolant_alarm: float = 95.0
    oil_pressure_warn: float = 25.0  # PSI
    oil_pressure_alarm: float = 15.0
    rpm_max: float = 3000.0
    exhaust_warn: float = 450.0     # Celsius
    exhaust_alarm: float = 550.0
    fuel_low_warn: float = 20.0     # Percent
    fuel_low_alarm: float = 10.0

    # Operating ranges (for gauge display)
    rpm_idle: float = 700.0
    rpm_cruise: float = 2200.0
    coolant_normal: Tuple[float, float] = (75.0, 90.0)
    oil_pressure_normal: Tuple[float, float] = (30.0, 60.0)

    def convert_temperature(self, adc_value: int, sensor: str = 'coolant') -> float:
        """Convert ADC reading to temperature"""
        if sensor == 'coolant':
            cal = self.coolant_sensor
        elif sensor == 'oil':
            cal = self.oil_temp_sensor
        else:
            return 0.0

        resistance = cal.resistance_from_adc(adc_value)
        return cal.temperature_from_resistance(resistance)

    def convert_pressure(self, adc_value: int) -> float:
        """Convert ADC reading to oil pressure (PSI)"""
        resistance = self.oil_pressure_sensor.resistance_from_adc(adc_value)
        return self.oil_pressure_sensor.value_from_resistance(resistance)

    def convert_fuel_level(self, adc_value: int) -> float:
        """Convert ADC reading to fuel level percentage"""
        resistance = self.fuel_sensor.resistance_from_adc(adc_value)
        return self.fuel_sensor.value_from_resistance(resistance)

    def to_json(self) -> str:
        """Serialize profile to JSON"""
        data = {
            "name": self.name,
            "description": self.description,
            "cylinders": self.cylinders,
            "strokes": self.strokes,
            "pulses_per_rev": self.pulses_per_rev,
            "thresholds": {
                "coolant_warn": self.coolant_warn,
                "coolant_alarm": self.coolant_alarm,
                "oil_pressure_warn": self.oil_pressure_warn,
                "oil_pressure_alarm": self.oil_pressure_alarm,
                "rpm_max": self.rpm_max,
                "exhaust_warn": self.exhaust_warn,
                "exhaust_alarm": self.exhaust_alarm,
            }
        }
        return json.dumps(data, indent=2)


# Standard 10K NTC thermistor (Steinhart-Hart coefficients)
STANDARD_NTC_10K = SensorCalibration(
    sh_a=0.001129148,
    sh_b=0.000234125,
    sh_c=0.0000000876741,
    reference_resistance=2490.0  # 2.49K
)

# VDO oil pressure sender (10-180 ohm, 0-80 PSI)
VDO_OIL_PRESSURE = SensorCalibration(
    reference_resistance=47.0,
    resistance_points=[
        (10.0, 0.0),
        (52.0, 20.0),
        (95.0, 40.0),
        (137.0, 60.0),
        (180.0, 80.0),
    ]
)

# Standard fuel sender (240-33 ohm, Empty-Full)
STANDARD_FUEL_SENDER = SensorCalibration(
    reference_resistance=47.0,
    resistance_points=[
        (33.0, 100.0),   # Full
        (53.0, 75.0),
        (103.0, 50.0),
        (188.0, 25.0),
        (240.0, 0.0),    # Empty
    ]
)

# Built-in engine profiles
BUILTIN_PROFILES: Dict[str, EngineProfile] = {}

# Ford Lehman 120/135
BUILTIN_PROFILES['lehman'] = EngineProfile(
    name="Ford Lehman",
    description="Ford Lehman 120/135 HP marine diesel",
    cylinders=6,
    strokes=4,
    pulses_per_rev=3.0,
    coolant_sensor=STANDARD_NTC_10K,
    oil_temp_sensor=STANDARD_NTC_10K,
    oil_pressure_sensor=VDO_OIL_PRESSURE,
    fuel_sensor=STANDARD_FUEL_SENDER,
    coolant_warn=85.0,
    coolant_alarm=95.0,
    oil_pressure_warn=25.0,
    oil_pressure_alarm=15.0,
    rpm_max=2500.0,
    rpm_idle=700.0,
    rpm_cruise=1800.0,
)

# Mercedes OM616/617
BUILTIN_PROFILES['om616'] = EngineProfile(
    name="OM616 Diesel",
    description="Mercedes OM616/617 diesel swap",
    cylinders=4,
    strokes=4,
    pulses_per_rev=2.0,
    coolant_sensor=SensorCalibration(
        sh_a=0.001125308,
        sh_b=0.000234711,
        sh_c=0.0000000857561,
        reference_resistance=2490.0
    ),
    oil_temp_sensor=STANDARD_NTC_10K,
    oil_pressure_sensor=SensorCalibration(
        reference_resistance=47.0,
        resistance_points=[
            (8.0, 0.0),
            (50.0, 25.0),
            (95.0, 50.0),
            (140.0, 75.0),
            (180.0, 100.0),
        ]
    ),
    fuel_sensor=SensorCalibration(
        reference_resistance=47.0,
        resistance_points=[
            (30.0, 100.0),
            (80.0, 50.0),
            (200.0, 0.0),
        ]
    ),
    coolant_warn=90.0,
    coolant_alarm=100.0,
    oil_pressure_warn=20.0,
    oil_pressure_alarm=10.0,
    rpm_max=4200.0,
    rpm_idle=850.0,
    rpm_cruise=2800.0,
)

# Volvo Penta D1/D2 (NMEA 2000)
BUILTIN_PROFILES['volvo_penta'] = EngineProfile(
    name="Volvo Penta D1/D2",
    description="Volvo Penta with NMEA 2000 - data from CAN bus",
    cylinders=3,
    strokes=4,
    pulses_per_rev=0,  # Not used - RPM from CAN
    coolant_warn=95.0,
    coolant_alarm=105.0,
    oil_pressure_warn=25.0,
    oil_pressure_alarm=15.0,
    rpm_max=3600.0,
    rpm_idle=900.0,
    rpm_cruise=2500.0,
)

# Yanmar 3GM/3YM
BUILTIN_PROFILES['yanmar_3gm'] = EngineProfile(
    name="Yanmar 3GM/3YM",
    description="Yanmar 3GM/3YM series",
    cylinders=3,
    strokes=4,
    pulses_per_rev=3.0,
    coolant_sensor=STANDARD_NTC_10K,
    oil_temp_sensor=STANDARD_NTC_10K,
    oil_pressure_sensor=SensorCalibration(
        reference_resistance=47.0,
        resistance_points=[
            (10.0, 0.0),
            (96.0, 43.0),  # Yanmar gauge midpoint
            (184.0, 87.0),
        ]
    ),
    fuel_sensor=STANDARD_FUEL_SENDER,
    coolant_warn=90.0,
    coolant_alarm=100.0,
    oil_pressure_warn=14.0,  # Yanmar has lower pressure
    oil_pressure_alarm=7.0,
    rpm_max=3600.0,
    rpm_idle=800.0,
    rpm_cruise=2800.0,
)

# Westerbeke
BUILTIN_PROFILES['westerbeke'] = EngineProfile(
    name="Westerbeke",
    description="Westerbeke marine diesel/generator",
    cylinders=4,
    strokes=4,
    pulses_per_rev=2.0,
    coolant_sensor=STANDARD_NTC_10K,
    oil_temp_sensor=STANDARD_NTC_10K,
    oil_pressure_sensor=VDO_OIL_PRESSURE,
    fuel_sensor=STANDARD_FUEL_SENDER,
    coolant_warn=85.0,
    coolant_alarm=95.0,
    oil_pressure_warn=25.0,
    oil_pressure_alarm=15.0,
    rpm_max=3000.0,
    rpm_idle=750.0,
    rpm_cruise=2400.0,
)


def get_profile(name: str) -> Optional[EngineProfile]:
    """Get a built-in profile by name"""
    return BUILTIN_PROFILES.get(name.lower())


def list_profiles() -> List[str]:
    """List available built-in profiles"""
    return list(BUILTIN_PROFILES.keys())


def create_custom_profile(
    name: str,
    base: str = 'lehman',
    **overrides
) -> EngineProfile:
    """Create a custom profile based on a built-in one"""
    base_profile = BUILTIN_PROFILES.get(base, BUILTIN_PROFILES['lehman'])

    # Start with base values
    profile = EngineProfile(
        name=name,
        description=overrides.get('description', f"Custom profile based on {base}"),
        cylinders=overrides.get('cylinders', base_profile.cylinders),
        strokes=overrides.get('strokes', base_profile.strokes),
        pulses_per_rev=overrides.get('pulses_per_rev', base_profile.pulses_per_rev),
        coolant_sensor=base_profile.coolant_sensor,
        oil_temp_sensor=base_profile.oil_temp_sensor,
        oil_pressure_sensor=base_profile.oil_pressure_sensor,
        fuel_sensor=base_profile.fuel_sensor,
        coolant_warn=overrides.get('coolant_warn', base_profile.coolant_warn),
        coolant_alarm=overrides.get('coolant_alarm', base_profile.coolant_alarm),
        oil_pressure_warn=overrides.get('oil_pressure_warn', base_profile.oil_pressure_warn),
        oil_pressure_alarm=overrides.get('oil_pressure_alarm', base_profile.oil_pressure_alarm),
        rpm_max=overrides.get('rpm_max', base_profile.rpm_max),
        exhaust_warn=overrides.get('exhaust_warn', base_profile.exhaust_warn),
        exhaust_alarm=overrides.get('exhaust_alarm', base_profile.exhaust_alarm),
    )

    return profile
