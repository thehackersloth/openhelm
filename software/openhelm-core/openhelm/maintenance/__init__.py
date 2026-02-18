"""
OpenHelm Maintenance Scheduler.

Automatic maintenance scheduling based on:
- Engine hours
- Calendar time
- Usage patterns
- Seasonal requirements

The system auto-generates tasks when maintenance is due,
requiring minimal user input.
"""

from openhelm.maintenance.scheduler import (
    MaintenanceScheduler,
    MaintenanceItem,
    MaintenanceLog,
    MaintenanceStatus,
    TriggerType,
)
from openhelm.maintenance.templates import (
    MaintenanceTemplate,
    get_engine_templates,
    get_rigging_templates,
    get_safety_templates,
    get_electrical_templates,
    get_plumbing_templates,
    get_hull_templates,
    get_all_templates,
    get_templates_for_engine,
)

__all__ = [
    "MaintenanceScheduler",
    "MaintenanceItem",
    "MaintenanceLog",
    "MaintenanceStatus",
    "TriggerType",
    "MaintenanceTemplate",
    "get_engine_templates",
    "get_rigging_templates",
    "get_safety_templates",
    "get_electrical_templates",
    "get_plumbing_templates",
    "get_hull_templates",
    "get_all_templates",
    "get_templates_for_engine",
]
