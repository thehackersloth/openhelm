"""
OpenHelm Task Assignment System.

Manages daily boat chores, cooking schedules, and responsibility tracking:
- Daily boat chores rotation
- Cooking schedule
- Responsibility matrix
- Task completion tracking
"""

from dataclasses import dataclass, field
from datetime import datetime, date, timedelta
from enum import Enum
from typing import Optional, List, Dict, Any, Set
from pathlib import Path
import json
import uuid


class TaskCategory(Enum):
    """Categories for boat tasks."""
    CLEANING = "cleaning"
    COOKING = "cooking"
    MAINTENANCE = "maintenance"
    NAVIGATION = "navigation"
    SAFETY = "safety"
    PROVISIONING = "provisioning"
    ADMIN = "admin"
    OTHER = "other"


class TaskPriority(Enum):
    """Task priority levels."""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    URGENT = 4


class TaskStatus(Enum):
    """Task completion status."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    SKIPPED = "skipped"
    DEFERRED = "deferred"


class RecurrencePattern(Enum):
    """How often a task recurs."""
    ONCE = "once"
    DAILY = "daily"
    EVERY_OTHER_DAY = "every_other_day"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


@dataclass
class TaskDefinition:
    """Definition of a recurring task template."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    description: str = ""
    category: TaskCategory = TaskCategory.OTHER
    priority: TaskPriority = TaskPriority.NORMAL
    recurrence: RecurrencePattern = RecurrencePattern.DAILY
    estimated_minutes: int = 15
    requires_skills: List[str] = field(default_factory=list)

    # Rotation settings
    rotate_assignment: bool = True
    eligible_crew_ids: List[str] = field(default_factory=list)  # Empty = all crew

    # Time constraints
    preferred_time_start: Optional[str] = None  # "HH:MM" format
    preferred_time_end: Optional[str] = None

    # Dependencies
    depends_on_tasks: List[str] = field(default_factory=list)  # Task IDs

    is_active: bool = True
    notes: str = ""


