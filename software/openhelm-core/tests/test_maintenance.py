"""
Tests for OpenHelm maintenance scheduler.

These tests cover the auto-generation maintenance system including:
- Maintenance item creation and status tracking
- Template-based auto-population
- Engine hours and calendar-based scheduling
- Completion tracking and history
"""

import time
import pytest
from unittest.mock import MagicMock, patch
from pathlib import Path
import tempfile
import json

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
    get_all_templates,
    get_templates_for_engine,
)


class TestTriggerType:
    """Tests for TriggerType enum."""

    def test_hours_trigger(self):
        """Test hours trigger type."""
        assert TriggerType.HOURS.value == "hours"

    def test_days_trigger(self):
        """Test days trigger type."""
        assert TriggerType.DAYS.value == "days"

    def test_months_trigger(self):
        """Test months trigger type."""
        assert TriggerType.MONTHS.value == "months"


class TestMaintenanceStatus:
    """Tests for MaintenanceStatus enum."""

    def test_status_values(self):
        """Test all status values."""
        assert MaintenanceStatus.OK.value == "ok"
        assert MaintenanceStatus.DUE_SOON.value == "due_soon"
        assert MaintenanceStatus.OVERDUE.value == "overdue"
        assert MaintenanceStatus.COMPLETED.value == "completed"


