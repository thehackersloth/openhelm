#!/usr/bin/env python3
"""
OpenHelm Radio Interface HAT Driver

Controls VHF/HAM radio interface:
- Audio I/O via I2S codec
- PTT control
- CI-V/CAT control for frequency/mode
- VOX detection
- DSC decoding

Usage:
    from radio_interface import RadioInterface

    radio = RadioInterface()
    radio.set_frequency(156.800)  # Marine Ch 16
    radio.ptt(True)  # Transmit
    radio.ptt(False) # Receive
"""

import asyncio
import logging
from enum import Enum
from dataclasses import dataclass
from typing import Optional, Callable, List
import struct
import serial
import json

try:
    import RPi.GPIO as GPIO
except ImportError:
    GPIO = None

try:
    import sounddevice as sd
    import numpy as np
except ImportError:
    sd = None
    np = None

logger = logging.getLogger(__name__)


class RadioMode(Enum):
    """Radio operating modes"""
    FM = "FM"
    AM = "AM"
    USB = "USB"
    LSB = "LSB"
    CW = "CW"
    NFM = "NFM"  # Narrow FM


class RadioBand(Enum):
    """Radio frequency bands"""
    MARINE_VHF = "marine_vhf"      # 156-162 MHz
    MARINE_MF = "marine_mf"        # 2-3 MHz
    MARINE_HF = "marine_hf"        # 4-25 MHz
    HAM_2M = "ham_2m"              # 144-148 MHz
    HAM_70CM = "ham_70cm"          # 420-450 MHz
    HAM_HF = "ham_hf"              # 1.8-30 MHz
    WEATHER = "weather"            # 162.4-162.55 MHz
    AIS = "ais"                    # 161.975/162.025 MHz


# Marine VHF channel table
MARINE_CHANNELS = {
    6: {"freq": 156.300, "name": "Intership Safety"},
    9: {"freq": 156.450, "name": "Boater Calling"},
    13: {"freq": 156.650, "name": "Bridge-to-Bridge"},
    16: {"freq": 156.800, "name": "Distress/Calling"},
    22: {"freq": 157.100, "name": "Coast Guard"},
    68: {"freq": 156.425, "name": "Marina/Yacht Club"},
    69: {"freq": 156.475, "name": "Recreational"},
    70: {"freq": 156.525, "name": "DSC Distress"},
    71: {"freq": 156.575, "name": "Recreational"},
    72: {"freq": 156.625, "name": "Non-commercial"},
}


@dataclass
class RadioStatus:
    """Current radio status"""
    frequency: float
    mode: RadioMode
    squelch_open: bool
    ptt_active: bool
    signal_strength: int  # S-units
    power_output: float   # Watts


