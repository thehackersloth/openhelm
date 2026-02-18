"""
Sensor Sender Types and Calibration Helpers

Provides utilities for working with common marine sender types.
"""

import math
from enum import Enum
from dataclasses import dataclass
from typing import List, Tuple, Optional


class SenderType(Enum):
    """Common marine sender types"""
    VDO = "vdo"               # VDO/Continental
    TELEFLEX = "teleflex"     # Teleflex/Dometic
    FARIA = "faria"           # Faria Beede
    WEMA = "wema"             # Wema/KUS
    AUTOMETER = "autometer"   # Autometer
    STEWART_WARNER = "sw"     # Stewart Warner
    GENERIC_NTC = "ntc"       # Generic NTC thermistor


@dataclass
class TemperatureSender:
    """
    Temperature sender calibration.

    Supports NTC thermistor senders with Steinhart-Hart coefficients.
    """
    sender_type: SenderType
    r25: float              # Resistance at 25C
    beta: float             # Beta coefficient (approximate)
    sh_a: float = 0.0       # Steinhart-Hart A
    sh_b: float = 0.0       # Steinhart-Hart B
    sh_c: float = 0.0       # Steinhart-Hart C

    @classmethod
    def from_type(cls, sender_type: SenderType) -> 'TemperatureSender':
        """Create calibration for known sender type"""
        configs = {
            SenderType.VDO: (10000, 3380, 0.001129, 0.000234, 8.77e-8),
            SenderType.TELEFLEX: (10000, 3435, 0.001125, 0.000235, 8.58e-8),
            SenderType.FARIA: (10000, 3380, 0.001129, 0.000234, 8.77e-8),
            SenderType.GENERIC_NTC: (10000, 3950, 0.001028, 0.000239, 1.56e-7),
        }

        if sender_type in configs:
            r25, beta, a, b, c = configs[sender_type]
            return cls(sender_type, r25, beta, a, b, c)

        # Default to generic 10K NTC
        return cls(SenderType.GENERIC_NTC, 10000, 3950, 0.001028, 0.000239, 1.56e-7)

    @classmethod
    def from_beta(cls, r25: float, beta: float) -> 'TemperatureSender':
        """Create calibration from R25 and beta values"""
        # Approximate Steinhart-Hart from beta
        t0 = 298.15  # 25C in Kelvin
        a = 1/t0 - 1/beta * math.log(r25)
        b = 1/beta
        c = 0.0

        return cls(SenderType.GENERIC_NTC, r25, beta, a, b, c)

    def resistance_at_temp(self, temp_c: float) -> float:
        """Calculate resistance at given temperature"""
        temp_k = temp_c + 273.15
        return self.r25 * math.exp(self.beta * (1/temp_k - 1/298.15))

    def temp_from_resistance(self, resistance: float) -> float:
        """Calculate temperature from resistance using Steinhart-Hart"""
        if resistance <= 0:
            return -273.15

        if self.sh_a == 0:
            # Use simplified beta equation
            temp_k = 1 / (1/298.15 + 1/self.beta * math.log(resistance/self.r25))
        else:
            # Full Steinhart-Hart
            log_r = math.log(resistance)
            temp_k = 1 / (self.sh_a + self.sh_b * log_r + self.sh_c * log_r**3)

        return temp_k - 273.15


@dataclass
class PressureSender:
    """
    Pressure sender calibration.

    Maps resistance to pressure using calibration points.
    """
    sender_type: SenderType
    min_resistance: float   # Ohms at minimum pressure
    max_resistance: float   # Ohms at maximum pressure
    min_pressure: float     # PSI (or bar) at min resistance
    max_pressure: float     # PSI (or bar) at max resistance
    unit: str = "psi"

    @classmethod
    def from_type(cls, sender_type: SenderType, max_psi: float = 80) -> 'PressureSender':
        """Create calibration for known sender type"""
        configs = {
            # (min_r, max_r, min_p) - max_p is passed in
            SenderType.VDO: (10, 180, 0),
            SenderType.TELEFLEX: (10, 180, 0),
            SenderType.FARIA: (10, 180, 0),
            SenderType.STEWART_WARNER: (10, 180, 0),
        }

        if sender_type in configs:
            min_r, max_r, min_p = configs[sender_type]
            return cls(sender_type, min_r, max_r, min_p, max_psi)

        return cls(SenderType.VDO, 10, 180, 0, max_psi)

    def pressure_from_resistance(self, resistance: float) -> float:
        """Calculate pressure from resistance"""
        if resistance <= self.min_resistance:
            return self.min_pressure
        if resistance >= self.max_resistance:
            return self.max_pressure

        # Linear interpolation
        ratio = (resistance - self.min_resistance) / (self.max_resistance - self.min_resistance)
        return self.min_pressure + ratio * (self.max_pressure - self.min_pressure)

    def to_bar(self, psi: float) -> float:
        """Convert PSI to bar"""
        return psi * 0.0689476

    def to_kpa(self, psi: float) -> float:
        """Convert PSI to kPa"""
        return psi * 6.89476