@dataclass
class TaskInstance:
    """A specific instance of a task to be completed."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    definition_id: str = ""
    name: str = ""
    description: str = ""
    category: TaskCategory = TaskCategory.OTHER
    priority: TaskPriority = TaskPriority.NORMAL

    # Assignment
    assigned_to: List[str] = field(default_factory=list)  # Crew IDs
    assigned_by: Optional[str] = None
    assigned_at: datetime = field(default_factory=datetime.now)

    # Scheduling
    due_date: date = field(default_factory=date.today)
    due_time: Optional[str] = None  # "HH:MM" format

    # Status tracking
    status: TaskStatus = TaskStatus.PENDING
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    completed_by: Optional[str] = None

    # Completion details
    completion_notes: str = ""
    time_spent_minutes: Optional[int] = None
    quality_rating: Optional[int] = None  # 1-5

    def is_overdue(self) -> bool:
        """Check if task is overdue."""
        if self.status in (TaskStatus.COMPLETED, TaskStatus.SKIPPED):
            return False
        now = datetime.now()
        if self.due_time:
            hour, minute = map(int, self.due_time.split(':'))
            due_datetime = datetime.combine(self.due_date, datetime.min.time().replace(hour=hour, minute=minute))
            return now > due_datetime
        return now.date() > self.due_date

    def start(self, crew_id: Optional[str] = None):
        """Mark task as started."""
        self.status = TaskStatus.IN_PROGRESS
        self.started_at = datetime.now()
        if crew_id and crew_id not in self.assigned_to:
            self.assigned_to.append(crew_id)

    def complete(
        self,
        completed_by: str,
        notes: str = "",
        time_spent: Optional[int] = None,
        quality: Optional[int] = None
    ):
        """Mark task as completed."""
        self.status = TaskStatus.COMPLETED
        self.completed_at = datetime.now()
        self.completed_by = completed_by
        self.completion_notes = notes
        self.time_spent_minutes = time_spent
        self.quality_rating = quality

    def skip(self, reason: str = ""):
        """Mark task as skipped."""
        self.status = TaskStatus.SKIPPED
        self.completion_notes = reason

    def defer(self, new_due_date: date, reason: str = ""):
        """Defer task to a new date."""
        self.status = TaskStatus.DEFERRED
        self.due_date = new_due_date
        self.completion_notes = reason


# Default boat chores
DEFAULT_DAILY_CHORES = [
    TaskDefinition(
        name="Cockpit Wash Down",
        description="Rinse cockpit with fresh water, clean cushions if needed",
        category=TaskCategory.CLEANING,
        estimated_minutes=15,
        preferred_time_start="08:00",
    ),
    TaskDefinition(
        name="Head Cleaning",
        description="Clean toilet, sink, and mirror. Check holding tank level.",
        category=TaskCategory.CLEANING,
        estimated_minutes=20,
        preferred_time_start="09:00",
    ),
    TaskDefinition(
        name="Galley Cleaning",
        description="Clean counters, stove, sink. Wipe down surfaces.",
        category=TaskCategory.CLEANING,
        estimated_minutes=15,
    ),
    TaskDefinition(
        name="Salon Tidy",
        description="Straighten up salon, organize loose items, vacuum if needed",
        category=TaskCategory.CLEANING,
        estimated_minutes=15,
    ),
    TaskDefinition(
        name="Bilge Check",
        description="Check bilge for water accumulation, run pump if needed",
        category=TaskCategory.SAFETY,
        priority=TaskPriority.HIGH,
        estimated_minutes=5,
    ),
    TaskDefinition(
        name="Engine Check",
        description="Check oil, coolant, belt tension, look for leaks",
        category=TaskCategory.MAINTENANCE,
        priority=TaskPriority.HIGH,
        estimated_minutes=10,
        requires_skills=["Engine Maintenance"],
    ),
    TaskDefinition(
        name="Deck Walk-Around",
        description="Inspect rigging, check for chafe, ensure all gear secure",
        category=TaskCategory.SAFETY,
        estimated_minutes=10,
    ),
    TaskDefinition(
        name="Weather Update",
        description="Download weather files, update forecast board",
        category=TaskCategory.NAVIGATION,
        priority=TaskPriority.HIGH,
        estimated_minutes=15,
        preferred_time_start="07:00",
    ),
    TaskDefinition(
        name="Navigation Log",
        description="Update ship's log with position, conditions, events",
        category=TaskCategory.NAVIGATION,
        estimated_minutes=10,
        recurrence=RecurrencePattern.DAILY,
    ),
]

DEFAULT_WEEKLY_CHORES = [
    TaskDefinition(
        name="Deep Clean Head",
        description="Full cleaning of head including walls and floor",
        category=TaskCategory.CLEANING,
        recurrence=RecurrencePattern.WEEKLY,
        estimated_minutes=45,
    ),
    TaskDefinition(
        name="Provision Inventory",
        description="Check food stores, update inventory, plan meals",
        category=TaskCategory.PROVISIONING,
        recurrence=RecurrencePattern.WEEKLY,
        estimated_minutes=30,
    ),
    TaskDefinition(
        name="Water Tank Check",
        description="Check water tank levels, plan conservation if needed",
        category=TaskCategory.MAINTENANCE,
        recurrence=RecurrencePattern.WEEKLY,
        estimated_minutes=10,
    ),
    TaskDefinition(
        name="Safety Equipment Check",
        description="Inspect life jackets, flares, fire extinguishers",
        category=TaskCategory.SAFETY,
        priority=TaskPriority.HIGH,
        recurrence=RecurrencePattern.WEEKLY,
        estimated_minutes=20,
    ),
    TaskDefinition(
        name="Rigging Inspection",
        description="Detailed inspection of all standing and running rigging",
        category=TaskCategory.MAINTENANCE,
        recurrence=RecurrencePattern.WEEKLY,
        estimated_minutes=30,
        requires_skills=["Rigging"],
    ),
]


@dataclass
class MealPlan:
    """Meal planning entry."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    meal_date: date = field(default_factory=date.today)
    meal_type: str = "dinner"  # breakfast, lunch, dinner, snack
    chef_id: str = ""
    helper_ids: List[str] = field(default_factory=list)

    # Meal details
    menu: str = ""
    recipe_notes: str = ""
    prep_time_minutes: int = 30
    dietary_notes: str = ""

    # Status
    is_completed: bool = False
    actual_menu: str = ""
    rating: Optional[int] = None  # 1-5 crew rating
    notes: str = ""


