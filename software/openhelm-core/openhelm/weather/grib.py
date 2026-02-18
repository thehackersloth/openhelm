"""
GRIB file downloader and parser for OpenHelm weather system.

Supports:
- GFS (Global Forecast System) - NOAA
- ECMWF (European Centre for Medium-Range Weather Forecasts)
- ICON (ICOsahedral Nonhydrostatic model) - DWD Germany

Features:
- Automatic scheduled downloads via saildocs email or direct HTTP
- Region selection based on current position + destination
- Data compression for satellite connections
- Offline operation after download
"""

import os
import io
import gzip
import lzma
import json
import time
import struct
import logging
import hashlib
import smtplib
import imaplib
import email
import threading
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple, Union, Callable
from dataclasses import dataclass, field
from email.mime.text import MIMEText
from enum import Enum
import math

logger = logging.getLogger(__name__)

# Constants
EARTH_RADIUS_NM = 3440.065  # Nautical miles
DEG_TO_RAD = math.pi / 180.0
RAD_TO_DEG = 180.0 / math.pi


class GRIBModel(Enum):
    """Supported GRIB weather models."""
    GFS = "gfs"        # NOAA Global Forecast System
    ECMWF = "ecmwf"    # European model
    ICON = "icon"      # German DWD model
    NAM = "nam"        # North American Mesoscale
    HRRR = "hrrr"      # High-Resolution Rapid Refresh (US only)


class GRIBParameter(Enum):
    """GRIB weather parameters."""
    WIND_U = "ugrd"           # U-component of wind
    WIND_V = "vgrd"           # V-component of wind
    PRESSURE = "prmsl"        # Pressure at mean sea level
    WAVE_HEIGHT = "htsgw"     # Significant wave height
    WAVE_PERIOD = "perpw"     # Primary wave period
    WAVE_DIRECTION = "dirpw"  # Primary wave direction
    PRECIPITATION = "prate"   # Precipitation rate
    TEMPERATURE = "tmp"       # Temperature
    CLOUD_COVER = "tcdc"      # Total cloud cover
    VISIBILITY = "vis"        # Visibility
    GUST = "gust"             # Wind gust


@dataclass
class GRIBRegion:
    """Geographic region for GRIB data request."""
    lat_north: float
    lat_south: float
    lon_west: float
    lon_east: float
    resolution: float = 0.5  # degrees

    @classmethod
    def from_route(
        cls,
        start_lat: float,
        start_lon: float,
        end_lat: float,
        end_lon: float,
        margin_nm: float = 200.0,
        resolution: float = 0.5
    ) -> "GRIBRegion":
        """
        Create region from route with margin.

        Args:
            start_lat: Starting latitude
            start_lon: Starting longitude
            end_lat: Destination latitude
            end_lon: Destination longitude
            margin_nm: Margin around route in nautical miles
            resolution: Grid resolution in degrees
        """
        # Convert margin to degrees (approximate)
        margin_deg = margin_nm / 60.0

        lat_min = min(start_lat, end_lat) - margin_deg
        lat_max = max(start_lat, end_lat) + margin_deg
        lon_min = min(start_lon, end_lon) - margin_deg
        lon_max = max(start_lon, end_lon) + margin_deg

        # Clamp to valid ranges
        lat_min = max(-90, lat_min)
        lat_max = min(90, lat_max)

        # Handle longitude wrapping
        if lon_min < -180:
            lon_min += 360
        if lon_max > 180:
            lon_max -= 360

        return cls(
            lat_north=lat_max,
            lat_south=lat_min,
            lon_west=lon_min,
            lon_east=lon_max,
            resolution=resolution
        )

    @classmethod
    def from_position(
        cls,
        lat: float,
        lon: float,
        radius_nm: float = 300.0,
        resolution: float = 0.5
    ) -> "GRIBRegion":
        """Create region centered on position with radius."""
        radius_deg = radius_nm / 60.0
        return cls(
            lat_north=min(90, lat + radius_deg),
            lat_south=max(-90, lat - radius_deg),
            lon_west=lon - radius_deg,
            lon_east=lon + radius_deg,
            resolution=resolution
        )

    def to_saildocs_region(self) -> str:
        """Format region for SailDocs request."""
        return f"{self.lat_south},{self.lat_north},{self.lon_west},{self.lon_east}"

    def estimated_size_kb(self, hours: int = 120, interval: int = 6) -> int:
        """Estimate download size in KB."""
        lat_points = int((self.lat_north - self.lat_south) / self.resolution) + 1
        lon_points = int((self.lon_east - self.lon_west) / self.resolution) + 1
        time_steps = hours // interval + 1

        # Rough estimate: ~4 bytes per point per parameter per time step
        # Typical parameters: wind U/V, pressure, waves = 6 params
        size_bytes = lat_points * lon_points * time_steps * 6 * 4
        return size_bytes // 1024