@dataclass
class FuelSender:
    """
    Fuel level sender calibration.

    Maps resistance to fuel level percentage.
    Many senders are NOT linear - use calibration points.
    """
    sender_type: SenderType
    empty_resistance: float     # Ohms when empty
    full_resistance: float      # Ohms when full
    calibration_points: Optional[List[Tuple[float, float]]] = None  # (resistance, percent)

    @classmethod
    def from_type(cls, sender_type: SenderType) -> 'FuelSender':
        """Create calibration for known sender type"""
        # Standard American: 240 ohms empty, 33 ohms full
        # European: 10 ohms empty, 180 ohms full

        configs = {
            SenderType.VDO: (10, 180, None),
            SenderType.TELEFLEX: (240, 33, None),
            SenderType.FARIA: (240, 33, None),
            SenderType.WEMA: (10, 180, None),
        }

        if sender_type in configs:
            empty, full, points = configs[sender_type]
            return cls(sender_type, empty, full, points)

        return cls(SenderType.TELEFLEX, 240, 33, None)

    @classmethod
    def american_standard(cls) -> 'FuelSender':
        """Standard American 240-33 ohm sender"""
        return cls(SenderType.TELEFLEX, 240, 33, [
            (240, 0),
            (188, 25),
            (103, 50),
            (53, 75),
            (33, 100),
        ])

    @classmethod
    def european_standard(cls) -> 'FuelSender':
        """Standard European 10-180 ohm sender"""
        return cls(SenderType.VDO, 10, 180, [
            (10, 0),
            (52, 25),
            (95, 50),
            (137, 75),
            (180, 100),
        ])

    def level_from_resistance(self, resistance: float) -> float:
        """Calculate fuel level percentage from resistance"""
        if self.calibration_points:
            # Use calibration table
            points = sorted(self.calibration_points, key=lambda x: x[0])

            # Handle out of range
            if resistance <= points[0][0]:
                return points[0][1]
            if resistance >= points[-1][0]:
                return points[-1][1]

            # Linear interpolation between points
            for i in range(len(points) - 1):
                r1, l1 = points[i]
                r2, l2 = points[i + 1]
                if r1 <= resistance <= r2:
                    t = (resistance - r1) / (r2 - r1)
                    return l1 + t * (l2 - l1)

            return points[-1][1]

        else:
            # Simple linear
            if self.empty_resistance > self.full_resistance:
                # American style (high = empty)
                ratio = (self.empty_resistance - resistance) / (self.empty_resistance - self.full_resistance)
            else:
                # European style (low = empty)
                ratio = (resistance - self.empty_resistance) / (self.full_resistance - self.empty_resistance)

            return max(0, min(100, ratio * 100))


def measure_sender_resistance(
    adc_value: int,
    adc_bits: int = 12,
    vref: float = 3.3,
    r_ref: float = 47.0,
    pullup: bool = True
) -> float:
    """
    Calculate sender resistance from ADC reading.

    Args:
        adc_value: Raw ADC reading
        adc_bits: ADC resolution (10, 12, 16)
        vref: ADC reference voltage
        r_ref: Reference resistor value
        pullup: True if ref resistor is pullup, False if pulldown

    Returns:
        Sender resistance in ohms
    """
    max_adc = 2 ** adc_bits - 1

    if adc_value <= 0:
        return 999999.0 if pullup else 0.0
    if adc_value >= max_adc:
        return 0.0 if pullup else 999999.0

    v_ratio = adc_value / max_adc

    if pullup:
        # Sensor on low side: R_sensor = R_ref * V / (Vref - V)
        return r_ref * v_ratio / (1.0 - v_ratio)
    else:
        # Sensor on high side: R_sensor = R_ref * (Vref - V) / V
        return r_ref * (1.0 - v_ratio) / v_ratio


def calibrate_sender(
    measurements: List[Tuple[float, float]]
) -> List[Tuple[float, float]]:
    """
    Create calibration table from measurements.

    Args:
        measurements: List of (known_value, measured_resistance) pairs

    Returns:
        Sorted calibration table (resistance, value)
    """
    # Sort by resistance
    points = [(r, v) for v, r in measurements]
    points.sort(key=lambda x: x[0])
    return points
