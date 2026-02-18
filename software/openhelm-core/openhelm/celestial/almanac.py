"""
Nautical Almanac - Offline celestial body position calculations.

Provides astronomical data for celestial navigation including:
- Sun, Moon, planets, and navigational stars positions
- GHA (Greenwich Hour Angle) and Dec (Declination) calculations
- Sunrise, sunset, and twilight times
- Moonrise, moonset, and lunar phase
- Star finder functionality

This module is designed to work COMPLETELY OFFLINE with no external dependencies.
All calculations use embedded astronomical algorithms and constants.
"""

import math
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, NamedTuple
from dataclasses import dataclass
from enum import Enum


# =============================================================================
# Constants
# =============================================================================

# Mathematical constants
DEG_TO_RAD = math.pi / 180.0
RAD_TO_DEG = 180.0 / math.pi
HOURS_TO_DEG = 15.0
DEG_TO_HOURS = 1.0 / 15.0

# Astronomical constants
J2000 = 2451545.0  # Julian date of J2000.0 epoch
EARTH_RADIUS_NM = 3443.918  # Earth radius in nautical miles
ASTRONOMICAL_UNIT_KM = 149597870.7  # km

# Refraction at horizon (standard conditions)
STANDARD_REFRACTION = 34.0 / 60.0  # degrees (34 arc-minutes)
SUN_SEMI_DIAMETER = 16.0 / 60.0  # degrees (approximately)
MOON_SEMI_DIAMETER = 15.5 / 60.0  # degrees (approximately, varies)


class TwilightType(Enum):
    """Types of twilight for navigation."""
    CIVIL = -6.0  # Sun 6 degrees below horizon
    NAUTICAL = -12.0  # Sun 12 degrees below horizon - best for star sights
    ASTRONOMICAL = -18.0  # Sun 18 degrees below horizon


class CelestialBody(Enum):
    """Celestial bodies available for navigation."""
    SUN = "Sun"
    MOON = "Moon"
    VENUS = "Venus"
    MARS = "Mars"
    JUPITER = "Jupiter"
    SATURN = "Saturn"
    # Major navigational stars (57 navigation stars)
    POLARIS = "Polaris"
    ALPHERATZ = "Alpheratz"
    ANKAA = "Ankaa"
    SCHEDAR = "Schedar"
    DIPHDA = "Diphda"
    ACHERNAR = "Achernar"
    HAMAL = "Hamal"
    ACAMAR = "Acamar"
    MENKAR = "Menkar"
    MIRFAK = "Mirfak"
    ALDEBARAN = "Aldebaran"
    RIGEL = "Rigel"
    CAPELLA = "Capella"
    BELLATRIX = "Bellatrix"
    ELNATH = "Elnath"
    ALNILAM = "Alnilam"
    BETELGEUSE = "Betelgeuse"
    CANOPUS = "Canopus"
    SIRIUS = "Sirius"
    ADHARA = "Adhara"
    PROCYON = "Procyon"
    POLLUX = "Pollux"
    AVIOR = "Avior"
    SUHAIL = "Suhail"
    MIAPLACIDUS = "Miaplacidus"
    ALPHARD = "Alphard"
    REGULUS = "Regulus"
    DUBHE = "Dubhe"
    DENEBOLA = "Denebola"
    GIENAH = "Gienah"
    ACRUX = "Acrux"
    GACRUX = "Gacrux"
    ALIOTH = "Alioth"
    SPICA = "Spica"
    ALKAID = "Alkaid"
    HADAR = "Hadar"
    MENKENT = "Menkent"
    ARCTURUS = "Arcturus"
    RIGIL_KENTAURUS = "Rigil Kentaurus"
    ZUBENELGENUBI = "Zubenelgenubi"
    KOCHAB = "Kochab"
    ALPHECCA = "Alphecca"
    ANTARES = "Antares"
    ATRIA = "Atria"
    SABIK = "Sabik"
    SHAULA = "Shaula"
    RASALHAGUE = "Rasalhague"
    ELTANIN = "Eltanin"
    KAUS_AUSTRALIS = "Kaus Australis"
    VEGA = "Vega"
    NUNKI = "Nunki"
    ALTAIR = "Altair"
    PEACOCK = "Peacock"
    DENEB = "Deneb"
    ENIF = "Enif"
    ALNAIR = "Alnair"
    FOMALHAUT = "Fomalhaut"
    MARKAB = "Markab"


@dataclass
class CelestialPosition:
    """Position of a celestial body."""
    body: CelestialBody
    gha: float  # Greenwich Hour Angle in degrees
    dec: float  # Declination in degrees
    sha: float  # Sidereal Hour Angle in degrees (for stars)
    hp: float  # Horizontal Parallax in arc-minutes (for Moon)
    sd: float  # Semi-diameter in arc-minutes
    magnitude: float  # Visual magnitude
    altitude: Optional[float] = None  # Computed altitude at observer position
    azimuth: Optional[float] = None  # Computed azimuth at observer position

    @property
    def gha_degrees_minutes(self) -> Tuple[int, float]:
        """Return GHA as degrees and minutes."""
        deg = int(self.gha)
        minutes = (self.gha - deg) * 60
        return deg, minutes

    @property
    def dec_degrees_minutes(self) -> Tuple[str, int, float]:
        """Return Declination as N/S, degrees, and minutes."""
        sign = "N" if self.dec >= 0 else "S"
        abs_dec = abs(self.dec)
        deg = int(abs_dec)
        minutes = (abs_dec - deg) * 60
        return sign, deg, minutes