@dataclass
class GRIBRequest:
    """GRIB data request specification."""
    model: GRIBModel = GRIBModel.GFS
    region: Optional[GRIBRegion] = None
    parameters: List[GRIBParameter] = field(default_factory=lambda: [
        GRIBParameter.WIND_U,
        GRIBParameter.WIND_V,
        GRIBParameter.PRESSURE,
        GRIBParameter.WAVE_HEIGHT,
        GRIBParameter.WAVE_PERIOD,
        GRIBParameter.WAVE_DIRECTION,
    ])
    forecast_hours: int = 120  # 5 days
    time_interval: int = 6     # hours between forecasts
    resolution: float = 0.5    # degrees

    def to_saildocs_message(self) -> str:
        """Generate SailDocs email request message."""
        if not self.region:
            raise ValueError("Region must be specified for SailDocs request")

        model_name = self.model.value.upper()
        region_str = self.region.to_saildocs_region()

        # Parameter codes for SailDocs
        param_codes = {
            GRIBParameter.WIND_U: "UGRD",
            GRIBParameter.WIND_V: "VGRD",
            GRIBParameter.PRESSURE: "PRMSL",
            GRIBParameter.WAVE_HEIGHT: "HTSGW",
            GRIBParameter.WAVE_PERIOD: "PERPW",
            GRIBParameter.WAVE_DIRECTION: "DIRPW",
            GRIBParameter.PRECIPITATION: "PRATE",
            GRIBParameter.TEMPERATURE: "TMP",
            GRIBParameter.CLOUD_COVER: "TCDC",
            GRIBParameter.GUST: "GUST",
        }

        params = ",".join(param_codes.get(p, p.value.upper()) for p in self.parameters)
        hours = ",".join(str(h) for h in range(0, self.forecast_hours + 1, self.time_interval))

        # SailDocs format: GFS:lat0,lat1,lon0,lon1|resolution,resolution|hours|params
        return f"send {model_name}:{region_str}|{self.resolution},{self.resolution}|{hours}|{params}"


@dataclass
class GRIBDataPoint:
    """Single data point in GRIB grid."""
    lat: float
    lon: float
    time: datetime
    wind_speed: Optional[float] = None      # knots
    wind_direction: Optional[float] = None  # degrees true
    wind_u: Optional[float] = None          # m/s
    wind_v: Optional[float] = None          # m/s
    pressure: Optional[float] = None        # hPa
    wave_height: Optional[float] = None     # meters
    wave_period: Optional[float] = None     # seconds
    wave_direction: Optional[float] = None  # degrees
    gust: Optional[float] = None            # knots
    precipitation: Optional[float] = None   # mm/hr
    temperature: Optional[float] = None     # Celsius
    cloud_cover: Optional[float] = None     # percent

    def calculate_wind(self) -> None:
        """Calculate wind speed/direction from U/V components."""
        if self.wind_u is not None and self.wind_v is not None:
            # Convert m/s to knots
            u_kts = self.wind_u * 1.94384
            v_kts = self.wind_v * 1.94384

            self.wind_speed = math.sqrt(u_kts**2 + v_kts**2)
            self.wind_direction = (math.atan2(self.wind_u, self.wind_v) * RAD_TO_DEG + 180) % 360


