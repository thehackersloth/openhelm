"""
Maintenance Scheduler - Auto-generates maintenance tasks.

This module handles:
- Tracking maintenance items and their schedules
- Auto-generating tasks when maintenance is due
- Calculating next due dates based on hours/time/usage
- Syncing with engine hours from Signal K
"""

import json
import time
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Callable, Optional

from openhelm.maintenance.templates import MaintenanceTemplate, get_all_templates


class TriggerType(str, Enum):
    """What triggers maintenance being due."""
    HOURS = "hours"           # Engine hours
    DAYS = "days"             # Calendar days
    MONTHS = "months"         # Calendar months
    SEASONAL = "seasonal"     # Specific season (spring/fall)
    USAGE = "usage"           # Usage-based (fuel burned, miles sailed)


class MaintenanceStatus(str, Enum):
    """Status of a maintenance item."""
    OK = "ok"                 # Not due yet
    DUE_SOON = "due_soon"     # Due within warning threshold
    OVERDUE = "overdue"       # Past due
    COMPLETED = "completed"   # Just completed


@dataclass
class MaintenanceLog:
    """Record of completed maintenance."""
    item_id: str
    completed_at: float       # Unix timestamp
    engine_hours: float       # Hours at completion
    notes: str = ""
    cost: float = 0.0
    parts_used: list[str] = field(default_factory=list)


@dataclass
class MaintenanceItem:
    """
    A scheduled maintenance item.

    Auto-calculates when next due based on:
    - Last completed date/hours
    - Interval (hours, days, or months)
    - Current engine hours
    """
    id: str
    name: str
    description: str
    category: str
    trigger_type: TriggerType
    interval: int                          # Hours, days, or months
    warning_threshold: float = 0.1         # Warn at 10% remaining

    # Current state
    last_completed_at: Optional[float] = None
    last_completed_hours: Optional[float] = None

    # Optional fields
    parts: list[str] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)
    estimated_time_minutes: int = 30
    difficulty: str = "easy"               # easy, medium, hard, professional
    reference_url: str = ""

    @classmethod
    def from_template(cls, template: MaintenanceTemplate, item_id: str = None) -> "MaintenanceItem":
        """Create maintenance item from template."""
        return cls(
            id=item_id or template.id,
            name=template.name,
            description=template.description,
            category=template.category,
            trigger_type=template.trigger_type,
            interval=template.interval,
            warning_threshold=template.warning_threshold,
            parts=template.parts.copy(),
            tools=template.tools.copy(),
            estimated_time_minutes=template.estimated_time_minutes,
            difficulty=template.difficulty,
            reference_url=template.reference_url,
        )

    def get_status(self, current_hours: float, current_time: float = None) -> MaintenanceStatus:
        """Calculate current status based on hours/time."""
        if current_time is None:
            current_time = time.time()

        remaining = self.get_remaining(current_hours, current_time)

        if remaining is None:
            return MaintenanceStatus.DUE_SOON  # Never done, do it now

        if remaining <= 0:
            return MaintenanceStatus.OVERDUE

        # Calculate warning threshold
        if self.trigger_type == TriggerType.HOURS:
            threshold = self.interval * self.warning_threshold
        elif self.trigger_type == TriggerType.DAYS:
            threshold = self.interval * self.warning_threshold
        elif self.trigger_type == TriggerType.MONTHS:
            threshold = self.interval * 30 * self.warning_threshold  # Approximate
        else:
            threshold = self.interval * self.warning_threshold

        if remaining <= threshold:
            return MaintenanceStatus.DUE_SOON

        return MaintenanceStatus.OK

    def get_remaining(self, current_hours: float, current_time: float = None) -> Optional[float]:
        """
        Get remaining hours/days until due.
        Returns None if never completed.
        """
        if current_time is None:
            current_time = time.time()

        if self.trigger_type == TriggerType.HOURS:
            if self.last_completed_hours is None:
                return None
            next_due = self.last_completed_hours + self.interval
            return next_due - current_hours

        elif self.trigger_type == TriggerType.DAYS:
            if self.last_completed_at is None:
                return None
            next_due = self.last_completed_at + (self.interval * 86400)
            return (next_due - current_time) / 86400

        elif self.trigger_type == TriggerType.MONTHS:
            if self.last_completed_at is None:
                return None
            # Approximate months as 30 days
            next_due = self.last_completed_at + (self.interval * 30 * 86400)
            return (next_due - current_time) / 86400

        return None

    def get_next_due_date(self, current_hours: float = 0) -> Optional[datetime]:
        """Get the next due date as datetime."""
        if self.trigger_type == TriggerType.HOURS:
            # Can't predict date for hours-based without usage rate
            return None

        if self.last_completed_at is None:
            return datetime.now()  # Due now

        if self.trigger_type == TriggerType.DAYS:
            return datetime.fromtimestamp(
                self.last_completed_at + (self.interval * 86400)
            )
        elif self.trigger_type == TriggerType.MONTHS:
            last = datetime.fromtimestamp(self.last_completed_at)
            # Add months properly
            month = last.month + self.interval
            year = last.year + (month - 1) // 12
            month = ((month - 1) % 12) + 1
            try:
                return last.replace(year=year, month=month)
            except ValueError:
                # Handle edge case like Jan 31 + 1 month
                return last.replace(year=year, month=month, day=28)

        return None

    def mark_completed(
        self,
        engine_hours: float,
        notes: str = "",
        cost: float = 0.0,
        parts_used: list[str] = None,
    ) -> MaintenanceLog:
        """Mark this item as completed, return log entry."""
        now = time.time()

        log = MaintenanceLog(
            item_id=self.id,
            completed_at=now,
            engine_hours=engine_hours,
            notes=notes,
            cost=cost,
            parts_used=parts_used or [],
        )

        self.last_completed_at = now
        self.last_completed_hours = engine_hours

        return log

    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "trigger_type": self.trigger_type.value,
            "interval": self.interval,
            "warning_threshold": self.warning_threshold,
            "last_completed_at": self.last_completed_at,
            "last_completed_hours": self.last_completed_hours,
            "parts": self.parts,
            "tools": self.tools,
            "estimated_time_minutes": self.estimated_time_minutes,
            "difficulty": self.difficulty,
            "reference_url": self.reference_url,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "MaintenanceItem":
        """Create from dictionary."""
        return cls(
            id=data["id"],
            name=data["name"],
            description=data["description"],
            category=data["category"],
            trigger_type=TriggerType(data["trigger_type"]),
            interval=data["interval"],
            warning_threshold=data.get("warning_threshold", 0.1),
            last_completed_at=data.get("last_completed_at"),
            last_completed_hours=data.get("last_completed_hours"),
            parts=data.get("parts", []),
            tools=data.get("tools", []),
            estimated_time_minutes=data.get("estimated_time_minutes", 30),
            difficulty=data.get("difficulty", "easy"),
            reference_url=data.get("reference_url", ""),
        )


