"""
OpenHelm Watch Schedule System.

Manages watch rotations for offshore passages including:
- Multiple watch rotation patterns (Swedish, traditional, etc.)
- Auto-generation of schedules for passage length
- Watch handoff checklists
- Fatigue tracking
- Fair rotation verification
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta, date, time
from enum import Enum
from typing import Optional, List, Dict, Any, Tuple
from pathlib import Path
import json
import uuid


class WatchSystem(Enum):
    """Watch rotation systems."""
    # Traditional 4-hour watches
    TRADITIONAL_4 = "traditional_4"

    # Swedish system: 4-4-4-4-6-2 (dogged 1800-2000)
    SWEDISH = "swedish"

    # 3-watch system: 4-4-4 rotating
    THREE_WATCH = "three_watch"

    # 2-watch system: 6 on, 6 off
    TWO_WATCH_6 = "two_watch_6"

    # 2-watch system: 4 on, 4 off
    TWO_WATCH_4 = "two_watch_4"

    # 3 on, 3 off (short-handed)
    SHORT_HANDED = "short_handed"

    # Custom rotation
    CUSTOM = "custom"


class WatchPeriod(Enum):
    """Named watch periods."""
    FIRST_WATCH = "First Watch"          # 2000-0000
    MIDDLE_WATCH = "Middle Watch"         # 0000-0400
    MORNING_WATCH = "Morning Watch"       # 0400-0800
    FORENOON_WATCH = "Forenoon Watch"     # 0800-1200
    AFTERNOON_WATCH = "Afternoon Watch"   # 1200-1600
    FIRST_DOG_WATCH = "First Dog Watch"   # 1600-1800
    SECOND_DOG_WATCH = "Second Dog Watch" # 1800-2000
    CUSTOM = "Custom"


@dataclass
class WatchSlot:
    """A single watch slot assignment."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    start_time: datetime = field(default_factory=datetime.now)
    end_time: datetime = field(default_factory=datetime.now)
    crew_ids: List[str] = field(default_factory=list)
    watch_captain_id: Optional[str] = None
    period_name: str = ""
    notes: str = ""

    # Status
    is_active: bool = False
    handoff_completed: bool = False
    handoff_time: Optional[datetime] = None
    handoff_notes: str = ""

    @property
    def duration_hours(self) -> float:
        """Get watch duration in hours."""
        delta = self.end_time - self.start_time
        return delta.total_seconds() / 3600

    def is_during(self, check_time: datetime) -> bool:
        """Check if a given time falls within this watch."""
        return self.start_time <= check_time < self.end_time

    def is_night_watch(self) -> bool:
        """Check if this is a night watch (2000-0800)."""
        start_hour = self.start_time.hour
        end_hour = self.end_time.hour
        # Night hours are 20:00 to 08:00
        return start_hour >= 20 or start_hour < 8 or end_hour <= 8 or end_hour > 20


@dataclass
class SleepRecord:
    """Record of sleep for fatigue tracking."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    crew_id: str = ""
    start_time: datetime = field(default_factory=datetime.now)
    end_time: Optional[datetime] = None
    quality: int = 3  # 1-5 scale
    interrupted: bool = False
    notes: str = ""

    @property
    def duration_hours(self) -> float:
        """Get sleep duration in hours."""
        if self.end_time is None:
            return 0.0
        delta = self.end_time - self.start_time
        return delta.total_seconds() / 3600


@dataclass
class HandoffChecklistItem:
    """Single item in watch handoff checklist."""
    item: str
    checked: bool = False
    notes: str = ""


@dataclass
class WatchHandoff:
    """Watch handoff record."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    watch_slot_id: str = ""
    off_going_crew_ids: List[str] = field(default_factory=list)
    on_coming_crew_ids: List[str] = field(default_factory=list)
    handoff_time: datetime = field(default_factory=datetime.now)

    # Navigation status at handoff
    course: Optional[float] = None
    speed: Optional[float] = None
    position_lat: Optional[float] = None
    position_lon: Optional[float] = None

    # Conditions
    wind_speed: Optional[float] = None
    wind_direction: Optional[float] = None
    sea_state: str = ""
    visibility: str = ""
    weather_trend: str = ""

    # Vessel status
    sail_plan: str = ""
    engine_status: str = ""
    autopilot_mode: str = ""

    # Traffic and hazards
    traffic_situation: str = ""
    hazards_noted: str = ""

    # Checklist
    checklist: List[HandoffChecklistItem] = field(default_factory=list)

    # Notes
    issues_noted: str = ""
    expected_events: str = ""
    captain_orders: str = ""

    def is_complete(self) -> bool:
        """Check if all checklist items are completed."""
        return all(item.checked for item in self.checklist)