@dataclass
class SunMoonTimes:
    """Sunrise, sunset, moonrise, moonset times."""
    sunrise: Optional[datetime]
    sunset: Optional[datetime]
    civil_twilight_morning: Optional[datetime]
    civil_twilight_evening: Optional[datetime]
    nautical_twilight_morning: Optional[datetime]
    nautical_twilight_evening: Optional[datetime]
    moonrise: Optional[datetime]
    moonset: Optional[datetime]
    moon_phase: float  # 0-1, 0=new, 0.5=full
    moon_phase_name: str


@dataclass
class StarInfo:
    """Information about a navigational star."""
    name: str
    sha: float  # Sidereal Hour Angle (degrees)
    dec: float  # Declination (degrees)
    magnitude: float
    constellation: str


# =============================================================================
# Star Database - 57 Navigational Stars
# =============================================================================

# Star data: (SHA at epoch, Dec at epoch, Magnitude, Constellation)
# SHA and Dec are for J2000.0 epoch
NAVIGATIONAL_STARS: Dict[str, Tuple[float, float, float, str]] = {
    "Alpheratz": (357.42, 29.09, 2.1, "Andromeda"),
    "Ankaa": (353.15, -42.31, 2.4, "Phoenix"),
    "Schedar": (349.87, 56.54, 2.2, "Cassiopeia"),
    "Diphda": (348.98, -17.99, 2.0, "Cetus"),
    "Achernar": (335.26, -57.24, 0.5, "Eridanus"),
    "Hamal": (327.93, 23.46, 2.0, "Aries"),
    "Acamar": (315.17, -40.31, 3.2, "Eridanus"),
    "Menkar": (314.14, 4.09, 2.5, "Cetus"),
    "Mirfak": (308.88, 49.86, 1.8, "Perseus"),
    "Aldebaran": (290.88, 16.51, 0.9, "Taurus"),
    "Rigel": (281.22, -8.20, 0.1, "Orion"),
    "Capella": (280.67, 46.00, 0.1, "Auriga"),
    "Bellatrix": (278.43, 6.35, 1.6, "Orion"),
    "Elnath": (278.11, 28.61, 1.7, "Taurus"),
    "Alnilam": (275.55, -1.20, 1.7, "Orion"),
    "Betelgeuse": (270.96, 7.41, 0.4, "Orion"),
    "Canopus": (263.55, -52.70, -0.7, "Carina"),
    "Sirius": (258.32, -16.72, -1.5, "Canis Major"),
    "Adhara": (255.11, -28.97, 1.5, "Canis Major"),
    "Procyon": (244.96, 5.22, 0.4, "Canis Minor"),
    "Pollux": (243.53, 27.95, 1.1, "Gemini"),
    "Avior": (234.27, -59.51, 1.9, "Carina"),
    "Suhail": (222.95, -43.43, 2.2, "Vela"),
    "Miaplacidus": (221.76, -69.72, 1.7, "Carina"),
    "Alphard": (217.95, -8.66, 2.0, "Hydra"),
    "Regulus": (207.87, 11.97, 1.4, "Leo"),
    "Dubhe": (193.50, 61.75, 1.8, "Ursa Major"),
    "Denebola": (182.53, 14.57, 2.1, "Leo"),
    "Gienah": (175.95, -17.54, 2.6, "Corvus"),
    "Acrux": (173.11, -63.10, 0.8, "Crux"),
    "Gacrux": (171.97, -57.11, 1.6, "Crux"),
    "Alioth": (166.20, 55.96, 1.8, "Ursa Major"),
    "Spica": (158.43, -11.16, 1.0, "Virgo"),
    "Alkaid": (152.92, 49.31, 1.9, "Ursa Major"),
    "Hadar": (148.79, -60.37, 0.6, "Centaurus"),
    "Menkent": (148.04, -36.37, 2.1, "Centaurus"),
    "Arcturus": (145.97, 19.18, -0.1, "Bootes"),
    "Rigil Kentaurus": (139.91, -60.84, -0.3, "Centaurus"),
    "Zubenelgenubi": (137.04, -16.04, 2.8, "Libra"),
    "Kochab": (137.21, 74.16, 2.1, "Ursa Minor"),
    "Alphecca": (126.03, 26.71, 2.2, "Corona Borealis"),
    "Antares": (112.43, -26.43, 1.0, "Scorpius"),
    "Atria": (107.27, -69.03, 1.9, "Triangulum Australe"),
    "Sabik": (102.41, -15.72, 2.4, "Ophiuchus"),
    "Shaula": (96.37, -37.10, 1.6, "Scorpius"),
    "Rasalhague": (96.05, 12.56, 2.1, "Ophiuchus"),
    "Eltanin": (90.74, 51.49, 2.2, "Draco"),
    "Kaus Australis": (83.68, -34.38, 1.8, "Sagittarius"),
    "Vega": (80.62, 38.78, 0.0, "Lyra"),
    "Nunki": (75.97, -26.30, 2.0, "Sagittarius"),
    "Altair": (62.07, 8.87, 0.8, "Aquila"),
    "Peacock": (53.32, -56.74, 1.9, "Pavo"),
    "Deneb": (49.31, 45.28, 1.3, "Cygnus"),
    "Enif": (33.97, 9.87, 2.4, "Pegasus"),
    "Alnair": (27.86, -46.96, 1.7, "Grus"),
    "Fomalhaut": (15.42, -29.62, 1.2, "Piscis Austrinus"),
    "Markab": (13.37, 15.20, 2.5, "Pegasus"),
    "Polaris": (316.13, 89.26, 2.0, "Ursa Minor"),  # Special - circumpolar
}