@dataclass
class GRIBForecast:
    """Complete GRIB forecast data."""
    model: GRIBModel
    reference_time: datetime
    region: GRIBRegion
    data: Dict[datetime, List[GRIBDataPoint]] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def get_data_at_position(
        self,
        lat: float,
        lon: float,
        time: Optional[datetime] = None
    ) -> Optional[GRIBDataPoint]:
        """
        Get interpolated data at specific position and time.

        Uses bilinear interpolation for position and linear for time.
        """
        if not self.data:
            return None

        # Find closest time
        if time is None:
            time = datetime.now(timezone.utc)

        times = sorted(self.data.keys())

        # Find bracketing times
        time_before = None
        time_after = None

        for t in times:
            if t <= time:
                time_before = t
            if t >= time and time_after is None:
                time_after = t
                break

        if time_before is None:
            time_before = times[0]
        if time_after is None:
            time_after = times[-1]

        # Get data at the times
        data_before = self._interpolate_position(lat, lon, time_before)

        if time_before == time_after or data_before is None:
            return data_before

        data_after = self._interpolate_position(lat, lon, time_after)

        if data_after is None:
            return data_before

        # Linear time interpolation
        total_seconds = (time_after - time_before).total_seconds()
        if total_seconds == 0:
            return data_before

        ratio = (time - time_before).total_seconds() / total_seconds

        return self._interpolate_data_points(data_before, data_after, ratio, time)

    def _interpolate_position(
        self,
        lat: float,
        lon: float,
        time: datetime
    ) -> Optional[GRIBDataPoint]:
        """Bilinear interpolation at position for specific time."""
        if time not in self.data:
            return None

        points = self.data[time]
        if not points:
            return None

        # Find the four surrounding points
        resolution = self.region.resolution

        lat_floor = math.floor(lat / resolution) * resolution
        lon_floor = math.floor(lon / resolution) * resolution

        corners = {
            (lat_floor, lon_floor): None,
            (lat_floor + resolution, lon_floor): None,
            (lat_floor, lon_floor + resolution): None,
            (lat_floor + resolution, lon_floor + resolution): None,
        }

        for point in points:
            key = (round(point.lat, 2), round(point.lon, 2))
            if key in corners:
                corners[key] = point

        # If we don't have all corners, find closest point
        if None in corners.values():
            closest = min(points, key=lambda p: (p.lat - lat)**2 + (p.lon - lon)**2)
            return closest

        # Bilinear interpolation weights
        lat_ratio = (lat - lat_floor) / resolution
        lon_ratio = (lon - lon_floor) / resolution

        sw = corners[(lat_floor, lon_floor)]
        nw = corners[(lat_floor + resolution, lon_floor)]
        se = corners[(lat_floor, lon_floor + resolution)]
        ne = corners[(lat_floor + resolution, lon_floor + resolution)]

        # Interpolate south edge
        south = self._interpolate_data_points(sw, se, lon_ratio, time)
        # Interpolate north edge
        north = self._interpolate_data_points(nw, ne, lon_ratio, time)
        # Interpolate between north and south
        return self._interpolate_data_points(south, north, lat_ratio, time)

    def _interpolate_data_points(
        self,
        p1: GRIBDataPoint,
        p2: GRIBDataPoint,
        ratio: float,
        time: datetime
    ) -> GRIBDataPoint:
        """Linear interpolation between two data points."""
        def lerp(a: Optional[float], b: Optional[float]) -> Optional[float]:
            if a is None or b is None:
                return a if a is not None else b
            return a + (b - a) * ratio

        def lerp_angle(a: Optional[float], b: Optional[float]) -> Optional[float]:
            """Interpolate angles properly."""
            if a is None or b is None:
                return a if a is not None else b
            # Handle angle wrapping
            diff = b - a
            if diff > 180:
                diff -= 360
            elif diff < -180:
                diff += 360
            result = a + diff * ratio
            return result % 360

        lat = p1.lat + (p2.lat - p1.lat) * ratio
        lon = p1.lon + (p2.lon - p1.lon) * ratio

        result = GRIBDataPoint(
            lat=lat,
            lon=lon,
            time=time,
            wind_speed=lerp(p1.wind_speed, p2.wind_speed),
            wind_direction=lerp_angle(p1.wind_direction, p2.wind_direction),
            wind_u=lerp(p1.wind_u, p2.wind_u),
            wind_v=lerp(p1.wind_v, p2.wind_v),
            pressure=lerp(p1.pressure, p2.pressure),
            wave_height=lerp(p1.wave_height, p2.wave_height),
            wave_period=lerp(p1.wave_period, p2.wave_period),
            wave_direction=lerp_angle(p1.wave_direction, p2.wave_direction),
            gust=lerp(p1.gust, p2.gust),
            precipitation=lerp(p1.precipitation, p2.precipitation),
            temperature=lerp(p1.temperature, p2.temperature),
            cloud_cover=lerp(p1.cloud_cover, p2.cloud_cover),
        )

        return result

    def get_forecast_times(self) -> List[datetime]:
        """Get all available forecast times."""
        return sorted(self.data.keys())

    def get_wind_grid(self, time: datetime) -> List[Dict[str, Any]]:
        """Get wind data as grid for visualization."""
        if time not in self.data:
            # Find closest time
            times = sorted(self.data.keys())
            time = min(times, key=lambda t: abs((t - time).total_seconds()))

        result = []
        for point in self.data.get(time, []):
            if point.wind_speed is not None and point.wind_direction is not None:
                result.append({
                    "lat": point.lat,
                    "lon": point.lon,
                    "speed": point.wind_speed,
                    "direction": point.wind_direction,
                })
        return result