# Default handoff checklist items
DEFAULT_HANDOFF_CHECKLIST = [
    "Course and speed confirmed",
    "Position verified on chart",
    "Autopilot/helm status confirmed",
    "Traffic and AIS reviewed",
    "Weather forecast reviewed",
    "Sail plan appropriate for conditions",
    "Navigation lights checked",
    "Bilge levels checked",
    "MOB equipment location confirmed",
    "Communication devices tested",
    "Captain's standing orders reviewed",
    "Any issues or concerns discussed",
]


class WatchScheduleGenerator:
    """Generates watch schedules based on rotation system."""

    def __init__(self, system: WatchSystem = WatchSystem.SWEDISH):
        """
        Initialize schedule generator.

        Args:
            system: Watch rotation system to use
        """
        self.system = system

    def generate_schedule(
        self,
        crew_ids: List[str],
        start_time: datetime,
        duration_days: int,
        teams: Optional[List[List[str]]] = None
    ) -> List[WatchSlot]:
        """
        Generate a watch schedule.

        Args:
            crew_ids: List of crew member IDs
            start_time: When the passage starts
            duration_days: Number of days for the schedule
            teams: Optional pre-defined watch teams (list of lists of crew IDs)

        Returns:
            List of WatchSlot objects
        """
        if self.system == WatchSystem.SWEDISH:
            return self._generate_swedish(crew_ids, start_time, duration_days, teams)
        elif self.system == WatchSystem.TRADITIONAL_4:
            return self._generate_traditional(crew_ids, start_time, duration_days, teams)
        elif self.system == WatchSystem.TWO_WATCH_6:
            return self._generate_two_watch(crew_ids, start_time, duration_days, 6, teams)
        elif self.system == WatchSystem.TWO_WATCH_4:
            return self._generate_two_watch(crew_ids, start_time, duration_days, 4, teams)
        elif self.system == WatchSystem.THREE_WATCH:
            return self._generate_three_watch(crew_ids, start_time, duration_days, teams)
        elif self.system == WatchSystem.SHORT_HANDED:
            return self._generate_short_handed(crew_ids, start_time, duration_days, teams)
        else:
            return self._generate_traditional(crew_ids, start_time, duration_days, teams)

    def _split_into_teams(self, crew_ids: List[str], num_teams: int) -> List[List[str]]:
        """Split crew into teams."""
        teams = [[] for _ in range(num_teams)]
        for i, crew_id in enumerate(crew_ids):
            teams[i % num_teams].append(crew_id)
        return teams

    def _generate_swedish(
        self,
        crew_ids: List[str],
        start_time: datetime,
        duration_days: int,
        teams: Optional[List[List[str]]] = None
    ) -> List[WatchSlot]:
        """
        Generate Swedish watch system schedule.
        4-4-4-4-6-2 with dogged watches at 1600-1800 and 1800-2000
        This ensures watches rotate each day.
        """
        slots = []
        if teams is None:
            teams = self._split_into_teams(crew_ids, 2)

        # Swedish watch pattern (hours from midnight)
        # 0000-0400, 0400-0800, 0800-1200, 1200-1600, 1600-1800, 1800-2000, 2000-0000
        watch_pattern = [
            (0, 4, WatchPeriod.MIDDLE_WATCH),
            (4, 8, WatchPeriod.MORNING_WATCH),
            (8, 12, WatchPeriod.FORENOON_WATCH),
            (12, 16, WatchPeriod.AFTERNOON_WATCH),
            (16, 18, WatchPeriod.FIRST_DOG_WATCH),
            (18, 20, WatchPeriod.SECOND_DOG_WATCH),
            (20, 24, WatchPeriod.FIRST_WATCH),
        ]

        current_day = start_time.replace(hour=0, minute=0, second=0, microsecond=0)
        team_index = 0

        for day in range(duration_days):
            for start_hour, end_hour, period in watch_pattern:
                slot_start = current_day + timedelta(hours=start_hour)
                slot_end = current_day + timedelta(hours=end_hour)

                # Only include slots that are after our start time
                if slot_end <= start_time:
                    team_index = (team_index + 1) % len(teams)
                    continue

                # Adjust start if needed
                if slot_start < start_time:
                    slot_start = start_time

                slot = WatchSlot(
                    start_time=slot_start,
                    end_time=slot_end,
                    crew_ids=teams[team_index].copy(),
                    watch_captain_id=teams[team_index][0] if teams[team_index] else None,
                    period_name=period.value,
                )
                slots.append(slot)
                team_index = (team_index + 1) % len(teams)

            current_day += timedelta(days=1)

        return slots

    def _generate_traditional(
        self,
        crew_ids: List[str],
        start_time: datetime,
        duration_days: int,
        teams: Optional[List[List[str]]] = None
    ) -> List[WatchSlot]:
        """Generate traditional 4-hour watch schedule."""
        slots = []
        if teams is None:
            teams = self._split_into_teams(crew_ids, 2)

        watch_pattern = [
            (0, 4, WatchPeriod.MIDDLE_WATCH),
            (4, 8, WatchPeriod.MORNING_WATCH),
            (8, 12, WatchPeriod.FORENOON_WATCH),
            (12, 16, WatchPeriod.AFTERNOON_WATCH),
            (16, 20, WatchPeriod.FIRST_WATCH),
            (20, 24, WatchPeriod.FIRST_WATCH),
        ]

        current_day = start_time.replace(hour=0, minute=0, second=0, microsecond=0)
        team_index = 0

        for day in range(duration_days):
            for start_hour, end_hour, period in watch_pattern:
                slot_start = current_day + timedelta(hours=start_hour)
                slot_end = current_day + timedelta(hours=end_hour)

                if slot_end <= start_time:
                    team_index = (team_index + 1) % len(teams)
                    continue

                if slot_start < start_time:
                    slot_start = start_time

                slot = WatchSlot(
                    start_time=slot_start,
                    end_time=slot_end,
                    crew_ids=teams[team_index].copy(),
                    watch_captain_id=teams[team_index][0] if teams[team_index] else None,
                    period_name=period.value,
                )
                slots.append(slot)
                team_index = (team_index + 1) % len(teams)

            current_day += timedelta(days=1)

        return slots

    def _generate_two_watch(
        self,
        crew_ids: List[str],
        start_time: datetime,
        duration_days: int,
        hours_on: int,
        teams: Optional[List[List[str]]] = None
    ) -> List[WatchSlot]:
        """Generate 2-watch system (X on, X off)."""
        slots = []
        if teams is None:
            teams = self._split_into_teams(crew_ids, 2)

        current_time = start_time
        end_time = start_time + timedelta(days=duration_days)
        team_index = 0

        while current_time < end_time:
            slot_end = current_time + timedelta(hours=hours_on)
            if slot_end > end_time:
                slot_end = end_time

            slot = WatchSlot(
                start_time=current_time,
                end_time=slot_end,
                crew_ids=teams[team_index].copy(),
                watch_captain_id=teams[team_index][0] if teams[team_index] else None,
                period_name=WatchPeriod.CUSTOM.value,
            )
            slots.append(slot)

            current_time = slot_end
            team_index = (team_index + 1) % len(teams)

        return slots

    def _generate_three_watch(
        self,
        crew_ids: List[str],
        start_time: datetime,
        duration_days: int,
        teams: Optional[List[List[str]]] = None
    ) -> List[WatchSlot]:
        """Generate 3-watch system (4 on, 8 off)."""
        slots = []
        if teams is None:
            teams = self._split_into_teams(crew_ids, 3)

        current_time = start_time
        end_time = start_time + timedelta(days=duration_days)
        team_index = 0

        while current_time < end_time:
            slot_end = current_time + timedelta(hours=4)
            if slot_end > end_time:
                slot_end = end_time

            slot = WatchSlot(
                start_time=current_time,
                end_time=slot_end,
                crew_ids=teams[team_index].copy(),
                watch_captain_id=teams[team_index][0] if teams[team_index] else None,
                period_name=WatchPeriod.CUSTOM.value,
            )
            slots.append(slot)

            current_time = slot_end
            team_index = (team_index + 1) % len(teams)

        return slots

    def _generate_short_handed(
        self,
        crew_ids: List[str],
        start_time: datetime,
        duration_days: int,
        teams: Optional[List[List[str]]] = None
    ) -> List[WatchSlot]:
        """Generate short-handed 3 on, 3 off schedule."""
        return self._generate_two_watch(crew_ids, start_time, duration_days, 3, teams)


