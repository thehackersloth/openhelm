"""
Engine Hours Tracker

Tracks and persists engine hours with session logging.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Optional, List
from datetime import datetime, timedelta
import json
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class EngineSession:
    """Single engine running session"""
    start_time: datetime
    end_time: Optional[datetime] = None
    start_hours: float = 0.0
    end_hours: float = 0.0
    fuel_used: float = 0.0  # Liters (if available)
    notes: str = ""

    @property
    def duration(self) -> timedelta:
        end = self.end_time or datetime.now()
        return end - self.start_time

    @property
    def hours_run(self) -> float:
        return self.duration.total_seconds() / 3600

    def to_dict(self) -> dict:
        return {
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "start_hours": self.start_hours,
            "end_hours": self.end_hours,
            "fuel_used": self.fuel_used,
            "notes": self.notes,
            "duration_hours": self.hours_run
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'EngineSession':
        return cls(
            start_time=datetime.fromisoformat(data["start_time"]),
            end_time=datetime.fromisoformat(data["end_time"]) if data.get("end_time") else None,
            start_hours=data.get("start_hours", 0),
            end_hours=data.get("end_hours", 0),
            fuel_used=data.get("fuel_used", 0),
            notes=data.get("notes", "")
        )


class EngineHoursTracker:
    """
    Tracks engine hours with persistence and session history.

    Features:
    - Automatic session tracking (start/stop detection)
    - Persistent storage of total hours
    - Session history for maintenance logs
    - Integration with engine monitor

    Usage:
        tracker = EngineHoursTracker("/data/engine_hours.json")
        await tracker.load()

        # Register with engine monitor
        monitor.on_data(lambda d: tracker.update(d.rpm, d.engine_hours))

        # Or manual control
        tracker.start_session()
        # ... engine running ...
        tracker.end_session()

        # Get info
        print(f"Total hours: {tracker.total_hours}")
        print(f"Since service: {tracker.hours_since_service}")
    """

    def __init__(self, data_file: str = None):
        self.data_file = Path(data_file) if data_file else None

        self._total_hours: float = 0.0
        self._sessions: List[EngineSession] = []
        self._current_session: Optional[EngineSession] = None

        # Service tracking
        self._last_oil_change: float = 0.0
        self._last_impeller: float = 0.0
        self._last_filters: float = 0.0
        self._last_belts: float = 0.0

        # Service intervals (hours)
        self.oil_change_interval: float = 100.0
        self.impeller_interval: float = 200.0
        self.filter_interval: float = 200.0
        self.belt_interval: float = 500.0

        # State detection
        self._rpm_running_threshold: float = 100.0
        self._last_rpm: float = 0.0
        self._running: bool = False

    async def load(self) -> bool:
        """Load hours data from file"""
        if not self.data_file or not self.data_file.exists():
            return False

        try:
            data = json.loads(self.data_file.read_text())

            self._total_hours = data.get("total_hours", 0)
            self._last_oil_change = data.get("last_oil_change", 0)
            self._last_impeller = data.get("last_impeller", 0)
            self._last_filters = data.get("last_filters", 0)
            self._last_belts = data.get("last_belts", 0)

            # Load recent sessions
            self._sessions = [
                EngineSession.from_dict(s)
                for s in data.get("sessions", [])[-100:]  # Keep last 100 sessions
            ]

            logger.info(f"Loaded engine hours: {self._total_hours:.1f}")
            return True

        except Exception as e:
            logger.error(f"Failed to load engine hours: {e}")
            return False

    async def save(self) -> bool:
        """Save hours data to file"""
        if not self.data_file:
            return False

        try:
            data = {
                "total_hours": self._total_hours,
                "last_oil_change": self._last_oil_change,
                "last_impeller": self._last_impeller,
                "last_filters": self._last_filters,
                "last_belts": self._last_belts,
                "sessions": [s.to_dict() for s in self._sessions[-100:]],
                "updated": datetime.now().isoformat()
            }

            self.data_file.parent.mkdir(parents=True, exist_ok=True)
            self.data_file.write_text(json.dumps(data, indent=2))

            return True

        except Exception as e:
            logger.error(f"Failed to save engine hours: {e}")
            return False

    def update(self, rpm: float, hours_from_ecu: Optional[float] = None):
        """
        Update with current RPM and optional ECU hours.

        Call this periodically (e.g., every second) to track hours.
        """
        was_running = self._running
        is_running = rpm > self._rpm_running_threshold

        # State change detection
        if is_running and not was_running:
            self.start_session()
        elif not is_running and was_running:
            self.end_session()

        self._running = is_running
        self._last_rpm = rpm

        # Update hours from ECU if available
        if hours_from_ecu is not None and hours_from_ecu > self._total_hours:
            self._total_hours = hours_from_ecu

    def start_session(self):
        """Start a new engine session"""
        if self._current_session:
            # End previous session first
            self.end_session()

        self._current_session = EngineSession(
            start_time=datetime.now(),
            start_hours=self._total_hours
        )
        logger.info(f"Engine session started at {self._total_hours:.1f} hours")

    def end_session(self, notes: str = ""):
        """End current engine session"""
        if not self._current_session:
            return

        self._current_session.end_time = datetime.now()
        self._current_session.end_hours = self._total_hours
        self._current_session.notes = notes

        self._sessions.append(self._current_session)

        hours_run = self._current_session.hours_run
        logger.info(f"Engine session ended: {hours_run:.2f} hours")

        self._current_session = None

        # Auto-save
        asyncio.create_task(self.save())

    def add_hours(self, hours: float):
        """Manually add hours (for catch-up)"""
        self._total_hours += hours
        logger.info(f"Added {hours:.1f} hours, total now {self._total_hours:.1f}")

    def set_hours(self, hours: float):
        """Set total hours (e.g., from ECU or manual entry)"""
        self._total_hours = hours
        logger.info(f"Total hours set to {self._total_hours:.1f}")

    def record_oil_change(self):
        """Record oil change at current hours"""
        self._last_oil_change = self._total_hours
        logger.info(f"Oil change recorded at {self._total_hours:.1f} hours")
        asyncio.create_task(self.save())

    def record_impeller_change(self):
        """Record impeller change at current hours"""
        self._last_impeller = self._total_hours
        logger.info(f"Impeller change recorded at {self._total_hours:.1f} hours")
        asyncio.create_task(self.save())

    def record_filter_change(self):
        """Record filter change at current hours"""
        self._last_filters = self._total_hours
        logger.info(f"Filter change recorded at {self._total_hours:.1f} hours")
        asyncio.create_task(self.save())

    def record_belt_change(self):
        """Record belt change at current hours"""
        self._last_belts = self._total_hours
        logger.info(f"Belt change recorded at {self._total_hours:.1f} hours")
        asyncio.create_task(self.save())

    @property
    def total_hours(self) -> float:
        """Total engine hours"""
        return self._total_hours

    @property
    def current_session_hours(self) -> float:
        """Hours in current session"""
        if self._current_session:
            return self._current_session.hours_run
        return 0.0

    @property
    def hours_since_oil(self) -> float:
        """Hours since last oil change"""
        return self._total_hours - self._last_oil_change

    @property
    def hours_since_impeller(self) -> float:
        """Hours since last impeller change"""
        return self._total_hours - self._last_impeller

    @property
    def hours_since_filters(self) -> float:
        """Hours since last filter change"""
        return self._total_hours - self._last_filters

    @property
    def hours_since_belts(self) -> float:
        """Hours since last belt change"""
        return self._total_hours - self._last_belts

    @property
    def oil_change_due(self) -> bool:
        """Check if oil change is due"""
        return self.hours_since_oil >= self.oil_change_interval

    @property
    def impeller_due(self) -> bool:
        """Check if impeller change is due"""
        return self.hours_since_impeller >= self.impeller_interval

    @property
    def is_running(self) -> bool:
        """Check if engine is currently running"""
        return self._running

    def get_maintenance_status(self) -> dict:
        """Get maintenance status summary"""
        return {
            "total_hours": self._total_hours,
            "current_session": self.current_session_hours,
            "is_running": self._running,
            "service": {
                "oil_change": {
                    "hours_since": self.hours_since_oil,
                    "interval": self.oil_change_interval,
                    "due": self.oil_change_due,
                    "hours_remaining": max(0, self.oil_change_interval - self.hours_since_oil)
                },
                "impeller": {
                    "hours_since": self.hours_since_impeller,
                    "interval": self.impeller_interval,
                    "due": self.impeller_due,
                    "hours_remaining": max(0, self.impeller_interval - self.hours_since_impeller)
                },
                "filters": {
                    "hours_since": self.hours_since_filters,
                    "interval": self.filter_interval,
                    "hours_remaining": max(0, self.filter_interval - self.hours_since_filters)
                },
                "belts": {
                    "hours_since": self.hours_since_belts,
                    "interval": self.belt_interval,
                    "hours_remaining": max(0, self.belt_interval - self.hours_since_belts)
                }
            }
        }

    def get_recent_sessions(self, count: int = 10) -> List[EngineSession]:
        """Get recent engine sessions"""
        return self._sessions[-count:]

    def get_sessions_in_range(
        self,
        start: datetime,
        end: datetime
    ) -> List[EngineSession]:
        """Get sessions within date range"""
        return [
            s for s in self._sessions
            if start <= s.start_time <= end
        ]