@dataclass
class CookingRotation:
    """Cooking schedule rotation."""
    crew_ids: List[str] = field(default_factory=list)
    current_index: int = 0
    meals_per_rotation: int = 1  # How many meals before rotating

    def get_next_chef(self) -> str:
        """Get the next crew member to cook."""
        if not self.crew_ids:
            return ""
        chef = self.crew_ids[self.current_index]
        return chef

    def advance_rotation(self):
        """Advance to the next person in rotation."""
        if self.crew_ids:
            self.current_index = (self.current_index + 1) % len(self.crew_ids)


class ResponsibilityArea(Enum):
    """Areas of responsibility on the boat."""
    NAVIGATION = "navigation"
    ENGINEERING = "engineering"
    SAFETY = "safety"
    MEDICAL = "medical"
    COMMUNICATIONS = "communications"
    PROVISIONING = "provisioning"
    ENTERTAINMENT = "entertainment"
    PHOTOGRAPHY = "photography"
    FISHING = "fishing"
    REPAIRS = "repairs"
    ANCHORING = "anchoring"
    DOCKING = "docking"


@dataclass
class ResponsibilityAssignment:
    """Assignment of responsibility area to crew member."""
    area: ResponsibilityArea
    primary_crew_id: str
    backup_crew_id: Optional[str] = None
    notes: str = ""