@dataclass
class FatigueStatus:
    """Fatigue tracking for a crew member."""
    crew_id: str
    calculated_at: datetime = field(default_factory=datetime.now)

    # Sleep totals
    sleep_last_24h: float = 0.0  # hours
    sleep_last_48h: float = 0.0  # hours
    sleep_last_72h: float = 0.0  # hours

    # Watch hours
    watch_hours_last_24h: float = 0.0
    watch_hours_last_48h: float = 0.0

    # Quality factors
    average_sleep_quality: float = 3.0  # 1-5 scale
    interrupted_sleep_count: int = 0

    @property
    def fatigue_score(self) -> float:
        """
        Calculate fatigue score (0-100, higher = more fatigued).
        Based on sleep debt and watch hours.
        """
        # Target: 7 hours sleep per 24h
        target_24h = 7.0
        target_48h = 14.0
        target_72h = 21.0

        # Calculate sleep debt
        debt_24h = max(0, target_24h - self.sleep_last_24h) / target_24h * 100
        debt_48h = max(0, target_48h - self.sleep_last_48h) / target_48h * 100
        debt_72h = max(0, target_72h - self.sleep_last_72h) / target_72h * 100

        # Weight recent sleep more heavily
        weighted_debt = (debt_24h * 0.5 + debt_48h * 0.3 + debt_72h * 0.2)

        # Factor in sleep quality
        quality_factor = (5 - self.average_sleep_quality) / 4 * 20

        # Factor in interrupted sleep
        interrupt_factor = min(self.interrupted_sleep_count * 5, 20)

        score = weighted_debt + quality_factor + interrupt_factor
        return min(100, max(0, score))

    @property
    def fatigue_level(self) -> str:
        """Get fatigue level description."""
        score = self.fatigue_score
        if score < 20:
            return "Well Rested"
        elif score < 40:
            return "Adequate"
        elif score < 60:
            return "Tired"
        elif score < 80:
            return "Fatigued"
        else:
            return "Critical"

    @property
    def is_safe_for_watch(self) -> bool:
        """Check if crew member is safe to stand watch."""
        return self.fatigue_score < 80

    @property
    def needs_rest(self) -> bool:
        """Check if crew member needs priority rest."""
        return self.fatigue_score >= 60