class TestMaintenanceItem:
    """Tests for MaintenanceItem class."""

    def test_item_creation(self):
        """Test creating a maintenance item."""
        item = MaintenanceItem(
            id="oil_change",
            name="Engine Oil Change",
            description="Change engine oil and filter",
            category="engine",
            trigger_type=TriggerType.HOURS,
            interval=100,
        )

        assert item.id == "oil_change"
        assert item.name == "Engine Oil Change"
        assert item.trigger_type == TriggerType.HOURS
        assert item.interval == 100

    def test_item_from_template(self):
        """Test creating item from template."""
        template = MaintenanceTemplate(
            id="test_template",
            name="Test Maintenance",
            description="Test description",
            category="test",
            trigger_type=TriggerType.DAYS,
            interval=30,
            parts=["Part A", "Part B"],
        )

        item = MaintenanceItem.from_template(template)

        assert item.id == "test_template"
        assert item.name == "Test Maintenance"
        assert item.trigger_type == TriggerType.DAYS
        assert item.interval == 30
        assert item.parts == ["Part A", "Part B"]

    def test_status_ok_hours(self):
        """Test OK status for hours-based item."""
        item = MaintenanceItem(
            id="oil",
            name="Oil Change",
            description="",
            category="engine",
            trigger_type=TriggerType.HOURS,
            interval=100,
            last_completed_hours=500,
        )

        # At 550 hours, 50 remaining, should be OK
        status = item.get_status(current_hours=550)
        assert status == MaintenanceStatus.OK

    def test_status_due_soon_hours(self):
        """Test due soon status for hours-based item."""
        item = MaintenanceItem(
            id="oil",
            name="Oil Change",
            description="",
            category="engine",
            trigger_type=TriggerType.HOURS,
            interval=100,
            warning_threshold=0.1,  # 10 hours warning
            last_completed_hours=500,
        )

        # At 595 hours, only 5 remaining (within 10% threshold)
        status = item.get_status(current_hours=595)
        assert status == MaintenanceStatus.DUE_SOON

    def test_status_overdue_hours(self):
        """Test overdue status for hours-based item."""
        item = MaintenanceItem(
            id="oil",
            name="Oil Change",
            description="",
            category="engine",
            trigger_type=TriggerType.HOURS,
            interval=100,
            last_completed_hours=500,
        )

        # At 610 hours, 10 hours overdue
        status = item.get_status(current_hours=610)
        assert status == MaintenanceStatus.OVERDUE

    def test_status_never_done(self):
        """Test status when item has never been completed."""
        item = MaintenanceItem(
            id="oil",
            name="Oil Change",
            description="",
            category="engine",
            trigger_type=TriggerType.HOURS,
            interval=100,
        )

        # Never completed, should be due soon
        status = item.get_status(current_hours=0)
        assert status == MaintenanceStatus.DUE_SOON

    def test_status_days_based(self):
        """Test status calculation for days-based items."""
        now = time.time()
        item = MaintenanceItem(
            id="battery_check",
            name="Battery Check",
            description="",
            category="electrical",
            trigger_type=TriggerType.DAYS,
            interval=30,
            last_completed_at=now - (20 * 86400),  # 20 days ago
        )

        # 10 days remaining, should be OK
        status = item.get_status(current_hours=0, current_time=now)
        assert status == MaintenanceStatus.OK

    def test_status_days_overdue(self):
        """Test overdue status for days-based items."""
        now = time.time()
        item = MaintenanceItem(
            id="battery_check",
            name="Battery Check",
            description="",
            category="electrical",
            trigger_type=TriggerType.DAYS,
            interval=30,
            last_completed_at=now - (35 * 86400),  # 35 days ago
        )

        status = item.get_status(current_hours=0, current_time=now)
        assert status == MaintenanceStatus.OVERDUE

    def test_remaining_hours(self):
        """Test remaining calculation for hours."""
        item = MaintenanceItem(
            id="oil",
            name="Oil Change",
            description="",
            category="engine",
            trigger_type=TriggerType.HOURS,
            interval=100,
            last_completed_hours=500,
        )

        remaining = item.get_remaining(current_hours=550)
        assert remaining == 50

    def test_remaining_days(self):
        """Test remaining calculation for days."""
        now = time.time()
        item = MaintenanceItem(
            id="check",
            name="Check",
            description="",
            category="test",
            trigger_type=TriggerType.DAYS,
            interval=30,
            last_completed_at=now - (10 * 86400),  # 10 days ago
        )

        remaining = item.get_remaining(current_hours=0, current_time=now)
        assert 19 <= remaining <= 21  # ~20 days remaining

    def test_remaining_never_done(self):
        """Test remaining when never completed."""
        item = MaintenanceItem(
            id="oil",
            name="Oil Change",
            description="",
            category="engine",
            trigger_type=TriggerType.HOURS,
            interval=100,
        )

        remaining = item.get_remaining(current_hours=100)
        assert remaining is None

    def test_mark_completed(self):
        """Test marking item as completed."""
        item = MaintenanceItem(
            id="oil",
            name="Oil Change",
            description="",
            category="engine",
            trigger_type=TriggerType.HOURS,
            interval=100,
        )

        log = item.mark_completed(
            engine_hours=500,
            notes="Used Mobil 1",
            cost=45.99,
        )

        assert item.last_completed_hours == 500
        assert item.last_completed_at is not None
        assert log.item_id == "oil"
        assert log.engine_hours == 500
        assert log.notes == "Used Mobil 1"
        assert log.cost == 45.99

    def test_to_dict(self):
        """Test serialization to dictionary."""
        item = MaintenanceItem(
            id="oil",
            name="Oil Change",
            description="Change oil",
            category="engine",
            trigger_type=TriggerType.HOURS,
            interval=100,
            parts=["Oil", "Filter"],
        )

        data = item.to_dict()

        assert data["id"] == "oil"
        assert data["name"] == "Oil Change"
        assert data["trigger_type"] == "hours"
        assert data["interval"] == 100
        assert data["parts"] == ["Oil", "Filter"]

    def test_from_dict(self):
        """Test deserialization from dictionary."""
        data = {
            "id": "oil",
            "name": "Oil Change",
            "description": "Change oil",
            "category": "engine",
            "trigger_type": "hours",
            "interval": 100,
            "parts": ["Oil", "Filter"],
        }

        item = MaintenanceItem.from_dict(data)

        assert item.id == "oil"
        assert item.name == "Oil Change"
        assert item.trigger_type == TriggerType.HOURS
        assert item.interval == 100

    def test_next_due_date_days(self):
        """Test next due date calculation for days-based items."""
        now = time.time()
        item = MaintenanceItem(
            id="check",
            name="Check",
            description="",
            category="test",
            trigger_type=TriggerType.DAYS,
            interval=30,
            last_completed_at=now,
        )

        due_date = item.get_next_due_date()
        assert due_date is not None
        # Should be about 30 days from now
        days_until = (due_date.timestamp() - now) / 86400
        assert 29 <= days_until <= 31