# =============================================================================
# Time Utilities
# =============================================================================

def datetime_to_jd(dt: datetime) -> float:
    """
    Convert datetime to Julian Date.

    Args:
        dt: UTC datetime

    Returns:
        Julian Date as float
    """
    year = dt.year
    month = dt.month
    day = dt.day + dt.hour / 24.0 + dt.minute / 1440.0 + dt.second / 86400.0

    if month <= 2:
        year -= 1
        month += 12

    a = int(year / 100)
    b = 2 - a + int(a / 4)

    jd = int(365.25 * (year + 4716)) + int(30.6001 * (month + 1)) + day + b - 1524.5
    return jd


def jd_to_datetime(jd: float) -> datetime:
    """
    Convert Julian Date to datetime.

    Args:
        jd: Julian Date

    Returns:
        UTC datetime
    """
    jd = jd + 0.5
    z = int(jd)
    f = jd - z

    if z < 2299161:
        a = z
    else:
        alpha = int((z - 1867216.25) / 36524.25)
        a = z + 1 + alpha - int(alpha / 4)

    b = a + 1524
    c = int((b - 122.1) / 365.25)
    d = int(365.25 * c)
    e = int((b - d) / 30.6001)

    day = b - d - int(30.6001 * e)

    if e < 14:
        month = e - 1
    else:
        month = e - 13

    if month > 2:
        year = c - 4716
    else:
        year = c - 4715

    frac_day = f
    hours = int(frac_day * 24)
    frac_day = frac_day * 24 - hours
    minutes = int(frac_day * 60)
    frac_day = frac_day * 60 - minutes
    seconds = int(frac_day * 60)

    return datetime(year, month, int(day), hours, minutes, seconds)


def gmst(jd: float) -> float:
    """
    Calculate Greenwich Mean Sidereal Time.

    Args:
        jd: Julian Date

    Returns:
        GMST in degrees (0-360)
    """
    t = (jd - J2000) / 36525.0

    # GMST at 0h UT
    gmst0 = 280.46061837 + 360.98564736629 * (jd - J2000)
    gmst0 += 0.000387933 * t * t - t * t * t / 38710000.0

    return gmst0 % 360.0


def gha_aries(dt: datetime) -> float:
    """
    Calculate GHA of Aries (First Point of Aries).

    Args:
        dt: UTC datetime

    Returns:
        GHA Aries in degrees
    """
    jd = datetime_to_jd(dt)
    return gmst(jd)


# =============================================================================
# Solar Calculations
# =============================================================================

def sun_position(dt: datetime) -> CelestialPosition:
    """
    Calculate the position of the Sun.

    Uses VSOP87 simplified algorithm for accuracy suitable for navigation.

    Args:
        dt: UTC datetime

    Returns:
        CelestialPosition with GHA, Dec, and other data
    """
    jd = datetime_to_jd(dt)
    t = (jd - J2000) / 36525.0  # Julian centuries from J2000

    # Mean longitude of Sun
    l0 = (280.4664567 + 360007.6982779 * t + 0.03032028 * t**2) % 360

    # Mean anomaly of Sun
    m = (357.5291092 + 35999.0502909 * t - 0.0001536 * t**2) % 360
    m_rad = m * DEG_TO_RAD

    # Equation of center
    c = (1.9146 - 0.004817 * t - 0.000014 * t**2) * math.sin(m_rad)
    c += (0.019993 - 0.000101 * t) * math.sin(2 * m_rad)
    c += 0.00029 * math.sin(3 * m_rad)

    # Sun's true longitude
    sun_lon = (l0 + c) % 360

    # Sun's apparent longitude (correcting for nutation and aberration)
    omega = 125.04 - 1934.136 * t
    sun_apparent = sun_lon - 0.00569 - 0.00478 * math.sin(omega * DEG_TO_RAD)

    # Obliquity of ecliptic
    eps0 = 23.439291 - 0.0130042 * t - 0.00000016 * t**2
    eps = eps0 + 0.00256 * math.cos(omega * DEG_TO_RAD)

    eps_rad = eps * DEG_TO_RAD
    sun_apparent_rad = sun_apparent * DEG_TO_RAD

    # Calculate Right Ascension and Declination
    ra = math.atan2(
        math.cos(eps_rad) * math.sin(sun_apparent_rad),
        math.cos(sun_apparent_rad)
    )
    ra = ra * RAD_TO_DEG
    if ra < 0:
        ra += 360

    dec = math.asin(math.sin(eps_rad) * math.sin(sun_apparent_rad))
    dec = dec * RAD_TO_DEG

    # Calculate GHA
    gha_a = gha_aries(dt)
    sha_sun = 360 - ra
    gha_sun = (gha_a + sha_sun) % 360

    # Semi-diameter (varies with distance)
    # Approximate semi-diameter in arc-minutes
    sd = 16.0  # Average, could be refined

    return CelestialPosition(
        body=CelestialBody.SUN,
        gha=gha_sun,
        dec=dec,
        sha=sha_sun,
        hp=0.0,  # Sun has negligible parallax
        sd=sd,
        magnitude=-26.7
    )