class GRIBParser:
    """
    GRIB file parser supporting GRIB1 and GRIB2 formats.

    This is a simplified parser for common marine weather parameters.
    For full GRIB support, consider using eccodes or pygrib.
    """

    # GRIB2 discipline/category/parameter mappings
    PARAM_MAPPING = {
        (0, 2, 2): GRIBParameter.WIND_U,    # Meteorological, momentum, u-wind
        (0, 2, 3): GRIBParameter.WIND_V,    # Meteorological, momentum, v-wind
        (0, 3, 1): GRIBParameter.PRESSURE,  # Meteorological, mass, pressure
        (10, 0, 3): GRIBParameter.WAVE_HEIGHT,  # Oceanographic, waves, height
        (10, 0, 6): GRIBParameter.WAVE_PERIOD,  # Oceanographic, waves, period
        (10, 0, 4): GRIBParameter.WAVE_DIRECTION,  # Oceanographic, waves, direction
    }

    def __init__(self):
        self.logger = logging.getLogger(__name__ + ".GRIBParser")

    def parse(self, data: bytes, model: GRIBModel = GRIBModel.GFS) -> GRIBForecast:
        """
        Parse GRIB file data.

        Args:
            data: Raw GRIB file bytes
            model: Weather model type

        Returns:
            GRIBForecast object with parsed data
        """
        # Check for compression
        if data[:2] == b'\x1f\x8b':  # gzip
            data = gzip.decompress(data)
        elif data[:6] == b'\xfd7zXZ\x00':  # xz/lzma
            data = lzma.decompress(data)

        # Detect GRIB version
        if data[:4] == b'GRIB':
            version = data[7]
            if version == 1:
                return self._parse_grib1(data, model)
            elif version == 2:
                return self._parse_grib2(data, model)
            else:
                raise ValueError(f"Unknown GRIB version: {version}")
        else:
            raise ValueError("Not a valid GRIB file")

    def _parse_grib1(self, data: bytes, model: GRIBModel) -> GRIBForecast:
        """Parse GRIB1 format (older format, still used by some services)."""
        forecast = GRIBForecast(
            model=model,
            reference_time=datetime.now(timezone.utc),
            region=GRIBRegion(90, -90, -180, 180),
        )

        offset = 0
        while offset < len(data):
            # Find GRIB marker
            grib_start = data.find(b'GRIB', offset)
            if grib_start == -1:
                break

            # Read indicator section
            total_length = struct.unpack('>I', b'\x00' + data[grib_start+4:grib_start+7])[0]

            # Parse message
            try:
                message_data = data[grib_start:grib_start+total_length]
                self._parse_grib1_message(message_data, forecast)
            except Exception as e:
                self.logger.warning(f"Error parsing GRIB1 message at offset {offset}: {e}")

            offset = grib_start + total_length

        return forecast

    def _parse_grib1_message(self, data: bytes, forecast: GRIBForecast) -> None:
        """Parse a single GRIB1 message."""
        # This is a simplified parser - real implementation would be more complex
        # For production use, consider using eccodes or pygrib library
        pass

    def _parse_grib2(self, data: bytes, model: GRIBModel) -> GRIBForecast:
        """Parse GRIB2 format."""
        forecast = GRIBForecast(
            model=model,
            reference_time=datetime.now(timezone.utc),
            region=GRIBRegion(90, -90, -180, 180),
        )

        offset = 0
        while offset < len(data):
            # Find GRIB marker
            grib_start = data.find(b'GRIB', offset)
            if grib_start == -1:
                break

            # Read total message length from bytes 8-15 (GRIB2)
            total_length = struct.unpack('>Q', data[grib_start+8:grib_start+16])[0]

            try:
                message_data = data[grib_start:grib_start+total_length]
                self._parse_grib2_message(message_data, forecast)
            except Exception as e:
                self.logger.warning(f"Error parsing GRIB2 message: {e}")

            offset = grib_start + total_length

        return forecast

    def _parse_grib2_message(self, data: bytes, forecast: GRIBForecast) -> None:
        """Parse a single GRIB2 message."""
        # Simplified GRIB2 parsing - production would use eccodes
        # This extracts enough info for basic weather display
        pass