class TestMaintenanceLog:
    """Tests for MaintenanceLog class."""

    def test_log_creation(self):
        """Test creating a maintenance log."""
        log = MaintenanceLog(
            item_id="oil_change",
            completed_at=1705329600.0,
            engine_hours=500.5,
            notes="Replaced with synthetic",
            cost=75.00,
            parts_used=["Mobil 1 5W-30", "OEM Filter"],
        )

        assert log.item_id == "oil_change"
        assert log.completed_at == 1705329600.0
        assert log.engine_hours == 500.5
        assert log.notes == "Replaced with synthetic"
        assert log.cost == 75.00
        assert len(log.parts_used) == 2


class TestMaintenanceScheduler:
    """Tests for MaintenanceScheduler class."""

    @pytest.fixture
    def temp_dir(self):
        """Create temporary directory for scheduler data."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield Path(tmpdir)

    def test_scheduler_creation(self, temp_dir):
        """Test creating a scheduler."""
        scheduler = MaintenanceScheduler(data_path=temp_dir)
        assert scheduler is not None
        assert len(scheduler.items) == 0

    def test_add_item(self, temp_dir):
        """Test adding maintenance items."""
        scheduler = MaintenanceScheduler(data_path=temp_dir)

        item = MaintenanceItem(
            id="oil",
            name="Oil Change",
            description="",
            category="engine",
            trigger_type=TriggerType.HOURS,
            interval=100,
        )

        scheduler.add_item(item)
        assert "oil" in scheduler.items

    def test_remove_item(self, temp_dir):
        """Test removing maintenance items."""
        scheduler = MaintenanceScheduler(data_path=temp_dir)

        item = MaintenanceItem(
            id="oil",
            name="Oil Change",
            description="",
            category="engine",
            trigger_type=TriggerType.HOURS,
            interval=100,
        )

        scheduler.add_item(item)
        scheduler.remove_item("oil")
        assert "oil" not in scheduler.items

    def test_auto_populate(self, temp_dir):
        """Test auto-populating from templates."""
        scheduler = MaintenanceScheduler(data_path=temp_dir)
        scheduler.auto_populate(engine_type="lehman", boat_type="sailboat")

        # Should have many items
        assert len(scheduler.items) > 50

        # Check for engine items
        assert any("oil" in item_id.lower() for item_id in scheduler.items)

        # Check for rigging items (sailboat)
        assert any("rigging" in item_id.lower() for item_id in scheduler.items)

    def test_auto_populate_powerboat(self, temp_dir):
        """Test auto-populating for powerboat (no rigging)."""
        scheduler = MaintenanceScheduler(data_path=temp_dir)
        scheduler.auto_populate(boat_type="powerboat")

        # Should not have rigging or sail items
        assert not any("rigging" in item_id.lower() for item_id in scheduler.items)
        assert not any("sail" in item_id.lower() for item_id in scheduler.items)

    def test_get_due_items(self, temp_dir):
        """Test getting due items."""
        scheduler = MaintenanceScheduler(data_path=temp_dir)
        scheduler.engine_hours = 500

        # Add item that's due
        item = MaintenanceItem(
            id="oil",
            name="Oil Change",
            description="",
            category="engine",
            trigger_type=TriggerType.HOURS,
            interval=100,
            last_completed_hours=395,  # Due at 495, currently 500 = overdue
        )
        scheduler.add_item(item)

        due = scheduler.get_due_items()
        assert len(due) == 1
        assert due[0].id == "oil"

    def test_get_overdue_items(self, temp_dir):
        """Test getting only overdue items."""
        scheduler = MaintenanceScheduler(data_path=temp_dir)
        scheduler.engine_hours = 500

        # Add overdue item
        overdue = MaintenanceItem(
            id="oil",
            name="Oil Change",
            description="",
            category="engine",
            trigger_type=TriggerType.HOURS,
            interval=100,
            last_completed_hours=390,
        )
        scheduler.add_item(overdue)

        # Add due soon item
        due_soon = MaintenanceItem(
            id="filter",
            name="Filter",
            description="",
            category="engine",
            trigger_type=TriggerType.HOURS,
            interval=100,
            warning_threshold=0.1,
            last_completed_hours=405,  # Due at 505, 5 hours remaining = due soon
        )
        scheduler.add_item(due_soon)

        overdue_items = scheduler.get_overdue_items()
        assert len(overdue_items) == 1
        assert overdue_items[0].id == "oil"

    def test_get_items_by_category(self, temp_dir):
        """Test filtering items by category."""
        scheduler = MaintenanceScheduler(data_path=temp_dir)

        scheduler.add_item(MaintenanceItem(
            id="oil", name="Oil", description="", category="engine",
            trigger_type=TriggerType.HOURS, interval=100,
        ))
        scheduler.add_item(MaintenanceItem(
            id="rigging", name="Rigging", description="", category="rigging",
            trigger_type=TriggerType.MONTHS, interval=6,
        ))

        engine_items = scheduler.get_items_by_category("engine")
        assert len(engine_items) == 1
        assert engine_items[0].id == "oil"

    def test_complete_item(self, temp_dir):
        """Test completing a maintenance item."""
        scheduler = MaintenanceScheduler(data_path=temp_dir)
        scheduler.engine_hours = 500

        item = MaintenanceItem(
            id="oil",
            name="Oil Change",
            description="",
            category="engine",
            trigger_type=TriggerType.HOURS,
            interval=100,
        )
        scheduler.add_item(item)

        log = scheduler.complete_item(
            "oil",
            notes="Used synthetic",
            cost=50.00,
        )

        assert log is not None
        assert log.engine_hours == 500
        assert scheduler.items["oil"].last_completed_hours == 500
        assert len(scheduler.logs) == 1

    def test_get_logs(self, temp_dir):
        """Test getting maintenance logs."""
        scheduler = MaintenanceScheduler(data_path=temp_dir)
        scheduler.engine_hours = 500

        item = MaintenanceItem(
            id="oil",
            name="Oil Change",
            description="",
            category="engine",
            trigger_type=TriggerType.HOURS,
            interval=100,
        )
        scheduler.add_item(item)
        scheduler.complete_item("oil", notes="First change")

        scheduler.engine_hours = 600
        scheduler.complete_item("oil", notes="Second change")

        logs = scheduler.get_logs("oil")
        assert len(logs) == 2

    def test_status_summary(self, temp_dir):
        """Test getting status summary."""
        scheduler = MaintenanceScheduler(data_path=temp_dir)
        scheduler.engine_hours = 500

        # Add items in different states
        scheduler.add_item(MaintenanceItem(
            id="ok", name="OK Item", description="", category="engine",
            trigger_type=TriggerType.HOURS, interval=100,
            last_completed_hours=450,  # 50 remaining = ok
        ))
        scheduler.add_item(MaintenanceItem(
            id="due", name="Due Item", description="", category="engine",
            trigger_type=TriggerType.HOURS, interval=100,
            warning_threshold=0.1,
            last_completed_hours=405,  # 5 remaining = due soon
        ))
        scheduler.add_item(MaintenanceItem(
            id="overdue", name="Overdue Item", description="", category="safety",
            trigger_type=TriggerType.HOURS, interval=100,
            last_completed_hours=390,  # -10 = overdue
        ))

        summary = scheduler.get_status_summary()

        assert summary["total"] == 3
        assert summary["ok"] == 1
        assert summary["due_soon"] == 1
        assert summary["overdue"] == 1
        assert summary["engine_hours"] == 500
        assert "engine" in summary["by_category"]
        assert "safety" in summary["by_category"]

    def test_persistence(self, temp_dir):
        """Test saving and loading scheduler state."""
        scheduler1 = MaintenanceScheduler(data_path=temp_dir)
        scheduler1.engine_hours = 500

        item = MaintenanceItem(
            id="oil",
            name="Oil Change",
            description="",
            category="engine",
            trigger_type=TriggerType.HOURS,
            interval=100,
        )
        scheduler1.add_item(item)
        scheduler1.complete_item("oil", notes="Test")

        # Create new scheduler from same path
        scheduler2 = MaintenanceScheduler(data_path=temp_dir)

        assert scheduler2.engine_hours == 500
        assert "oil" in scheduler2.items
        assert len(scheduler2.logs) == 1

    def test_total_cost(self, temp_dir):
        """Test calculating total maintenance cost."""
        scheduler = MaintenanceScheduler(data_path=temp_dir)
        scheduler.engine_hours = 500

        item = MaintenanceItem(
            id="oil",
            name="Oil",
            description="",
            category="engine",
            trigger_type=TriggerType.HOURS,
            interval=100,
        )
        scheduler.add_item(item)

        scheduler.complete_item("oil", cost=50.00)
        scheduler.engine_hours = 600
        scheduler.complete_item("oil", cost=55.00)

        total = scheduler.get_total_cost(days=365)
        assert total == 105.00

    def test_export_schedule(self, temp_dir):
        """Test exporting schedule data."""
        scheduler = MaintenanceScheduler(data_path=temp_dir)
        scheduler.engine_hours = 500

        scheduler.add_item(MaintenanceItem(
            id="oil",
            name="Oil Change",
            description="Change oil",
            category="engine",
            trigger_type=TriggerType.HOURS,
            interval=100,
            last_completed_hours=450,
        ))

        export = scheduler.export_schedule()

        assert "engine_hours" in export
        assert export["engine_hours"] == 500
        assert "items" in export
        assert len(export["items"]) == 1
        assert export["items"][0]["status"] == "ok"
        assert "summary" in export


class TestMaintenanceTemplates:
    """Tests for maintenance templates."""

    def test_get_engine_templates(self):
        """Test getting engine templates."""
        templates = get_engine_templates()

        assert len(templates) > 10
        assert any(t.id == "engine_oil_change" for t in templates)
        assert any(t.id == "raw_water_impeller" for t in templates)

    def test_get_engine_templates_lehman(self):
        """Test getting Lehman-specific templates."""
        templates = get_engine_templates(engine_type="lehman")

        # Should have Lehman-specific items
        assert any("lehman" in t.id.lower() for t in templates)

    def test_get_engine_templates_yanmar(self):
        """Test getting Yanmar-specific templates."""
        templates = get_engine_templates(engine_type="yanmar")

        # Should have Yanmar-specific items
        assert any("yanmar" in t.id.lower() for t in templates)

    def test_get_rigging_templates(self):
        """Test getting rigging templates."""
        templates = get_rigging_templates()

        assert len(templates) > 5
        assert any(t.id == "standing_rigging_inspection" for t in templates)
        assert any(t.id == "winch_service" for t in templates)

    def test_get_safety_templates(self):
        """Test getting safety templates."""
        templates = get_safety_templates()

        assert len(templates) > 10
        assert any(t.id == "liferaft_service" for t in templates)
        assert any(t.id == "epirb_battery" for t in templates)
        assert any(t.id == "fire_extinguisher_inspection" for t in templates)

    def test_get_all_templates_sailboat(self):
        """Test getting all templates for sailboat."""
        templates = get_all_templates(boat_type="sailboat")

        # Should have rigging and sails
        assert any(t.category == "rigging" for t in templates)
        assert any(t.category == "sails" for t in templates)

        # And common categories
        assert any(t.category == "engine" for t in templates)
        assert any(t.category == "safety" for t in templates)
        assert any(t.category == "electrical" for t in templates)

    def test_get_all_templates_powerboat(self):
        """Test getting all templates for powerboat."""
        templates = get_all_templates(boat_type="powerboat")

        # Should NOT have rigging or sails
        assert not any(t.category == "rigging" for t in templates)
        assert not any(t.category == "sails" for t in templates)

        # But should have common categories
        assert any(t.category == "engine" for t in templates)
        assert any(t.category == "safety" for t in templates)

    def test_template_has_required_fields(self):
        """Test that all templates have required fields."""
        templates = get_all_templates()

        for template in templates:
            assert template.id
            assert template.name
            assert template.description
            assert template.category
            assert template.trigger_type in TriggerType
            assert template.interval > 0

    def test_template_intervals_reasonable(self):
        """Test that template intervals are reasonable."""
        templates = get_all_templates()

        for template in templates:
            if template.trigger_type == TriggerType.HOURS:
                # Hours should be between 1 and 5000
                assert 1 <= template.interval <= 5000
            elif template.trigger_type == TriggerType.DAYS:
                # Days should be between 1 and 365
                assert 1 <= template.interval <= 365
            elif template.trigger_type == TriggerType.MONTHS:
                # Months should be between 1 and 120 (10 years)
                assert 1 <= template.interval <= 120

    def test_get_templates_for_engine(self):
        """Test getting templates for specific engine."""
        lehman = get_templates_for_engine("Ford Lehman 120")
        assert any("lehman" in t.id.lower() for t in lehman)

        yanmar = get_templates_for_engine("Yanmar 3GM")
        assert any("yanmar" in t.id.lower() for t in yanmar)

        generic = get_templates_for_engine("Generic Diesel")
        assert not any("lehman" in t.id.lower() for t in generic)
        assert not any("yanmar" in t.id.lower() for t in generic)


class TestMaintenanceCallbacks:
    """Tests for maintenance notification callbacks."""

    def test_due_callback(self, tmp_path):
        """Test callback when items become due."""
        callback_items = []

        def on_due(item):
            callback_items.append(item)

        scheduler = MaintenanceScheduler(
            data_path=tmp_path,
            on_due_callback=on_due,
        )
        scheduler.engine_hours = 500

        # Add overdue item
        scheduler.add_item(MaintenanceItem(
            id="oil",
            name="Oil",
            description="",
            category="engine",
            trigger_type=TriggerType.HOURS,
            interval=100,
            last_completed_hours=390,
        ))

        scheduler.check_and_notify()

        assert len(callback_items) == 1
        assert callback_items[0].id == "oil"


class TestMaintenanceIntegration:
    """Integration tests for maintenance system."""

    def test_full_workflow(self, tmp_path):
        """Test complete maintenance workflow."""
        # 1. Create scheduler
        scheduler = MaintenanceScheduler(data_path=tmp_path)

        # 2. Auto-populate for sailboat with Yanmar
        scheduler.auto_populate(
            engine_type="yanmar",
            boat_type="sailboat",
        )
        initial_count = len(scheduler.items)
        assert initial_count > 50

        # 3. Set engine hours
        scheduler.engine_hours = 1234.5

        # 4. Get status summary
        summary = scheduler.get_status_summary()
        assert summary["total"] == initial_count
        assert summary["never_done"] == initial_count  # All never done

        # 5. Complete an oil change
        log = scheduler.complete_item(
            "engine_oil_change",
            notes="Used Rotella T6",
            cost=89.99,
        )
        assert log is not None

        # 6. Verify status updated
        item = scheduler.get_item("engine_oil_change")
        assert item.last_completed_hours == 1234.5

        # 7. Export and verify
        export = scheduler.export_schedule()
        assert export["engine_hours"] == 1234.5

        # 8. Persistence works
        scheduler2 = MaintenanceScheduler(data_path=tmp_path)
        assert scheduler2.engine_hours == 1234.5
        assert len(scheduler2.items) == initial_count