class TaskManager:
    """Manages all task assignments and tracking."""

    def __init__(self, data_path: Optional[Path] = None):
        """
        Initialize task manager.

        Args:
            data_path: Path to store task data
        """
        self.data_path = data_path or Path.home() / ".openhelm" / "crew"
        self.data_path.mkdir(parents=True, exist_ok=True)

        self._task_definitions: Dict[str, TaskDefinition] = {}
        self._task_instances: Dict[str, TaskInstance] = {}
        self._meal_plans: Dict[str, MealPlan] = {}
        self._cooking_rotation: CookingRotation = CookingRotation()
        self._responsibilities: Dict[ResponsibilityArea, ResponsibilityAssignment] = {}
        self._assignment_history: Dict[str, List[str]] = {}  # task_def_id -> [crew_ids]

        self._load_data()
        self._initialize_default_tasks()

    def _load_data(self):
        """Load task data from storage."""
        # Implementation would load from JSON files
        pass

    def _save_data(self):
        """Save task data to storage."""
        # Implementation would save to JSON files
        pass

    def _initialize_default_tasks(self):
        """Initialize default task definitions if not already present."""
        for task_def in DEFAULT_DAILY_CHORES + DEFAULT_WEEKLY_CHORES:
            if task_def.id not in self._task_definitions:
                self._task_definitions[task_def.id] = task_def

    def add_task_definition(self, task_def: TaskDefinition) -> str:
        """Add a new task definition."""
        self._task_definitions[task_def.id] = task_def
        self._save_data()
        return task_def.id

    def remove_task_definition(self, task_def_id: str) -> bool:
        """Remove a task definition."""
        if task_def_id in self._task_definitions:
            del self._task_definitions[task_def_id]
            self._save_data()
            return True
        return False

    def get_task_definitions(
        self,
        category: Optional[TaskCategory] = None,
        active_only: bool = True
    ) -> List[TaskDefinition]:
        """Get task definitions, optionally filtered."""
        defs = list(self._task_definitions.values())
        if active_only:
            defs = [d for d in defs if d.is_active]
        if category:
            defs = [d for d in defs if d.category == category]
        return defs

    def generate_daily_tasks(
        self,
        target_date: date,
        crew_ids: List[str]
    ) -> List[TaskInstance]:
        """
        Generate task instances for a day based on definitions.

        Args:
            target_date: Date to generate tasks for
            crew_ids: Available crew members

        Returns:
            List of generated task instances
        """
        generated = []

        for task_def in self._task_definitions.values():
            if not task_def.is_active:
                continue

            # Check if task should occur on this day
            should_generate = False
            if task_def.recurrence == RecurrencePattern.DAILY:
                should_generate = True
            elif task_def.recurrence == RecurrencePattern.EVERY_OTHER_DAY:
                # Simple odd/even day check
                should_generate = target_date.toordinal() % 2 == 0
            elif task_def.recurrence == RecurrencePattern.WEEKLY:
                # Generate on Sundays by default
                should_generate = target_date.weekday() == 6

            if not should_generate:
                continue

            # Determine assignment
            assigned_crew = self._get_next_assignment(task_def, crew_ids)

            instance = TaskInstance(
                definition_id=task_def.id,
                name=task_def.name,
                description=task_def.description,
                category=task_def.category,
                priority=task_def.priority,
                assigned_to=[assigned_crew] if assigned_crew else [],
                due_date=target_date,
                due_time=task_def.preferred_time_start,
            )

            self._task_instances[instance.id] = instance
            generated.append(instance)

        self._save_data()
        return generated

    def _get_next_assignment(
        self,
        task_def: TaskDefinition,
        available_crew: List[str]
    ) -> Optional[str]:
        """Get the next crew member to assign a task to."""
        if not task_def.rotate_assignment:
            return None

        # Filter to eligible crew
        eligible = available_crew
        if task_def.eligible_crew_ids:
            eligible = [c for c in available_crew if c in task_def.eligible_crew_ids]

        if not eligible:
            return None

        # Get assignment history
        history = self._assignment_history.get(task_def.id, [])

        # Find crew member with fewest recent assignments
        assignment_counts: Dict[str, int] = {c: 0 for c in eligible}
        for crew_id in history[-10:]:  # Look at last 10 assignments
            if crew_id in assignment_counts:
                assignment_counts[crew_id] += 1

        # Pick the one with fewest assignments
        next_crew = min(assignment_counts.keys(), key=lambda c: assignment_counts[c])

        # Update history
        if task_def.id not in self._assignment_history:
            self._assignment_history[task_def.id] = []
        self._assignment_history[task_def.id].append(next_crew)

        return next_crew

    def create_task(
        self,
        name: str,
        description: str = "",
        category: TaskCategory = TaskCategory.OTHER,
        priority: TaskPriority = TaskPriority.NORMAL,
        assigned_to: Optional[List[str]] = None,
        due_date: Optional[date] = None,
        due_time: Optional[str] = None,
    ) -> TaskInstance:
        """Create a one-off task."""
        instance = TaskInstance(
            name=name,
            description=description,
            category=category,
            priority=priority,
            assigned_to=assigned_to or [],
            due_date=due_date or date.today(),
            due_time=due_time,
        )
        self._task_instances[instance.id] = instance
        self._save_data()
        return instance

    def get_tasks_for_date(
        self,
        target_date: date,
        include_completed: bool = False
    ) -> List[TaskInstance]:
        """Get all tasks for a specific date."""
        tasks = [
            t for t in self._task_instances.values()
            if t.due_date == target_date
        ]
        if not include_completed:
            tasks = [
                t for t in tasks
                if t.status not in (TaskStatus.COMPLETED, TaskStatus.SKIPPED)
            ]
        return sorted(tasks, key=lambda t: (t.priority.value * -1, t.due_time or "23:59"))

    def get_tasks_for_crew(
        self,
        crew_id: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        include_completed: bool = False
    ) -> List[TaskInstance]:
        """Get tasks assigned to a specific crew member."""
        tasks = [
            t for t in self._task_instances.values()
            if crew_id in t.assigned_to
        ]
        if start_date:
            tasks = [t for t in tasks if t.due_date >= start_date]
        if end_date:
            tasks = [t for t in tasks if t.due_date <= end_date]
        if not include_completed:
            tasks = [
                t for t in tasks
                if t.status not in (TaskStatus.COMPLETED, TaskStatus.SKIPPED)
            ]
        return sorted(tasks, key=lambda t: t.due_date)

    def get_overdue_tasks(self) -> List[TaskInstance]:
        """Get all overdue tasks."""
        return [t for t in self._task_instances.values() if t.is_overdue()]

    def complete_task(
        self,
        task_id: str,
        completed_by: str,
        notes: str = "",
        time_spent: Optional[int] = None,
        quality: Optional[int] = None
    ) -> bool:
        """Mark a task as completed."""
        task = self._task_instances.get(task_id)
        if task:
            task.complete(completed_by, notes, time_spent, quality)
            self._save_data()
            return True
        return False

    def start_task(self, task_id: str, crew_id: str) -> bool:
        """Mark a task as started."""
        task = self._task_instances.get(task_id)
        if task:
            task.start(crew_id)
            self._save_data()
            return True
        return False

    # Cooking schedule methods

    def set_cooking_rotation(self, crew_ids: List[str], meals_per_rotation: int = 1):
        """Set up the cooking rotation."""
        self._cooking_rotation = CookingRotation(
            crew_ids=crew_ids,
            meals_per_rotation=meals_per_rotation
        )
        self._save_data()

    def generate_meal_schedule(
        self,
        start_date: date,
        num_days: int,
        meals_per_day: List[str] = None
    ) -> List[MealPlan]:
        """
        Generate a meal schedule.

        Args:
            start_date: First day of schedule
            num_days: Number of days to schedule
            meals_per_day: List of meal types per day (default: breakfast, lunch, dinner)

        Returns:
            List of generated meal plans
        """
        if meals_per_day is None:
            meals_per_day = ["breakfast", "lunch", "dinner"]

        plans = []
        meal_count = 0

        for day_offset in range(num_days):
            current_date = start_date + timedelta(days=day_offset)

            for meal_type in meals_per_day:
                chef_id = self._cooking_rotation.get_next_chef()

                plan = MealPlan(
                    meal_date=current_date,
                    meal_type=meal_type,
                    chef_id=chef_id,
                )
                self._meal_plans[plan.id] = plan
                plans.append(plan)

                meal_count += 1
                if meal_count >= self._cooking_rotation.meals_per_rotation:
                    self._cooking_rotation.advance_rotation()
                    meal_count = 0

        self._save_data()
        return plans

    def get_meals_for_date(self, target_date: date) -> List[MealPlan]:
        """Get all meals planned for a specific date."""
        return [
            m for m in self._meal_plans.values()
            if m.meal_date == target_date
        ]

    def get_chef_schedule(self, crew_id: str) -> List[MealPlan]:
        """Get all meals assigned to a specific crew member."""
        return sorted(
            [m for m in self._meal_plans.values() if m.chef_id == crew_id],
            key=lambda m: m.meal_date
        )

    def update_meal_plan(
        self,
        meal_id: str,
        menu: Optional[str] = None,
        recipe_notes: Optional[str] = None,
        prep_time: Optional[int] = None,
        dietary_notes: Optional[str] = None
    ) -> bool:
        """Update a meal plan."""
        meal = self._meal_plans.get(meal_id)
        if meal:
            if menu is not None:
                meal.menu = menu
            if recipe_notes is not None:
                meal.recipe_notes = recipe_notes
            if prep_time is not None:
                meal.prep_time_minutes = prep_time
            if dietary_notes is not None:
                meal.dietary_notes = dietary_notes
            self._save_data()
            return True
        return False

    # Responsibility matrix methods

    def assign_responsibility(
        self,
        area: ResponsibilityArea,
        primary_crew_id: str,
        backup_crew_id: Optional[str] = None,
        notes: str = ""
    ):
        """Assign a responsibility area to crew members."""
        self._responsibilities[area] = ResponsibilityAssignment(
            area=area,
            primary_crew_id=primary_crew_id,
            backup_crew_id=backup_crew_id,
            notes=notes
        )
        self._save_data()

    def get_responsibility(self, area: ResponsibilityArea) -> Optional[ResponsibilityAssignment]:
        """Get the crew member responsible for an area."""
        return self._responsibilities.get(area)

    def get_responsibilities_for_crew(self, crew_id: str) -> List[ResponsibilityAssignment]:
        """Get all responsibilities for a crew member."""
        return [
            r for r in self._responsibilities.values()
            if r.primary_crew_id == crew_id or r.backup_crew_id == crew_id
        ]

    def get_responsibility_matrix(self) -> Dict[str, Dict[str, str]]:
        """Get the full responsibility matrix."""
        matrix: Dict[str, Dict[str, str]] = {}
        for area, assignment in self._responsibilities.items():
            matrix[area.value] = {
                "primary": assignment.primary_crew_id,
                "backup": assignment.backup_crew_id or "",
                "notes": assignment.notes,
            }
        return matrix

    # Statistics and reporting

    def get_task_statistics(
        self,
        start_date: date,
        end_date: date,
        crew_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get task completion statistics."""
        tasks = [
            t for t in self._task_instances.values()
            if start_date <= t.due_date <= end_date
        ]
        if crew_id:
            tasks = [t for t in tasks if crew_id in t.assigned_to]

        completed = [t for t in tasks if t.status == TaskStatus.COMPLETED]
        skipped = [t for t in tasks if t.status == TaskStatus.SKIPPED]
        overdue = [t for t in tasks if t.is_overdue()]

        total_time = sum(t.time_spent_minutes or 0 for t in completed)
        avg_quality = (
            sum(t.quality_rating or 0 for t in completed if t.quality_rating)
            / len([t for t in completed if t.quality_rating])
            if any(t.quality_rating for t in completed)
            else 0
        )

        return {
            "total_tasks": len(tasks),
            "completed": len(completed),
            "skipped": len(skipped),
            "overdue": len(overdue),
            "completion_rate": len(completed) / len(tasks) * 100 if tasks else 0,
            "total_time_minutes": total_time,
            "average_quality": avg_quality,
            "by_category": {
                cat.value: len([t for t in tasks if t.category == cat])
                for cat in TaskCategory
            },
        }

    def to_dict(self) -> Dict[str, Any]:
        """Convert task manager state to dictionary."""
        return {
            "tasks": [
                {
                    "id": t.id,
                    "name": t.name,
                    "category": t.category.value,
                    "priority": t.priority.value,
                    "status": t.status.value,
                    "assigned_to": t.assigned_to,
                    "due_date": t.due_date.isoformat(),
                    "is_overdue": t.is_overdue(),
                }
                for t in self._task_instances.values()
            ],
            "meals": [
                {
                    "id": m.id,
                    "date": m.meal_date.isoformat(),
                    "meal_type": m.meal_type,
                    "chef_id": m.chef_id,
                    "menu": m.menu,
                    "is_completed": m.is_completed,
                }
                for m in self._meal_plans.values()
            ],
            "responsibilities": self.get_responsibility_matrix(),
        }