class MaintenanceScheduler:
    """
    Auto-generates and manages maintenance schedules.

    Key features:
    - Load predefined templates for common boat systems
    - Auto-sync engine hours from Signal K
    - Generate alerts when maintenance is due
    - Track completion history
    """

    def __init__(
        self,
        data_path: Path = None,
        signalk_client=None,
        on_due_callback: Callable[[MaintenanceItem], None] = None,
    ):
        self.data_path = data_path or Path.home() / ".openhelm" / "maintenance"
        self.data_path.mkdir(parents=True, exist_ok=True)

        self.signalk = signalk_client
        self.on_due_callback = on_due_callback

        self.items: dict[str, MaintenanceItem] = {}
        self.logs: list[MaintenanceLog] = []

        self._engine_hours: float = 0.0
        self._last_check: float = 0.0

        # Load saved state
        self._load()

    @property
    def engine_hours(self) -> float:
        """Get current engine hours, fetching from Signal K if available."""
        if self.signalk:
            try:
                value = self.signalk.get_value("propulsion.main.runTime")
                if value and value.value:
                    self._engine_hours = value.value / 3600  # Convert seconds to hours
            except Exception:
                pass
        return self._engine_hours

    @engine_hours.setter
    def engine_hours(self, value: float):
        """Manually set engine hours."""
        self._engine_hours = value
        self._save()

    def auto_populate(self, engine_type: str = None, boat_type: str = "sailboat"):
        """
        Auto-populate maintenance items from templates.

        This is the "mindless" setup - just call this and get a full
        maintenance schedule based on industry standards.
        """
        templates = get_all_templates(engine_type=engine_type, boat_type=boat_type)

        for template in templates:
            if template.id not in self.items:
                self.items[template.id] = MaintenanceItem.from_template(template)

        self._save()

    def add_item(self, item: MaintenanceItem):
        """Add a maintenance item."""
        self.items[item.id] = item
        self._save()

    def remove_item(self, item_id: str):
        """Remove a maintenance item."""
        if item_id in self.items:
            del self.items[item_id]
            self._save()

    def get_item(self, item_id: str) -> Optional[MaintenanceItem]:
        """Get a specific item."""
        return self.items.get(item_id)

    def get_all_items(self) -> list[MaintenanceItem]:
        """Get all maintenance items."""
        return list(self.items.values())

    def get_items_by_category(self, category: str) -> list[MaintenanceItem]:
        """Get items filtered by category."""
        return [item for item in self.items.values() if item.category == category]

    def get_due_items(self) -> list[MaintenanceItem]:
        """Get all items that are due or overdue."""
        hours = self.engine_hours
        now = time.time()

        due = []
        for item in self.items.values():
            status = item.get_status(hours, now)
            if status in (MaintenanceStatus.DUE_SOON, MaintenanceStatus.OVERDUE):
                due.append(item)

        # Sort by urgency (overdue first, then by remaining time)
        def sort_key(item):
            status = item.get_status(hours, now)
            remaining = item.get_remaining(hours, now)
            if remaining is None:
                return (0, 0)  # Never done = most urgent
            return (0 if status == MaintenanceStatus.OVERDUE else 1, remaining)

        return sorted(due, key=sort_key)

    def get_overdue_items(self) -> list[MaintenanceItem]:
        """Get only overdue items."""
        hours = self.engine_hours
        now = time.time()
        return [
            item for item in self.items.values()
            if item.get_status(hours, now) == MaintenanceStatus.OVERDUE
        ]

    def get_upcoming_items(self, days: int = 30) -> list[MaintenanceItem]:
        """Get items due within the next N days."""
        hours = self.engine_hours
        now = time.time()

        upcoming = []
        for item in self.items.values():
            if item.trigger_type == TriggerType.HOURS:
                # Skip hours-based for upcoming (can't predict)
                continue

            next_due = item.get_next_due_date()
            if next_due:
                days_until = (next_due - datetime.now()).days
                if 0 <= days_until <= days:
                    upcoming.append(item)

        return sorted(upcoming, key=lambda x: x.get_next_due_date() or datetime.max)

    def get_status_summary(self) -> dict:
        """Get summary of maintenance status."""
        hours = self.engine_hours
        now = time.time()

        summary = {
            "total": len(self.items),
            "ok": 0,
            "due_soon": 0,
            "overdue": 0,
            "never_done": 0,
            "engine_hours": hours,
            "by_category": {},
        }

        for item in self.items.values():
            status = item.get_status(hours, now)

            if item.last_completed_at is None:
                summary["never_done"] += 1

            if status == MaintenanceStatus.OK:
                summary["ok"] += 1
            elif status == MaintenanceStatus.DUE_SOON:
                summary["due_soon"] += 1
            elif status == MaintenanceStatus.OVERDUE:
                summary["overdue"] += 1

            # Category breakdown
            cat = item.category
            if cat not in summary["by_category"]:
                summary["by_category"][cat] = {"ok": 0, "due_soon": 0, "overdue": 0}

            if status == MaintenanceStatus.OK:
                summary["by_category"][cat]["ok"] += 1
            elif status == MaintenanceStatus.DUE_SOON:
                summary["by_category"][cat]["due_soon"] += 1
            elif status == MaintenanceStatus.OVERDUE:
                summary["by_category"][cat]["overdue"] += 1

        return summary

    def complete_item(
        self,
        item_id: str,
        notes: str = "",
        cost: float = 0.0,
        parts_used: list[str] = None,
    ) -> Optional[MaintenanceLog]:
        """Mark an item as completed."""
        item = self.items.get(item_id)
        if not item:
            return None

        log = item.mark_completed(
            engine_hours=self.engine_hours,
            notes=notes,
            cost=cost,
            parts_used=parts_used,
        )

        self.logs.append(log)
        self._save()

        return log

    def get_logs(self, item_id: str = None, limit: int = 100) -> list[MaintenanceLog]:
        """Get maintenance logs, optionally filtered by item."""
        logs = self.logs

        if item_id:
            logs = [log for log in logs if log.item_id == item_id]

        # Sort by date, newest first
        logs = sorted(logs, key=lambda x: x.completed_at, reverse=True)

        return logs[:limit]

    def get_total_cost(self, days: int = 365) -> float:
        """Get total maintenance cost over period."""
        cutoff = time.time() - (days * 86400)
        return sum(
            log.cost for log in self.logs
            if log.completed_at >= cutoff
        )

    def check_and_notify(self):
        """Check for due items and trigger callbacks."""
        if not self.on_due_callback:
            return

        due_items = self.get_due_items()
        for item in due_items:
            self.on_due_callback(item)

    def export_schedule(self) -> dict:
        """Export full schedule as dictionary."""
        hours = self.engine_hours
        now = time.time()

        items_data = []
        for item in self.items.values():
            data = item.to_dict()
            data["status"] = item.get_status(hours, now).value
            data["remaining"] = item.get_remaining(hours, now)
            next_due = item.get_next_due_date()
            data["next_due"] = next_due.isoformat() if next_due else None
            items_data.append(data)

        return {
            "engine_hours": hours,
            "timestamp": now,
            "items": items_data,
            "summary": self.get_status_summary(),
        }

    def _save(self):
        """Save state to disk."""
        data = {
            "engine_hours": self._engine_hours,
            "items": [item.to_dict() for item in self.items.values()],
            "logs": [asdict(log) for log in self.logs],
        }

        with open(self.data_path / "schedule.json", "w") as f:
            json.dump(data, f, indent=2)

    def _load(self):
        """Load state from disk."""
        path = self.data_path / "schedule.json"
        if not path.exists():
            return

        try:
            with open(path) as f:
                data = json.load(f)

            self._engine_hours = data.get("engine_hours", 0.0)

            for item_data in data.get("items", []):
                item = MaintenanceItem.from_dict(item_data)
                self.items[item.id] = item

            for log_data in data.get("logs", []):
                self.logs.append(MaintenanceLog(**log_data))
        except Exception as e:
            print(f"Error loading maintenance data: {e}")