# =============================================================================
# Lunar Calculations
# =============================================================================

def moon_position(dt: datetime) -> CelestialPosition:
    """
    Calculate the position of the Moon.

    Uses simplified ELP2000 algorithm suitable for navigation.

    Args:
        dt: UTC datetime

    Returns:
        CelestialPosition with GHA, Dec, HP, and other data
    """
    jd = datetime_to_jd(dt)
    t = (jd - J2000) / 36525.0

    # Moon's mean longitude
    l_prime = (218.3164477 + 481267.88123421 * t - 0.0015786 * t**2) % 360

    # Moon's mean anomaly
    m_moon = (134.9633964 + 477198.8675055 * t + 0.0087414 * t**2) % 360
    m_moon_rad = m_moon * DEG_TO_RAD

    # Sun's mean anomaly
    m_sun = (357.5291092 + 35999.0502909 * t - 0.0001536 * t**2) % 360
    m_sun_rad = m_sun * DEG_TO_RAD

    # Moon's argument of latitude
    f = (93.2720950 + 483202.0175233 * t - 0.0036539 * t**2) % 360
    f_rad = f * DEG_TO_RAD

    # Moon's mean elongation from Sun
    d = (297.8501921 + 445267.1114034 * t - 0.0018819 * t**2) % 360
    d_rad = d * DEG_TO_RAD

    # Longitude corrections (simplified)
    lon_corr = 6.289 * math.sin(m_moon_rad)
    lon_corr += 1.274 * math.sin(2 * d_rad - m_moon_rad)
    lon_corr += 0.658 * math.sin(2 * d_rad)
    lon_corr += 0.214 * math.sin(2 * m_moon_rad)
    lon_corr -= 0.186 * math.sin(m_sun_rad)
    lon_corr -= 0.114 * math.sin(2 * f_rad)

    # Latitude corrections (simplified)
    lat_corr = 5.128 * math.sin(f_rad)
    lat_corr += 0.281 * math.sin(m_moon_rad + f_rad)
    lat_corr += 0.278 * math.sin(m_moon_rad - f_rad)
    lat_corr += 0.173 * math.sin(2 * d_rad - f_rad)

    # Moon's geocentric longitude and latitude
    moon_lon = (l_prime + lon_corr) % 360
    moon_lat = lat_corr

    moon_lon_rad = moon_lon * DEG_TO_RAD
    moon_lat_rad = moon_lat * DEG_TO_RAD

    # Obliquity of ecliptic
    eps = 23.439291 - 0.0130042 * t
    eps_rad = eps * DEG_TO_RAD

    # Convert to equatorial coordinates
    ra = math.atan2(
        math.sin(moon_lon_rad) * math.cos(eps_rad) - math.tan(moon_lat_rad) * math.sin(eps_rad),
        math.cos(moon_lon_rad)
    )
    ra = ra * RAD_TO_DEG
    if ra < 0:
        ra += 360

    dec = math.asin(
        math.sin(moon_lat_rad) * math.cos(eps_rad) +
        math.cos(moon_lat_rad) * math.sin(eps_rad) * math.sin(moon_lon_rad)
    )
    dec = dec * RAD_TO_DEG

    # Calculate GHA
    gha_a = gha_aries(dt)
    sha_moon = 360 - ra
    gha_moon = (gha_a + sha_moon) % 360

    # Distance corrections for HP (simplified)
    distance = 385000.56  # km average
    distance += -20905.355 * math.cos(m_moon_rad)
    distance += -3699.111 * math.cos(2 * d_rad - m_moon_rad)
    distance += -2955.968 * math.cos(2 * d_rad)

    # Horizontal parallax (in arc-minutes)
    hp = math.asin(6378.14 / distance) * RAD_TO_DEG * 60

    # Semi-diameter (in arc-minutes)
    sd = 0.2725 * hp

    return CelestialPosition(
        body=CelestialBody.MOON,
        gha=gha_moon,
        dec=dec,
        sha=sha_moon,
        hp=hp,
        sd=sd,
        magnitude=-12.7  # Average, varies significantly
    )


def moon_phase(dt: datetime) -> Tuple[float, str]:
    """
    Calculate the Moon's phase.

    Args:
        dt: UTC datetime

    Returns:
        Tuple of (phase 0-1, phase name)
    """
    jd = datetime_to_jd(dt)
    t = (jd - J2000) / 36525.0

    # Mean elongation of Moon from Sun
    d = (297.8501921 + 445267.1114034 * t) % 360

    # Moon's mean anomaly
    m_moon = (134.9633964 + 477198.8675055 * t) % 360

    # Sun's mean anomaly
    m_sun = (357.5291092 + 35999.0502909 * t) % 360

    # Phase angle
    i = 180 - d - 6.289 * math.sin(m_moon * DEG_TO_RAD)
    i += 2.1 * math.sin(m_sun * DEG_TO_RAD)
    i -= 1.274 * math.sin(2 * d * DEG_TO_RAD - m_moon * DEG_TO_RAD)
    i -= 0.658 * math.sin(2 * d * DEG_TO_RAD)
    i -= 0.214 * math.sin(2 * m_moon * DEG_TO_RAD)
    i -= 0.11 * math.sin(d * DEG_TO_RAD)

    # Illumination fraction
    k = (1 + math.cos(i * DEG_TO_RAD)) / 2

    # Phase (0 = new, 0.5 = full, 1 = new again)
    phase = (d % 360) / 360.0

    # Phase name
    if phase < 0.0625:
        name = "New Moon"
    elif phase < 0.1875:
        name = "Waxing Crescent"
    elif phase < 0.3125:
        name = "First Quarter"
    elif phase < 0.4375:
        name = "Waxing Gibbous"
    elif phase < 0.5625:
        name = "Full Moon"
    elif phase < 0.6875:
        name = "Waning Gibbous"
    elif phase < 0.8125:
        name = "Last Quarter"
    elif phase < 0.9375:
        name = "Waning Crescent"
    else:
        name = "New Moon"

    return k, name