class CIVController:
    """
    Icom CI-V protocol controller.

    Controls Icom radios via CI-V serial interface.
    """

    # CI-V Commands
    CMD_SET_FREQ = 0x05
    CMD_SET_MODE = 0x06
    CMD_READ_FREQ = 0x03
    CMD_READ_MODE = 0x04
    CMD_PTT_ON = 0x1C  # With sub-command 0x00
    CMD_PTT_OFF = 0x1C  # With sub-command 0x01

    def __init__(self, port: str = "/dev/ttyUSB0", baud: int = 19200, address: int = 0x88):
        self.port = port
        self.baud = baud
        self.address = address
        self.controller_addr = 0xE0  # Default controller address
        self._serial: Optional[serial.Serial] = None

    def connect(self) -> bool:
        try:
            self._serial = serial.Serial(
                self.port,
                self.baud,
                timeout=0.5,
                bytesize=8,
                parity='N',
                stopbits=1
            )
            return True
        except Exception as e:
            logger.error(f"CI-V connect failed: {e}")
            return False

    def disconnect(self):
        if self._serial:
            self._serial.close()
            self._serial = None

    def _send_command(self, cmd: int, data: bytes = b'') -> bytes:
        """Send CI-V command and return response"""
        if not self._serial:
            return b''

        # Build frame: FE FE <to> <from> <cmd> <data> FD
        frame = bytes([0xFE, 0xFE, self.address, self.controller_addr, cmd]) + data + bytes([0xFD])
        self._serial.write(frame)

        # Read response
        response = b''
        while True:
            byte = self._serial.read(1)
            if not byte:
                break
            response += byte
            if byte == b'\xfd':
                break

        return response

    def _freq_to_bcd(self, freq_mhz: float) -> bytes:
        """Convert frequency to BCD format"""
        freq_hz = int(freq_mhz * 1000000)
        bcd = []
        for _ in range(5):
            bcd.append((freq_hz % 10) | ((freq_hz // 10 % 10) << 4))
            freq_hz //= 100
        return bytes(bcd)

    def _bcd_to_freq(self, bcd: bytes) -> float:
        """Convert BCD to frequency"""
        freq_hz = 0
        mult = 1
        for b in bcd:
            freq_hz += (b & 0x0F) * mult
            mult *= 10
            freq_hz += ((b >> 4) & 0x0F) * mult
            mult *= 10
        return freq_hz / 1000000.0

    def set_frequency(self, freq_mhz: float) -> bool:
        """Set radio frequency"""
        bcd = self._freq_to_bcd(freq_mhz)
        response = self._send_command(self.CMD_SET_FREQ, bcd)
        return b'\xfb' in response  # FB = OK

    def get_frequency(self) -> Optional[float]:
        """Read current frequency"""
        response = self._send_command(self.CMD_READ_FREQ)
        if len(response) >= 10:
            return self._bcd_to_freq(response[5:10])
        return None

    def set_mode(self, mode: RadioMode) -> bool:
        """Set operating mode"""
        mode_map = {
            RadioMode.FM: 0x05,
            RadioMode.AM: 0x02,
            RadioMode.USB: 0x01,
            RadioMode.LSB: 0x00,
            RadioMode.CW: 0x03,
        }
        mode_byte = mode_map.get(mode, 0x05)
        response = self._send_command(self.CMD_SET_MODE, bytes([mode_byte]))
        return b'\xfb' in response

    def ptt(self, enable: bool) -> bool:
        """Control PTT via CI-V"""
        sub_cmd = 0x00 if enable else 0x01
        response = self._send_command(self.CMD_PTT_ON, bytes([sub_cmd]))
        return b'\xfb' in response


class RadioInterface:
    """
    Main radio interface controller.

    Provides unified interface for VHF marine radios and HAM transceivers.
    """

    # GPIO pins
    PIN_PTT = 17
    PIN_SQUELCH = 27
    PIN_POWER = 22

    def __init__(self):
        self._civ: Optional[CIVController] = None
        self._frequency = 156.800  # Default Ch 16
        self._mode = RadioMode.FM
        self._ptt_active = False
        self._vox_enabled = False
        self._vox_threshold = 0.1

        # Callbacks
        self._squelch_callback: Optional[Callable[[bool], None]] = None
        self._audio_callback: Optional[Callable[[bytes], None]] = None

        # Audio stream
        self._audio_stream = None

        self._setup_gpio()

    def _setup_gpio(self):
        """Initialize GPIO pins"""
        if GPIO is None:
            logger.warning("RPi.GPIO not available")
            return

        GPIO.setmode(GPIO.BCM)
        GPIO.setup(self.PIN_PTT, GPIO.OUT, initial=GPIO.LOW)
        GPIO.setup(self.PIN_SQUELCH, GPIO.IN, pull_up_down=GPIO.PUD_UP)
        GPIO.setup(self.PIN_POWER, GPIO.OUT, initial=GPIO.HIGH)

        # Squelch interrupt
        GPIO.add_event_detect(
            self.PIN_SQUELCH,
            GPIO.BOTH,
            callback=self._squelch_changed,
            bouncetime=50
        )

    def connect_civ(self, port: str = "/dev/ttyUSB0", address: int = 0x88) -> bool:
        """Connect to radio via CI-V"""
        self._civ = CIVController(port, address=address)
        return self._civ.connect()

    def disconnect(self):
        """Disconnect from radio"""
        if self._civ:
            self._civ.disconnect()
        self._stop_audio()
        if GPIO:
            GPIO.cleanup()

    def set_channel(self, channel: int) -> bool:
        """Set marine VHF channel"""
        if channel not in MARINE_CHANNELS:
            logger.error(f"Invalid channel: {channel}")
            return False

        ch_info = MARINE_CHANNELS[channel]
        self._frequency = ch_info["freq"]
        logger.info(f"Channel {channel}: {ch_info['name']} ({ch_info['freq']} MHz)")

        if self._civ:
            return self._civ.set_frequency(self._frequency)
        return True

    def set_frequency(self, freq_mhz: float) -> bool:
        """Set frequency directly"""
        self._frequency = freq_mhz

        if self._civ:
            return self._civ.set_frequency(freq_mhz)
        return True

    def get_frequency(self) -> float:
        """Get current frequency"""
        if self._civ:
            freq = self._civ.get_frequency()
            if freq:
                self._frequency = freq
        return self._frequency

    def set_mode(self, mode: RadioMode) -> bool:
        """Set operating mode"""
        self._mode = mode
        if self._civ:
            return self._civ.set_mode(mode)
        return True

    def ptt(self, enable: bool) -> bool:
        """Control PTT (Push-To-Talk)"""
        self._ptt_active = enable

        # GPIO control
        if GPIO:
            GPIO.output(self.PIN_PTT, GPIO.HIGH if enable else GPIO.LOW)

        # CI-V control
        if self._civ:
            self._civ.ptt(enable)

        logger.info(f"PTT: {'ON' if enable else 'OFF'}")
        return True

    def power(self, enable: bool):
        """Control radio power"""
        if GPIO:
            GPIO.output(self.PIN_POWER, GPIO.HIGH if enable else GPIO.LOW)

    def enable_vox(self, enabled: bool, threshold: float = 0.1):
        """Enable/disable VOX"""
        self._vox_enabled = enabled
        self._vox_threshold = threshold

    def on_squelch(self, callback: Callable[[bool], None]):
        """Register squelch change callback"""
        self._squelch_callback = callback

    def on_audio(self, callback: Callable[[bytes], None]):
        """Register received audio callback"""
        self._audio_callback = callback

    def _squelch_changed(self, channel):
        """Squelch change interrupt handler"""
        squelch_open = GPIO.input(self.PIN_SQUELCH) == GPIO.LOW
        if self._squelch_callback:
            self._squelch_callback(squelch_open)

    def is_squelch_open(self) -> bool:
        """Check if squelch is open (receiving)"""
        if GPIO:
            return GPIO.input(self.PIN_SQUELCH) == GPIO.LOW
        return False

    def _start_audio(self):
        """Start audio streaming"""
        if sd is None:
            logger.warning("sounddevice not available")
            return

        def audio_callback(indata, outdata, frames, time, status):
            if status:
                logger.warning(f"Audio status: {status}")

            # VOX detection
            if self._vox_enabled and not self._ptt_active:
                level = np.abs(indata).mean()
                if level > self._vox_threshold:
                    self.ptt(True)

            # Pass audio to callback
            if self._audio_callback:
                self._audio_callback(indata.tobytes())

        self._audio_stream = sd.Stream(
            samplerate=48000,
            blocksize=1024,
            channels=1,
            dtype='int16',
            callback=audio_callback
        )
        self._audio_stream.start()

    def _stop_audio(self):
        """Stop audio streaming"""
        if self._audio_stream:
            self._audio_stream.stop()
            self._audio_stream.close()
            self._audio_stream = None

    def send_dsc_distress(self, nature: str = "undesignated"):
        """
        Send DSC distress alert.

        WARNING: Only use in actual emergency!
        """
        # This would integrate with DSC controller
        # For now, just log
        logger.warning(f"DSC DISTRESS: {nature}")
        # Would send DSC frame on channel 70

    def get_status(self) -> RadioStatus:
        """Get current radio status"""
        return RadioStatus(
            frequency=self._frequency,
            mode=self._mode,
            squelch_open=self.is_squelch_open(),
            ptt_active=self._ptt_active,
            signal_strength=0,
            power_output=0.0
        )


class DSCDecoder:
    """
    Digital Selective Calling (DSC) decoder.

    Decodes DSC messages from audio stream.
    Outputs NMEA DSC sentences.
    """

    # DSC symbol rate: 100 baud
    # Format: FSK 1200/1800 Hz

    def __init__(self):
        self._buffer = bytearray()
        self._callbacks: List[Callable[[dict], None]] = []

    def on_message(self, callback: Callable[[dict], None]):
        """Register DSC message callback"""
        self._callbacks.append(callback)

    def process_audio(self, samples: bytes):
        """Process audio samples for DSC detection"""
        # FSK demodulation would go here
        # This is a placeholder - full implementation would use
        # DSP to demodulate 100 baud FSK
        pass

    def _decode_message(self, data: bytes) -> Optional[dict]:
        """Decode DSC message frame"""
        # DSC frame structure:
        # - Format specifier
        # - MMSI
        # - Category
        # - Self-ID
        # - Position (if distress)
        # - Time
        # - EOS

        if len(data) < 20:
            return None

        msg = {
            "type": "DSC",
            "format": data[0],
            "mmsi": self._decode_mmsi(data[1:6]),
            "category": data[6],
        }

        return msg

    def _decode_mmsi(self, data: bytes) -> str:
        """Decode MMSI from BCD"""
        mmsi = ""
        for b in data:
            mmsi += str((b >> 4) & 0x0F)
            mmsi += str(b & 0x0F)
        return mmsi[:9]


# Convenience functions

def scan_marine_channels(radio: RadioInterface, dwell_time: float = 2.0):
    """Scan through marine VHF channels"""
    import time

    for ch, info in MARINE_CHANNELS.items():
        radio.set_channel(ch)
        print(f"Ch {ch}: {info['name']}")

        # Wait and check squelch
        start = time.time()
        while time.time() - start < dwell_time:
            if radio.is_squelch_open():
                print(f"  Activity detected!")
                time.sleep(5)  # Stay longer on active channel
            time.sleep(0.1)


async def monitor_channel_16(radio: RadioInterface):
    """Monitor distress channel 16"""
    radio.set_channel(16)

    while True:
        if radio.is_squelch_open():
            logger.info("Activity on Ch 16")
            # Could trigger recording here
        await asyncio.sleep(0.1)