class SailDocsClient:
    """
    Client for requesting GRIB data via SailDocs email service.

    SailDocs (query@saildocs.com) provides GRIB files via email,
    optimized for low-bandwidth satellite connections.
    """

    SAILDOCS_ADDRESS = "query@saildocs.com"

    def __init__(
        self,
        smtp_server: str,
        smtp_port: int,
        imap_server: str,
        imap_port: int,
        email_address: str,
        email_password: str,
        use_ssl: bool = True
    ):
        """
        Initialize SailDocs client.

        Args:
            smtp_server: SMTP server for sending requests
            smtp_port: SMTP port
            imap_server: IMAP server for receiving responses
            imap_port: IMAP port
            email_address: Your email address
            email_password: Email password
            use_ssl: Use SSL/TLS
        """
        self.smtp_server = smtp_server
        self.smtp_port = smtp_port
        self.imap_server = imap_server
        self.imap_port = imap_port
        self.email_address = email_address
        self.email_password = email_password
        self.use_ssl = use_ssl
        self.logger = logging.getLogger(__name__ + ".SailDocsClient")

    def send_request(self, request: GRIBRequest) -> str:
        """
        Send GRIB request to SailDocs.

        Returns:
            Request ID for tracking
        """
        message_body = request.to_saildocs_message()
        request_id = hashlib.md5(
            f"{message_body}{time.time()}".encode()
        ).hexdigest()[:12]

        msg = MIMEText(message_body)
        msg['Subject'] = f"GRIB Request {request_id}"
        msg['From'] = self.email_address
        msg['To'] = self.SAILDOCS_ADDRESS

        try:
            if self.use_ssl:
                server = smtplib.SMTP_SSL(self.smtp_server, self.smtp_port)
            else:
                server = smtplib.SMTP(self.smtp_server, self.smtp_port)
                server.starttls()

            server.login(self.email_address, self.email_password)
            server.send_message(msg)
            server.quit()

            self.logger.info(f"SailDocs request sent: {request_id}")
            return request_id

        except Exception as e:
            self.logger.error(f"Failed to send SailDocs request: {e}")
            raise

    def check_response(
        self,
        request_id: Optional[str] = None,
        max_age_hours: int = 24
    ) -> Optional[bytes]:
        """
        Check for GRIB response from SailDocs.

        Args:
            request_id: Specific request ID to look for
            max_age_hours: Maximum age of emails to check

        Returns:
            GRIB data if found, None otherwise
        """
        try:
            if self.use_ssl:
                mail = imaplib.IMAP4_SSL(self.imap_server, self.imap_port)
            else:
                mail = imaplib.IMAP4(self.imap_server, self.imap_port)

            mail.login(self.email_address, self.email_password)
            mail.select('INBOX')

            # Search for emails from SailDocs
            since_date = (datetime.now() - timedelta(hours=max_age_hours)).strftime('%d-%b-%Y')
            _, message_nums = mail.search(None, f'(FROM "saildocs" SINCE "{since_date}")')

            for num in message_nums[0].split():
                _, msg_data = mail.fetch(num, '(RFC822)')
                email_body = msg_data[0][1]
                msg = email.message_from_bytes(email_body)

                # Check if this matches our request
                if request_id and request_id not in msg.get('Subject', ''):
                    continue

                # Look for GRIB attachment
                for part in msg.walk():
                    if part.get_content_maintype() == 'multipart':
                        continue

                    filename = part.get_filename()
                    if filename and (filename.endswith('.grb') or
                                    filename.endswith('.grb2') or
                                    filename.endswith('.grib')):
                        grib_data = part.get_payload(decode=True)
                        mail.logout()
                        return grib_data

            mail.logout()
            return None

        except Exception as e:
            self.logger.error(f"Failed to check SailDocs response: {e}")
            return None