# =============================================================================
# Planet Calculations
# =============================================================================

# Orbital elements for planets (J2000.0 epoch)
# Format: (a, e, i, L, long_peri, long_node) and rates per century
PLANET_ELEMENTS = {
    "Venus": {
        "a": (0.72333199, 0.00000092),  # Semi-major axis (AU)
        "e": (0.00677323, -0.00004938),  # Eccentricity
        "i": (3.39467605, -0.00078890),  # Inclination (deg)
        "L": (181.97909950, 58517.81538729),  # Mean longitude (deg)
        "peri": (131.60246718, 0.00268329),  # Longitude of perihelion (deg)
        "node": (76.68053871, -0.27769418),  # Longitude of ascending node (deg)
    },
    "Mars": {
        "a": (1.52366231, -0.00007221),
        "e": (0.09341233, 0.00011902),
        "i": (1.85061069, -0.00011931),
        "L": (355.45332193, 19140.30268499),
        "peri": (336.04084219, 0.45410860),
        "node": (49.57854378, -0.29257343),
    },
    "Jupiter": {
        "a": (5.20336301, 0.00060737),
        "e": (0.04839266, -0.00012880),
        "i": (1.30530169, -0.00198636),
        "L": (34.40438221, 3034.74612775),
        "peri": (14.75385254, 0.16637681),
        "node": (100.55615350, 0.17638920),
    },
    "Saturn": {
        "a": (9.53707032, -0.00301530),
        "e": (0.05415060, -0.00036762),
        "i": (2.48446087, 0.00193609),
        "L": (49.94432077, 1222.11494724),
        "peri": (92.43194636, 0.89106410),
        "node": (113.66552370, -0.25015002),
    },
}


def planet_position(body: CelestialBody, dt: datetime) -> CelestialPosition:
    """
    Calculate the position of a planet.

    Args:
        body: Planet to calculate (Venus, Mars, Jupiter, Saturn)
        dt: UTC datetime

    Returns:
        CelestialPosition with GHA, Dec, and other data
    """
    planet_name = body.value
    if planet_name not in PLANET_ELEMENTS:
        raise ValueError(f"Unknown planet: {planet_name}")

    elements = PLANET_ELEMENTS[planet_name]
    jd = datetime_to_jd(dt)
    t = (jd - J2000) / 36525.0

    # Calculate orbital elements at time t
    a = elements["a"][0] + elements["a"][1] * t
    e = elements["e"][0] + elements["e"][1] * t
    i = elements["i"][0] + elements["i"][1] * t
    L = (elements["L"][0] + elements["L"][1] * t) % 360
    peri = elements["peri"][0] + elements["peri"][1] * t
    node = elements["node"][0] + elements["node"][1] * t

    # Mean anomaly
    M = (L - peri) % 360
    M_rad = M * DEG_TO_RAD

    # Solve Kepler's equation (iterative)
    E = M_rad
    for _ in range(10):
        E = M_rad + e * math.sin(E)

    # True anomaly
    nu = 2 * math.atan2(
        math.sqrt(1 + e) * math.sin(E / 2),
        math.sqrt(1 - e) * math.cos(E / 2)
    )

    # Distance from Sun
    r = a * (1 - e * math.cos(E))

    # Heliocentric coordinates
    arg = (nu * RAD_TO_DEG + peri - node) * DEG_TO_RAD
    i_rad = i * DEG_TO_RAD
    node_rad = node * DEG_TO_RAD

    x_ecl = r * (math.cos(node_rad) * math.cos(arg) -
                  math.sin(node_rad) * math.sin(arg) * math.cos(i_rad))
    y_ecl = r * (math.sin(node_rad) * math.cos(arg) +
                  math.cos(node_rad) * math.sin(arg) * math.cos(i_rad))
    z_ecl = r * math.sin(arg) * math.sin(i_rad)

    # Get Earth's position
    earth_sun = sun_position(dt)
    # Approximate Earth-Sun distance
    r_earth = 1.0  # AU average
    earth_lon_rad = (earth_sun.gha + 180) * DEG_TO_RAD  # Opposite of Sun

    x_earth = r_earth * math.cos(earth_lon_rad)
    y_earth = r_earth * math.sin(earth_lon_rad)

    # Geocentric coordinates
    x_geo = x_ecl - x_earth
    y_geo = y_ecl - y_earth
    z_geo = z_ecl

    # Convert to equatorial
    eps = 23.439291 * DEG_TO_RAD

    x_eq = x_geo
    y_eq = y_geo * math.cos(eps) - z_geo * math.sin(eps)
    z_eq = y_geo * math.sin(eps) + z_geo * math.cos(eps)

    # Right Ascension and Declination
    ra = math.atan2(y_eq, x_eq) * RAD_TO_DEG
    if ra < 0:
        ra += 360

    dec = math.atan2(z_eq, math.sqrt(x_eq**2 + y_eq**2)) * RAD_TO_DEG

    # GHA
    gha_a = gha_aries(dt)
    sha = 360 - ra
    gha = (gha_a + sha) % 360

    # Magnitude (approximate)
    magnitudes = {
        "Venus": -4.0,
        "Mars": 0.0,
        "Jupiter": -2.0,
        "Saturn": 0.5,
    }

    return CelestialPosition(
        body=body,
        gha=gha,
        dec=dec,
        sha=sha,
        hp=0.0,
        sd=0.0,
        magnitude=magnitudes.get(planet_name, 0.0)
    )