class WatchManager:
    """Manages watch schedules and fatigue tracking."""

    def __init__(self, data_path: Optional[Path] = None):
        """
        Initialize watch manager.

        Args:
            data_path: Path to store watch data
        """
        self.data_path = data_path or Path.home() / ".openhelm" / "crew"
        self.data_path.mkdir(parents=True, exist_ok=True)

        self._schedule: List[WatchSlot] = []
        self._sleep_records: Dict[str, List[SleepRecord]] = {}
        self._handoffs: List[WatchHandoff] = []

        self._load_data()

    def _load_data(self):
        """Load watch data from storage."""
        # Implementation would load from JSON files
        pass

    def _save_data(self):
        """Save watch data to storage."""
        # Implementation would save to JSON files
        pass

    def create_schedule(
        self,
        crew_ids: List[str],
        start_time: datetime,
        duration_days: int,
        system: WatchSystem = WatchSystem.SWEDISH,
        teams: Optional[List[List[str]]] = None
    ) -> List[WatchSlot]:
        """
        Create a new watch schedule.

        Args:
            crew_ids: List of crew member IDs
            start_time: When the passage starts
            duration_days: Number of days
            system: Watch rotation system
            teams: Optional pre-defined teams

        Returns:
            Generated watch schedule
        """
        generator = WatchScheduleGenerator(system)
        self._schedule = generator.generate_schedule(
            crew_ids, start_time, duration_days, teams
        )
        self._save_data()
        return self._schedule

    def get_current_watch(self, at_time: Optional[datetime] = None) -> Optional[WatchSlot]:
        """Get the current active watch."""
        check_time = at_time or datetime.now()
        for slot in self._schedule:
            if slot.is_during(check_time):
                return slot
        return None

    def get_next_watch(self, at_time: Optional[datetime] = None) -> Optional[WatchSlot]:
        """Get the next upcoming watch."""
        check_time = at_time or datetime.now()
        future_watches = [s for s in self._schedule if s.start_time > check_time]
        if future_watches:
            return min(future_watches, key=lambda s: s.start_time)
        return None

    def get_crew_next_watch(
        self,
        crew_id: str,
        at_time: Optional[datetime] = None
    ) -> Optional[WatchSlot]:
        """Get next watch for a specific crew member."""
        check_time = at_time or datetime.now()
        crew_watches = [
            s for s in self._schedule
            if crew_id in s.crew_ids and s.start_time > check_time
        ]
        if crew_watches:
            return min(crew_watches, key=lambda s: s.start_time)
        return None

    def get_schedule_for_day(self, target_date: date) -> List[WatchSlot]:
        """Get all watches for a specific day."""
        return [
            s for s in self._schedule
            if s.start_time.date() == target_date or s.end_time.date() == target_date
        ]

    def get_schedule_range(
        self,
        start: datetime,
        end: datetime
    ) -> List[WatchSlot]:
        """Get watches within a time range."""
        return [
            s for s in self._schedule
            if s.end_time > start and s.start_time < end
        ]

    def record_sleep(
        self,
        crew_id: str,
        start_time: datetime,
        end_time: datetime,
        quality: int = 3,
        interrupted: bool = False,
        notes: str = ""
    ) -> SleepRecord:
        """
        Record sleep for a crew member.

        Args:
            crew_id: Crew member ID
            start_time: When sleep started
            end_time: When sleep ended
            quality: Sleep quality 1-5
            interrupted: Whether sleep was interrupted
            notes: Any notes

        Returns:
            Created sleep record
        """
        record = SleepRecord(
            crew_id=crew_id,
            start_time=start_time,
            end_time=end_time,
            quality=quality,
            interrupted=interrupted,
            notes=notes
        )

        if crew_id not in self._sleep_records:
            self._sleep_records[crew_id] = []
        self._sleep_records[crew_id].append(record)
        self._save_data()
        return record

    def start_sleep(self, crew_id: str) -> SleepRecord:
        """Start a sleep record (end time set later)."""
        record = SleepRecord(
            crew_id=crew_id,
            start_time=datetime.now()
        )
        if crew_id not in self._sleep_records:
            self._sleep_records[crew_id] = []
        self._sleep_records[crew_id].append(record)
        self._save_data()
        return record

    def end_sleep(
        self,
        crew_id: str,
        quality: int = 3,
        interrupted: bool = False
    ) -> Optional[SleepRecord]:
        """End the most recent sleep record."""
        if crew_id not in self._sleep_records:
            return None

        for record in reversed(self._sleep_records[crew_id]):
            if record.end_time is None:
                record.end_time = datetime.now()
                record.quality = quality
                record.interrupted = interrupted
                self._save_data()
                return record
        return None

    def get_fatigue_status(self, crew_id: str) -> FatigueStatus:
        """Calculate fatigue status for a crew member."""
        now = datetime.now()
        status = FatigueStatus(crew_id=crew_id, calculated_at=now)

        records = self._sleep_records.get(crew_id, [])

        # Calculate sleep in last 24, 48, 72 hours
        cutoff_24h = now - timedelta(hours=24)
        cutoff_48h = now - timedelta(hours=48)
        cutoff_72h = now - timedelta(hours=72)

        sleep_24h = 0.0
        sleep_48h = 0.0
        sleep_72h = 0.0
        quality_sum = 0.0
        quality_count = 0
        interrupted_count = 0

        for record in records:
            if record.end_time is None:
                continue

            if record.end_time > cutoff_72h:
                # Calculate overlap with 72h window
                overlap_start = max(record.start_time, cutoff_72h)
                overlap_end = min(record.end_time, now)
                if overlap_end > overlap_start:
                    hours = (overlap_end - overlap_start).total_seconds() / 3600
                    sleep_72h += hours

                    if record.start_time > cutoff_48h:
                        sleep_48h += hours
                    elif record.end_time > cutoff_48h:
                        h = (record.end_time - cutoff_48h).total_seconds() / 3600
                        sleep_48h += h

                    if record.start_time > cutoff_24h:
                        sleep_24h += hours
                    elif record.end_time > cutoff_24h:
                        h = (record.end_time - cutoff_24h).total_seconds() / 3600
                        sleep_24h += h

                    quality_sum += record.quality
                    quality_count += 1
                    if record.interrupted:
                        interrupted_count += 1

        status.sleep_last_24h = sleep_24h
        status.sleep_last_48h = sleep_48h
        status.sleep_last_72h = sleep_72h
        status.average_sleep_quality = quality_sum / quality_count if quality_count > 0 else 3.0
        status.interrupted_sleep_count = interrupted_count

        # Calculate watch hours
        for slot in self._schedule:
            if crew_id not in slot.crew_ids:
                continue
            if slot.end_time > cutoff_24h and slot.start_time < now:
                overlap_start = max(slot.start_time, cutoff_24h)
                overlap_end = min(slot.end_time, now)
                if overlap_end > overlap_start:
                    hours = (overlap_end - overlap_start).total_seconds() / 3600
                    status.watch_hours_last_24h += hours
            if slot.end_time > cutoff_48h and slot.start_time < now:
                overlap_start = max(slot.start_time, cutoff_48h)
                overlap_end = min(slot.end_time, now)
                if overlap_end > overlap_start:
                    hours = (overlap_end - overlap_start).total_seconds() / 3600
                    status.watch_hours_last_48h += hours

        return status

    def verify_fair_rotation(self) -> Dict[str, Dict[str, float]]:
        """
        Verify that watch rotation is fair across crew.

        Returns:
            Dictionary with crew_id -> stats about their watches
        """
        stats: Dict[str, Dict[str, float]] = {}

        for slot in self._schedule:
            for crew_id in slot.crew_ids:
                if crew_id not in stats:
                    stats[crew_id] = {
                        "total_hours": 0.0,
                        "night_hours": 0.0,
                        "day_hours": 0.0,
                        "watch_count": 0,
                    }
                hours = slot.duration_hours
                stats[crew_id]["total_hours"] += hours
                stats[crew_id]["watch_count"] += 1
                if slot.is_night_watch():
                    stats[crew_id]["night_hours"] += hours
                else:
                    stats[crew_id]["day_hours"] += hours

        return stats

    def create_handoff(
        self,
        watch_slot_id: str,
        off_going_crew_ids: List[str],
        on_coming_crew_ids: List[str]
    ) -> WatchHandoff:
        """Create a watch handoff record."""
        handoff = WatchHandoff(
            watch_slot_id=watch_slot_id,
            off_going_crew_ids=off_going_crew_ids,
            on_coming_crew_ids=on_coming_crew_ids,
            checklist=[
                HandoffChecklistItem(item=item)
                for item in DEFAULT_HANDOFF_CHECKLIST
            ]
        )
        self._handoffs.append(handoff)
        self._save_data()
        return handoff

    def complete_handoff_item(
        self,
        handoff_id: str,
        item_index: int,
        checked: bool = True,
        notes: str = ""
    ) -> bool:
        """Mark a handoff checklist item as complete."""
        for handoff in self._handoffs:
            if handoff.id == handoff_id:
                if 0 <= item_index < len(handoff.checklist):
                    handoff.checklist[item_index].checked = checked
                    handoff.checklist[item_index].notes = notes
                    self._save_data()
                    return True
        return False

    def to_dict(self) -> Dict[str, Any]:
        """Convert watch manager state to dictionary."""
        return {
            "schedule": [
                {
                    "id": s.id,
                    "start_time": s.start_time.isoformat(),
                    "end_time": s.end_time.isoformat(),
                    "crew_ids": s.crew_ids,
                    "watch_captain_id": s.watch_captain_id,
                    "period_name": s.period_name,
                    "is_night": s.is_night_watch(),
                    "duration_hours": s.duration_hours,
                }
                for s in self._schedule
            ],
        }