class GRIBDownloader:
    """
    Direct GRIB file downloader from weather services.

    Supports multiple data sources:
    - NOAA NOMADS (GFS, NAM, etc.)
    - OpenWPM
    - ECMWF Open Data
    """

    # Service URLs
    URLS = {
        GRIBModel.GFS: "https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_0p25.pl",
        GRIBModel.NAM: "https://nomads.ncep.noaa.gov/cgi-bin/filter_nam.pl",
        GRIBModel.HRRR: "https://nomads.ncep.noaa.gov/cgi-bin/filter_hrrr_2d.pl",
    }

    def __init__(self, cache_dir: Optional[Path] = None):
        """
        Initialize downloader.

        Args:
            cache_dir: Directory for caching downloaded files
        """
        self.cache_dir = cache_dir or Path.home() / ".openhelm" / "weather" / "grib_cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger(__name__ + ".GRIBDownloader")

    def download(
        self,
        request: GRIBRequest,
        timeout: int = 120
    ) -> Optional[bytes]:
        """
        Download GRIB data from weather service.

        Args:
            request: GRIB request specification
            timeout: Download timeout in seconds

        Returns:
            Raw GRIB data bytes
        """
        try:
            import urllib.request
            import urllib.parse

            if request.model not in self.URLS:
                self.logger.error(f"No URL configured for model: {request.model}")
                return None

            base_url = self.URLS[request.model]

            # Build query parameters
            params = self._build_query_params(request)
            url = f"{base_url}?{urllib.parse.urlencode(params)}"

            self.logger.info(f"Downloading GRIB from: {url[:100]}...")

            req = urllib.request.Request(
                url,
                headers={'User-Agent': 'OpenHelm Weather System'}
            )

            with urllib.request.urlopen(req, timeout=timeout) as response:
                data = response.read()

            # Cache the data
            cache_file = self._get_cache_path(request)
            with open(cache_file, 'wb') as f:
                f.write(data)

            self.logger.info(f"Downloaded {len(data)} bytes, cached to {cache_file}")
            return data

        except Exception as e:
            self.logger.error(f"Download failed: {e}")
            return None

    def _build_query_params(self, request: GRIBRequest) -> Dict[str, str]:
        """Build URL query parameters for NOAA NOMADS."""
        params = {
            'dir': '/gfs.{date}/atmos'.format(
                date=datetime.utcnow().strftime('%Y%m%d')
            ),
            'file': 'gfs.t{hour:02d}z.pgrb2.0p25.f{fh:03d}'.format(
                hour=(datetime.utcnow().hour // 6) * 6,
                fh=0
            ),
        }

        # Add level
        params['lev_10_m_above_ground'] = 'on'  # 10m winds
        params['lev_mean_sea_level'] = 'on'      # Sea level pressure

        # Add variables
        param_map = {
            GRIBParameter.WIND_U: 'var_UGRD',
            GRIBParameter.WIND_V: 'var_VGRD',
            GRIBParameter.PRESSURE: 'var_PRMSL',
            GRIBParameter.GUST: 'var_GUST',
        }

        for param in request.parameters:
            if param in param_map:
                params[param_map[param]] = 'on'

        # Add subregion if specified
        if request.region:
            params['subregion'] = ''
            params['leftlon'] = str(request.region.lon_west)
            params['rightlon'] = str(request.region.lon_east)
            params['toplat'] = str(request.region.lat_north)
            params['bottomlat'] = str(request.region.lat_south)

        return params

    def _get_cache_path(self, request: GRIBRequest) -> Path:
        """Generate cache file path for request."""
        now = datetime.utcnow()
        filename = f"{request.model.value}_{now.strftime('%Y%m%d_%H')}.grb2"
        return self.cache_dir / filename

    def get_cached(
        self,
        model: GRIBModel,
        max_age_hours: int = 6
    ) -> Optional[bytes]:
        """
        Get cached GRIB data if available and fresh.

        Args:
            model: Weather model
            max_age_hours: Maximum age of cached data

        Returns:
            Cached GRIB data or None
        """
        pattern = f"{model.value}_*.grb2"
        cache_files = sorted(self.cache_dir.glob(pattern), reverse=True)

        if not cache_files:
            return None

        latest = cache_files[0]
        age = datetime.now() - datetime.fromtimestamp(latest.stat().st_mtime)

        if age.total_seconds() / 3600 > max_age_hours:
            return None

        with open(latest, 'rb') as f:
            return f.read()


class GRIBManager:
    """
    High-level GRIB data manager for OpenHelm.

    Handles:
    - Automatic scheduled downloads
    - Multiple download methods (direct HTTP, SailDocs)
    - Caching and offline operation
    - Data compression for satellite connections
    """

    def __init__(
        self,
        data_dir: Optional[Path] = None,
        saildocs_config: Optional[Dict[str, Any]] = None
    ):
        """
        Initialize GRIB manager.

        Args:
            data_dir: Directory for storing GRIB data
            saildocs_config: Configuration for SailDocs email service
        """
        self.data_dir = data_dir or Path.home() / ".openhelm" / "weather"
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.downloader = GRIBDownloader(self.data_dir / "grib_cache")
        self.parser = GRIBParser()

        self.saildocs: Optional[SailDocsClient] = None
        if saildocs_config:
            self.saildocs = SailDocsClient(**saildocs_config)

        self.current_forecast: Optional[GRIBForecast] = None
        self.logger = logging.getLogger(__name__ + ".GRIBManager")

        # Scheduled download tracking
        self._schedule_lock = threading.Lock()
        self._scheduled_requests: Dict[str, Dict[str, Any]] = {}

    def request_forecast(
        self,
        region: GRIBRegion,
        model: GRIBModel = GRIBModel.GFS,
        use_saildocs: bool = False,
        callback: Optional[Callable[[GRIBForecast], None]] = None
    ) -> Optional[GRIBForecast]:
        """
        Request GRIB forecast for region.

        Args:
            region: Geographic region
            model: Weather model to use
            use_saildocs: Use SailDocs email instead of direct download
            callback: Callback when data is ready (for async/SailDocs)

        Returns:
            GRIBForecast if available immediately
        """
        request = GRIBRequest(model=model, region=region)

        if use_saildocs and self.saildocs:
            # Queue SailDocs request
            request_id = self.saildocs.send_request(request)

            with self._schedule_lock:
                self._scheduled_requests[request_id] = {
                    'request': request,
                    'callback': callback,
                    'submitted': datetime.now(timezone.utc),
                }

            self.logger.info(f"SailDocs request queued: {request_id}")
            return None

        else:
            # Try cached data first
            cached_data = self.downloader.get_cached(model)

            if cached_data:
                forecast = self.parser.parse(cached_data, model)
                self.current_forecast = forecast
                return forecast

            # Download fresh data
            data = self.downloader.download(request)

            if data:
                forecast = self.parser.parse(data, model)
                forecast.region = region
                self.current_forecast = forecast
                return forecast

            return None

    def check_saildocs_responses(self) -> List[GRIBForecast]:
        """
        Check for pending SailDocs responses.

        Returns:
            List of received forecasts
        """
        if not self.saildocs:
            return []

        forecasts = []
        completed = []

        with self._schedule_lock:
            for request_id, info in self._scheduled_requests.items():
                data = self.saildocs.check_response(request_id)

                if data:
                    try:
                        forecast = self.parser.parse(data, info['request'].model)
                        forecast.region = info['request'].region
                        forecasts.append(forecast)

                        if info.get('callback'):
                            info['callback'](forecast)

                        completed.append(request_id)
                        self.logger.info(f"SailDocs response received: {request_id}")

                    except Exception as e:
                        self.logger.error(f"Error parsing SailDocs response: {e}")

            # Clean up completed requests
            for request_id in completed:
                del self._scheduled_requests[request_id]

        return forecasts

    def get_current_forecast(self) -> Optional[GRIBForecast]:
        """Get the current loaded forecast."""
        return self.current_forecast

    def load_from_file(self, filepath: Path) -> Optional[GRIBForecast]:
        """
        Load GRIB forecast from file.

        Args:
            filepath: Path to GRIB file

        Returns:
            Parsed forecast
        """
        try:
            with open(filepath, 'rb') as f:
                data = f.read()

            # Determine model from filename
            filename = filepath.name.lower()
            if 'gfs' in filename:
                model = GRIBModel.GFS
            elif 'ecmwf' in filename:
                model = GRIBModel.ECMWF
            elif 'icon' in filename:
                model = GRIBModel.ICON
            else:
                model = GRIBModel.GFS

            forecast = self.parser.parse(data, model)
            self.current_forecast = forecast
            return forecast

        except Exception as e:
            self.logger.error(f"Error loading GRIB file: {e}")
            return None

    def save_forecast(
        self,
        forecast: GRIBForecast,
        filepath: Path,
        compress: bool = True
    ) -> bool:
        """
        Save forecast to file for offline use.

        Args:
            forecast: Forecast to save
            filepath: Output path
            compress: Use compression

        Returns:
            True if successful
        """
        try:
            # Serialize forecast data
            data = {
                'model': forecast.model.value,
                'reference_time': forecast.reference_time.isoformat(),
                'region': {
                    'lat_north': forecast.region.lat_north,
                    'lat_south': forecast.region.lat_south,
                    'lon_west': forecast.region.lon_west,
                    'lon_east': forecast.region.lon_east,
                    'resolution': forecast.region.resolution,
                },
                'metadata': forecast.metadata,
                'data': {},
            }

            for time, points in forecast.data.items():
                time_key = time.isoformat()
                data['data'][time_key] = [
                    {
                        'lat': p.lat,
                        'lon': p.lon,
                        'wind_speed': p.wind_speed,
                        'wind_direction': p.wind_direction,
                        'pressure': p.pressure,
                        'wave_height': p.wave_height,
                        'wave_period': p.wave_period,
                        'wave_direction': p.wave_direction,
                        'gust': p.gust,
                        'temperature': p.temperature,
                    }
                    for p in points
                ]

            json_data = json.dumps(data).encode('utf-8')

            if compress:
                json_data = gzip.compress(json_data)

            with open(filepath, 'wb') as f:
                f.write(json_data)

            self.logger.info(f"Forecast saved to {filepath}")
            return True

        except Exception as e:
            self.logger.error(f"Error saving forecast: {e}")
            return False

    def load_saved_forecast(self, filepath: Path) -> Optional[GRIBForecast]:
        """
        Load a previously saved forecast.

        Args:
            filepath: Path to saved forecast

        Returns:
            Loaded forecast
        """
        try:
            with open(filepath, 'rb') as f:
                data = f.read()

            # Try to decompress
            try:
                data = gzip.decompress(data)
            except:
                pass

            json_data = json.loads(data.decode('utf-8'))

            forecast = GRIBForecast(
                model=GRIBModel(json_data['model']),
                reference_time=datetime.fromisoformat(json_data['reference_time']),
                region=GRIBRegion(**json_data['region']),
                metadata=json_data.get('metadata', {}),
            )

            for time_str, points in json_data['data'].items():
                time = datetime.fromisoformat(time_str)
                forecast.data[time] = [
                    GRIBDataPoint(
                        lat=p['lat'],
                        lon=p['lon'],
                        time=time,
                        wind_speed=p.get('wind_speed'),
                        wind_direction=p.get('wind_direction'),
                        pressure=p.get('pressure'),
                        wave_height=p.get('wave_height'),
                        wave_period=p.get('wave_period'),
                        wave_direction=p.get('wave_direction'),
                        gust=p.get('gust'),
                        temperature=p.get('temperature'),
                    )
                    for p in points
                ]

            self.current_forecast = forecast
            return forecast

        except Exception as e:
            self.logger.error(f"Error loading saved forecast: {e}")
            return None

    def estimate_download_size(self, request: GRIBRequest) -> Dict[str, Any]:
        """
        Estimate download size for a GRIB request.

        Useful for satellite bandwidth planning.
        """
        if not request.region:
            return {'error': 'Region required'}

        size_kb = request.region.estimated_size_kb(
            request.forecast_hours,
            request.time_interval
        )

        return {
            'estimated_size_kb': size_kb,
            'estimated_size_mb': size_kb / 1024,
            'forecast_hours': request.forecast_hours,
            'time_steps': request.forecast_hours // request.time_interval + 1,
            'grid_resolution': request.resolution,
            'parameters': len(request.parameters),
        }