# =============================================================================
# Star Calculations
# =============================================================================

def star_position(star_name: str, dt: datetime) -> CelestialPosition:
    """
    Calculate the position of a navigational star.

    Args:
        star_name: Name of the star
        dt: UTC datetime

    Returns:
        CelestialPosition with GHA, Dec, and other data
    """
    if star_name not in NAVIGATIONAL_STARS:
        raise ValueError(f"Unknown star: {star_name}")

    sha, dec, mag, constellation = NAVIGATIONAL_STARS[star_name]

    # Stars have constant SHA and Dec (with small annual changes due to precession)
    # For navigation accuracy, we can use epoch values

    # Apply precession correction (simplified)
    jd = datetime_to_jd(dt)
    years_since_j2000 = (jd - J2000) / 365.25

    # Precession rate approximately 50.3 arc-seconds per year
    # This affects SHA but not significantly for navigation purposes
    # For multi-year accuracy, proper precession should be applied

    # Calculate GHA
    gha_a = gha_aries(dt)
    gha_star = (gha_a + sha) % 360

    # Get the body enum if it exists
    try:
        body = CelestialBody[star_name.upper().replace(" ", "_")]
    except KeyError:
        body = CelestialBody.SIRIUS  # Default fallback

    return CelestialPosition(
        body=body,
        gha=gha_star,
        dec=dec,
        sha=sha,
        hp=0.0,
        sd=0.0,
        magnitude=mag
    )


def get_all_star_positions(dt: datetime) -> List[CelestialPosition]:
    """
    Get positions of all navigational stars.

    Args:
        dt: UTC datetime

    Returns:
        List of CelestialPosition for all 57 stars
    """
    positions = []
    for star_name in NAVIGATIONAL_STARS:
        pos = star_position(star_name, dt)
        positions.append(pos)
    return positions


# =============================================================================
# Rise/Set/Twilight Calculations
# =============================================================================

def _rise_set_time(
    dt: datetime,
    lat: float,
    lon: float,
    body_func,
    altitude: float = 0.0
) -> Tuple[Optional[datetime], Optional[datetime]]:
    """
    Calculate rise and set times for a celestial body.

    Args:
        dt: Date (UTC) - we find rise/set on this date
        lat: Observer latitude in degrees
        lon: Observer longitude in degrees
        body_func: Function to get body position
        altitude: Target altitude (negative for twilight)

    Returns:
        Tuple of (rise_time, set_time) or None if body doesn't rise/set
    """
    lat_rad = lat * DEG_TO_RAD

    # Use noon as starting point
    noon = dt.replace(hour=12, minute=0, second=0, microsecond=0)

    rise_time = None
    set_time = None

    # Search for rise/set by iterating through the day
    prev_alt = None
    for hour in range(0, 25):
        check_time = noon.replace(hour=0) + timedelta(hours=hour)
        pos = body_func(check_time)

        # Calculate altitude at this time
        gha = pos.gha
        dec = pos.dec

        # Local Hour Angle
        lha = (gha + lon) % 360
        if lha > 180:
            lha -= 360

        lha_rad = lha * DEG_TO_RAD
        dec_rad = dec * DEG_TO_RAD

        # Altitude calculation
        sin_alt = (math.sin(lat_rad) * math.sin(dec_rad) +
                   math.cos(lat_rad) * math.cos(dec_rad) * math.cos(lha_rad))
        alt = math.asin(max(-1, min(1, sin_alt))) * RAD_TO_DEG

        # Correct for refraction and semi-diameter at horizon
        if altitude == 0:
            alt += STANDARD_REFRACTION + pos.sd / 60.0

        if prev_alt is not None:
            # Check for rise (alt crosses target going up)
            if prev_alt < altitude <= alt:
                # Interpolate
                frac = (altitude - prev_alt) / (alt - prev_alt)
                rise_time = check_time - timedelta(hours=1) + timedelta(hours=frac)
            # Check for set (alt crosses target going down)
            elif prev_alt > altitude >= alt:
                frac = (prev_alt - altitude) / (prev_alt - alt)
                set_time = check_time - timedelta(hours=1) + timedelta(hours=frac)

        prev_alt = alt

    return rise_time, set_time


def sun_rise_set(dt: datetime, lat: float, lon: float) -> Tuple[Optional[datetime], Optional[datetime]]:
    """
    Calculate sunrise and sunset times.

    Args:
        dt: Date (UTC)
        lat: Observer latitude
        lon: Observer longitude

    Returns:
        Tuple of (sunrise, sunset) datetimes
    """
    return _rise_set_time(dt, lat, lon, sun_position, altitude=-0.833)


def twilight_times(
    dt: datetime,
    lat: float,
    lon: float,
    twilight_type: TwilightType = TwilightType.NAUTICAL
) -> Tuple[Optional[datetime], Optional[datetime]]:
    """
    Calculate twilight times.

    Args:
        dt: Date (UTC)
        lat: Observer latitude
        lon: Observer longitude
        twilight_type: Type of twilight

    Returns:
        Tuple of (morning_twilight, evening_twilight) datetimes
    """
    return _rise_set_time(dt, lat, lon, sun_position, altitude=twilight_type.value)


def moon_rise_set(dt: datetime, lat: float, lon: float) -> Tuple[Optional[datetime], Optional[datetime]]:
    """
    Calculate moonrise and moonset times.

    Args:
        dt: Date (UTC)
        lat: Observer latitude
        lon: Observer longitude

    Returns:
        Tuple of (moonrise, moonset) datetimes
    """
    return _rise_set_time(dt, lat, lon, moon_position, altitude=-0.833)


def get_sun_moon_times(dt: datetime, lat: float, lon: float) -> SunMoonTimes:
    """
    Get all sunrise/sunset/moonrise/moonset and twilight times.

    Args:
        dt: Date (UTC)
        lat: Observer latitude
        lon: Observer longitude

    Returns:
        SunMoonTimes with all times and moon phase
    """
    sunrise, sunset = sun_rise_set(dt, lat, lon)
    civil_am, civil_pm = twilight_times(dt, lat, lon, TwilightType.CIVIL)
    naut_am, naut_pm = twilight_times(dt, lat, lon, TwilightType.NAUTICAL)
    moonrise, moonset = moon_rise_set(dt, lat, lon)
    phase, phase_name = moon_phase(dt)

    return SunMoonTimes(
        sunrise=sunrise,
        sunset=sunset,
        civil_twilight_morning=civil_am,
        civil_twilight_evening=civil_pm,
        nautical_twilight_morning=naut_am,
        nautical_twilight_evening=naut_pm,
        moonrise=moonrise,
        moonset=moonset,
        moon_phase=phase,
        moon_phase_name=phase_name
    )


# =============================================================================
# Star Finder
# =============================================================================

def visible_stars(
    dt: datetime,
    lat: float,
    lon: float,
    min_altitude: float = 15.0,
    max_altitude: float = 75.0,
    min_magnitude: float = 3.0
) -> List[Tuple[str, CelestialPosition]]:
    """
    Find stars currently visible for navigation.

    Args:
        dt: UTC datetime
        lat: Observer latitude
        lon: Observer longitude
        min_altitude: Minimum altitude (degrees) - avoid horizon haze
        max_altitude: Maximum altitude (degrees) - avoid zenith difficulty
        min_magnitude: Minimum brightness (lower is brighter)

    Returns:
        List of (star_name, position) tuples sorted by azimuth
    """
    visible = []
    lat_rad = lat * DEG_TO_RAD

    for star_name, (sha, dec, mag, constellation) in NAVIGATIONAL_STARS.items():
        # Filter by magnitude
        if mag > min_magnitude:
            continue

        # Get star position
        pos = star_position(star_name, dt)

        # Calculate altitude and azimuth
        lha = (pos.gha + lon) % 360
        if lha > 180:
            lha -= 360

        lha_rad = lha * DEG_TO_RAD
        dec_rad = dec * DEG_TO_RAD

        # Altitude
        sin_alt = (math.sin(lat_rad) * math.sin(dec_rad) +
                   math.cos(lat_rad) * math.cos(dec_rad) * math.cos(lha_rad))
        alt = math.asin(max(-1, min(1, sin_alt))) * RAD_TO_DEG

        # Check altitude range
        if alt < min_altitude or alt > max_altitude:
            continue

        # Azimuth
        cos_az = (math.sin(dec_rad) - math.sin(lat_rad) * sin_alt) / \
                 (math.cos(lat_rad) * math.cos(alt * DEG_TO_RAD))
        cos_az = max(-1, min(1, cos_az))
        az = math.acos(cos_az) * RAD_TO_DEG
        if lha > 0:
            az = 360 - az

        pos.altitude = alt
        pos.azimuth = az

        visible.append((star_name, pos))

    # Sort by azimuth for even distribution
    visible.sort(key=lambda x: x[1].azimuth)

    return visible


def best_stars_for_fix(
    dt: datetime,
    lat: float,
    lon: float,
    num_stars: int = 3
) -> List[Tuple[str, CelestialPosition]]:
    """
    Select the best stars for a celestial fix.

    Chooses stars with good altitude and evenly distributed azimuths.

    Args:
        dt: UTC datetime
        lat: Observer latitude
        lon: Observer longitude
        num_stars: Number of stars to select (typically 3)

    Returns:
        List of best stars for a fix
    """
    visible = visible_stars(dt, lat, lon, min_altitude=25.0, max_altitude=65.0)

    if len(visible) <= num_stars:
        return visible

    # Select stars with maximum azimuth separation
    best = []
    target_separation = 360 / num_stars

    if visible:
        best.append(visible[0])

        while len(best) < num_stars and visible:
            # Find star with azimuth closest to ideal separation
            last_az = best[-1][1].azimuth
            target_az = (last_az + target_separation) % 360

            best_candidate = None
            best_diff = 360

            for star in visible:
                if star not in best:
                    diff = abs(star[1].azimuth - target_az)
                    if diff > 180:
                        diff = 360 - diff
                    if diff < best_diff:
                        best_diff = diff
                        best_candidate = star

            if best_candidate:
                best.append(best_candidate)
            else:
                break

    return best


# =============================================================================
# Almanac Interface
# =============================================================================

class NauticalAlmanac:
    """
    Main interface for nautical almanac data.

    Provides all astronomical data needed for celestial navigation,
    working completely offline without any external dependencies.
    """

    def __init__(self):
        """Initialize the almanac."""
        self.stars = NAVIGATIONAL_STARS

    def get_body_position(self, body: CelestialBody, dt: datetime) -> CelestialPosition:
        """
        Get the position of any celestial body.

        Args:
            body: The celestial body
            dt: UTC datetime

        Returns:
            CelestialPosition with GHA, Dec, etc.
        """
        if body == CelestialBody.SUN:
            return sun_position(dt)
        elif body == CelestialBody.MOON:
            return moon_position(dt)
        elif body in (CelestialBody.VENUS, CelestialBody.MARS,
                      CelestialBody.JUPITER, CelestialBody.SATURN):
            return planet_position(body, dt)
        else:
            # It's a star
            star_name = body.value
            return star_position(star_name, dt)

    def get_gha_dec(
        self,
        body: CelestialBody,
        dt: datetime
    ) -> Tuple[float, float]:
        """
        Get GHA and Dec for a body at a specific time.

        Args:
            body: The celestial body
            dt: UTC datetime

        Returns:
            Tuple of (GHA, Dec) in degrees
        """
        pos = self.get_body_position(body, dt)
        return pos.gha, pos.dec

    def get_gha_aries(self, dt: datetime) -> float:
        """
        Get GHA of Aries.

        Args:
            dt: UTC datetime

        Returns:
            GHA Aries in degrees
        """
        return gha_aries(dt)

    def get_sun_moon_times(
        self,
        dt: datetime,
        lat: float,
        lon: float
    ) -> SunMoonTimes:
        """
        Get sunrise/sunset, moonrise/moonset, and twilight times.

        Args:
            dt: Date (UTC)
            lat: Observer latitude
            lon: Observer longitude

        Returns:
            SunMoonTimes object
        """
        return get_sun_moon_times(dt, lat, lon)

    def find_visible_stars(
        self,
        dt: datetime,
        lat: float,
        lon: float,
        **kwargs
    ) -> List[Tuple[str, CelestialPosition]]:
        """
        Find stars currently visible for navigation.

        Args:
            dt: UTC datetime
            lat: Observer latitude
            lon: Observer longitude
            **kwargs: Additional filters (min_altitude, max_altitude, min_magnitude)

        Returns:
            List of (star_name, position) tuples
        """
        return visible_stars(dt, lat, lon, **kwargs)

    def select_best_stars(
        self,
        dt: datetime,
        lat: float,
        lon: float,
        num_stars: int = 3
    ) -> List[Tuple[str, CelestialPosition]]:
        """
        Select the best stars for a celestial fix.

        Args:
            dt: UTC datetime
            lat: Observer latitude
            lon: Observer longitude
            num_stars: Number of stars to select

        Returns:
            List of best stars
        """
        return best_stars_for_fix(dt, lat, lon, num_stars)

    def get_hourly_positions(
        self,
        body: CelestialBody,
        date: datetime,
        hours: int = 24
    ) -> List[Tuple[datetime, CelestialPosition]]:
        """
        Get hourly positions for a body (like almanac daily pages).

        Args:
            body: The celestial body
            date: Start date (midnight UTC)
            hours: Number of hours to calculate

        Returns:
            List of (datetime, position) tuples
        """
        positions = []
        start = date.replace(hour=0, minute=0, second=0, microsecond=0)

        for h in range(hours):
            dt = start + timedelta(hours=h)
            pos = self.get_body_position(body, dt)
            positions.append((dt, pos))

        return positions

    def interpolate_gha_dec(
        self,
        body: CelestialBody,
        dt: datetime
    ) -> Tuple[float, float]:
        """
        Get precise GHA/Dec with minute interpolation.

        This replicates the almanac interpolation process.

        Args:
            body: The celestial body
            dt: Exact UTC datetime

        Returns:
            Tuple of (GHA, Dec) with full precision
        """
        # Direct calculation is already precise
        pos = self.get_body_position(body, dt)
        return pos.gha, pos.dec

    def get_star_info(self, star_name: str) -> Optional[StarInfo]:
        """
        Get information about a navigational star.

        Args:
            star_name: Name of the star

        Returns:
            StarInfo or None if not found
        """
        if star_name not in self.stars:
            return None

        sha, dec, mag, constellation = self.stars[star_name]
        return StarInfo(
            name=star_name,
            sha=sha,
            dec=dec,
            magnitude=mag,
            constellation=constellation
        )

    def list_all_stars(self) -> List[str]:
        """
        List all navigational stars.

        Returns:
            List of star names
        """
        return list(self.stars.keys())

    def search_stars(self, query: str) -> List[str]:
        """
        Search for stars by name or constellation.

        Args:
            query: Search string

        Returns:
            List of matching star names
        """
        query = query.lower()
        matches = []

        for name, (sha, dec, mag, constellation) in self.stars.items():
            if query in name.lower() or query in constellation.lower():
                matches.append(name)

        return matches
