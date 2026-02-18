"""
Maintenance Tracker for OpenHelm.

Equipment database, service intervals, maintenance history,
parts inventory, and how-to guides management.
"""

import json
import logging
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timedelta, date
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from enum import Enum

logger = logging.getLogger(__name__)


class EquipmentCategory(str, Enum):
    """Equipment categories."""
    ENGINE = "engine"
    RIGGING = "rigging"
    ELECTRONICS = "electronics"
    SAFETY = "safety"
    PLUMBING = "plumbing"
    ELECTRICAL = "electrical"
    HULL = "hull"
    SAILS = "sails"
    OTHER = "other"


class EquipmentStatus(str, Enum):
    """Equipment status."""
    ACTIVE = "active"
    REPLACED = "replaced"
    REMOVED = "removed"
    FAILED = "failed"


class WorkType(str, Enum):
    """Maintenance work types."""
    SCHEDULED = "scheduled"
    REPAIR = "repair"
    INSPECTION = "inspection"
    UPGRADE = "upgrade"
    REPLACEMENT = "replacement"


class MaintenanceStatus(str, Enum):
    """Maintenance record status."""
    COMPLETED = "completed"
    IN_PROGRESS = "in_progress"
    DEFERRED = "deferred"


class Priority(str, Enum):
    """Task priority levels."""
    CRITICAL = "critical"
    HIGH = "high"
    NORMAL = "normal"
    LOW = "low"


class DocType(str, Enum):
    """Documentation types."""
    MANUAL = "manual"
    HOWTO = "howto"
    VIDEO = "video"
    ARTICLE = "article"
    CHECKLIST = "checklist"


@dataclass
class Equipment:
    """Equipment item."""
    id: Optional[int] = None
    name: str = ""
    category: EquipmentCategory = EquipmentCategory.OTHER
    subcategory: Optional[str] = None

    # Details
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    serial_number: Optional[str] = None
    part_number: Optional[str] = None

    # Installation
    install_date: Optional[date] = None
    install_hours: Optional[float] = None
    purchase_date: Optional[date] = None
    purchase_price: Optional[float] = None
    currency: str = "USD"
    warranty_expires: Optional[date] = None

    # Location
    location: Optional[str] = None

    # Documentation
    manual_url: Optional[str] = None
    manual_file_path: Optional[str] = None
    notes: Optional[str] = None

    # Status
    status: EquipmentStatus = EquipmentStatus.ACTIVE
    replaced_by_id: Optional[int] = None

    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@dataclass
class ServiceInterval:
    """Service interval definition."""
    id: Optional[int] = None
    equipment_id: Optional[int] = None

    task_name: str = ""
    description: Optional[str] = None

    # Intervals
    interval_hours: Optional[float] = None
    interval_days: Optional[int] = None
    interval_miles: Optional[float] = None

    priority: Priority = Priority.NORMAL

    # Last service
    last_service_date: Optional[datetime] = None
    last_service_hours: Optional[float] = None
    last_service_miles: Optional[float] = None

    is_active: bool = True

    # Parts and time
    parts_required: List[str] = field(default_factory=list)
    estimated_time_minutes: Optional[int] = None
    estimated_cost: Optional[float] = None
    currency: str = "USD"

    # How-to
    procedure: Optional[str] = None
    how_to_url: Optional[str] = None

    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@dataclass
class MaintenanceRecord:
    """Maintenance history record."""
    id: Optional[int] = None
    equipment_id: Optional[int] = None
    service_interval_id: Optional[int] = None

    timestamp: datetime = field(default_factory=datetime.utcnow)
    task_name: str = ""
    description: Optional[str] = None

    work_type: WorkType = WorkType.SCHEDULED
    status: MaintenanceStatus = MaintenanceStatus.COMPLETED

    # Tracking
    engine_hours: Optional[float] = None
    odometer_miles: Optional[float] = None

    # Time and cost
    time_spent_minutes: Optional[int] = None
    labor_cost: Optional[float] = None
    parts_cost: Optional[float] = None
    total_cost: Optional[float] = None
    currency: str = "USD"

    # Parts
    parts_used: List[Dict[str, Any]] = field(default_factory=list)

    # Details
    performed_by: Optional[str] = None
    location: Optional[str] = None

    notes: Optional[str] = None
    photos: List[str] = field(default_factory=list)
    receipts: List[str] = field(default_factory=list)

    created_at: Optional[datetime] = None


@dataclass
class Part:
    """Parts inventory item."""
    id: Optional[int] = None
    name: str = ""
    part_number: Optional[str] = None
    manufacturer: Optional[str] = None

    category: Optional[str] = None
    equipment_id: Optional[int] = None

    quantity: int = 0
    minimum_quantity: int = 1
    unit: str = "piece"

    storage_location: Optional[str] = None
    bin_number: Optional[str] = None

    unit_cost: Optional[float] = None
    currency: str = "USD"

    supplier: Optional[str] = None
    supplier_part_number: Optional[str] = None
    reorder_url: Optional[str] = None

    notes: Optional[str] = None

    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@dataclass
class Documentation:
    """How-to guide or manual."""
    id: Optional[int] = None
    title: str = ""
    doc_type: DocType = DocType.MANUAL

    category: Optional[str] = None
    equipment_id: Optional[int] = None
    tags: List[str] = field(default_factory=list)

    content: Optional[str] = None
    file_path: Optional[str] = None
    url: Optional[str] = None

    author: Optional[str] = None
    source: Optional[str] = None
    created_date: Optional[date] = None

    notes: Optional[str] = None

    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@dataclass
class UpcomingMaintenance:
    """Upcoming maintenance alert."""
    interval_id: int
    task_name: str
    equipment_name: str
    category: str
    priority: Priority
    last_service_date: Optional[datetime]
    next_due_date: Optional[date]
    days_until_due: Optional[int]
    is_overdue: bool = False


class MaintenanceTracker:
    """
    Maintenance tracking system for vessel equipment.

    Manages equipment database, service intervals, maintenance history,
    parts inventory, and documentation.
    """

    def __init__(self, db_path: Union[str, Path]):
        """
        Initialize maintenance tracker.

        Args:
            db_path: Path to SQLite database
        """
        self.db_path = Path(db_path)
        self._ensure_database()
        self._current_engine_hours: Optional[float] = None
        self._current_odometer: Optional[float] = None

    def _ensure_database(self):
        """Ensure database and tables exist."""
        schema_path = Path(__file__).parent / "schema.sql"
        if schema_path.exists():
            with open(schema_path, 'r') as f:
                schema = f.read()
            with self._get_connection() as conn:
                conn.executescript(schema)

    def _get_connection(self) -> sqlite3.Connection:
        """Get database connection."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    # =========================================================================
    # Equipment Management
    # =========================================================================

    def add_equipment(self, equipment: Equipment) -> int:
        """
        Add new equipment to database.

        Args:
            equipment: Equipment to add

        Returns:
            ID of created equipment
        """
        with self._get_connection() as conn:
            cursor = conn.execute(
                """INSERT INTO equipment
                   (name, category, subcategory, manufacturer, model,
                    serial_number, part_number, install_date, install_hours,
                    purchase_date, purchase_price, currency, warranty_expires,
                    location, manual_url, manual_file_path, notes, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    equipment.name,
                    equipment.category.value if isinstance(equipment.category, EquipmentCategory) else equipment.category,
                    equipment.subcategory,
                    equipment.manufacturer,
                    equipment.model,
                    equipment.serial_number,
                    equipment.part_number,
                    equipment.install_date.isoformat() if equipment.install_date else None,
                    equipment.install_hours,
                    equipment.purchase_date.isoformat() if equipment.purchase_date else None,
                    equipment.purchase_price,
                    equipment.currency,
                    equipment.warranty_expires.isoformat() if equipment.warranty_expires else None,
                    equipment.location,
                    equipment.manual_url,
                    equipment.manual_file_path,
                    equipment.notes,
                    equipment.status.value if isinstance(equipment.status, EquipmentStatus) else equipment.status,
                )
            )
            equipment_id = cursor.lastrowid
            conn.commit()

        logger.info(f"Added equipment: {equipment.name} (ID: {equipment_id})")
        return equipment_id

    def get_equipment(self, equipment_id: int) -> Optional[Equipment]:
        """Get equipment by ID."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM equipment WHERE id = ?",
                (equipment_id,)
            ).fetchone()

        if not row:
            return None

        return self._row_to_equipment(dict(row))

    def get_all_equipment(
        self,
        category: Optional[EquipmentCategory] = None,
        status: Optional[EquipmentStatus] = None,
        search: Optional[str] = None
    ) -> List[Equipment]:
        """Get all equipment with optional filters."""
        query = "SELECT * FROM equipment WHERE 1=1"
        params = []

        if category:
            query += " AND category = ?"
            params.append(category.value)
        if status:
            query += " AND status = ?"
            params.append(status.value)
        if search:
            query += " AND (name LIKE ? OR manufacturer LIKE ? OR model LIKE ?)"
            search_param = f"%{search}%"
            params.extend([search_param, search_param, search_param])

        query += " ORDER BY category, name"

        with self._get_connection() as conn:
            rows = conn.execute(query, params).fetchall()

        return [self._row_to_equipment(dict(row)) for row in rows]

    def update_equipment(self, equipment_id: int, updates: Dict[str, Any]) -> bool:
        """Update equipment."""
        # Convert enums to values
        if 'category' in updates and isinstance(updates['category'], EquipmentCategory):
            updates['category'] = updates['category'].value
        if 'status' in updates and isinstance(updates['status'], EquipmentStatus):
            updates['status'] = updates['status'].value

        updates['updated_at'] = datetime.utcnow().isoformat()

        set_clause = ', '.join(f"{k} = ?" for k in updates.keys())
        values = list(updates.values()) + [equipment_id]

        with self._get_connection() as conn:
            conn.execute(
                f"UPDATE equipment SET {set_clause} WHERE id = ?",
                values
            )
            conn.commit()

        return True

    def delete_equipment(self, equipment_id: int) -> bool:
        """Delete equipment."""
        with self._get_connection() as conn:
            conn.execute("DELETE FROM equipment WHERE id = ?", (equipment_id,))
            conn.commit()

        return True

    def _row_to_equipment(self, row: Dict[str, Any]) -> Equipment:
        """Convert database row to Equipment."""
        return Equipment(
            id=row.get('id'),
            name=row.get('name', ''),
            category=EquipmentCategory(row['category']) if row.get('category') else EquipmentCategory.OTHER,
            subcategory=row.get('subcategory'),
            manufacturer=row.get('manufacturer'),
            model=row.get('model'),
            serial_number=row.get('serial_number'),
            part_number=row.get('part_number'),
            install_date=date.fromisoformat(row['install_date']) if row.get('install_date') else None,
            install_hours=row.get('install_hours'),
            purchase_date=date.fromisoformat(row['purchase_date']) if row.get('purchase_date') else None,
            purchase_price=row.get('purchase_price'),
            currency=row.get('currency', 'USD'),
            warranty_expires=date.fromisoformat(row['warranty_expires']) if row.get('warranty_expires') else None,
            location=row.get('location'),
            manual_url=row.get('manual_url'),
            manual_file_path=row.get('manual_file_path'),
            notes=row.get('notes'),
            status=EquipmentStatus(row['status']) if row.get('status') else EquipmentStatus.ACTIVE,
            replaced_by_id=row.get('replaced_by_id'),
            created_at=datetime.fromisoformat(row['created_at']) if row.get('created_at') else None,
            updated_at=datetime.fromisoformat(row['updated_at']) if row.get('updated_at') else None,
        )

    # =========================================================================
    # Service Intervals
    # =========================================================================

    def add_service_interval(self, interval: ServiceInterval) -> int:
        """Add a service interval."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """INSERT INTO service_intervals
                   (equipment_id, task_name, description, interval_hours,
                    interval_days, interval_miles, priority, last_service_date,
                    last_service_hours, last_service_miles, is_active,
                    parts_required, estimated_time_minutes, estimated_cost,
                    currency, procedure, how_to_url)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    interval.equipment_id,
                    interval.task_name,
                    interval.description,
                    interval.interval_hours,
                    interval.interval_days,
                    interval.interval_miles,
                    interval.priority.value if isinstance(interval.priority, Priority) else interval.priority,
                    interval.last_service_date.isoformat() if interval.last_service_date else None,
                    interval.last_service_hours,
                    interval.last_service_miles,
                    interval.is_active,
                    json.dumps(interval.parts_required) if interval.parts_required else None,
                    interval.estimated_time_minutes,
                    interval.estimated_cost,
                    interval.currency,
                    interval.procedure,
                    interval.how_to_url,
                )
            )
            interval_id = cursor.lastrowid
            conn.commit()

        logger.info(f"Added service interval: {interval.task_name} (ID: {interval_id})")
        return interval_id

    def get_service_interval(self, interval_id: int) -> Optional[ServiceInterval]:
        """Get service interval by ID."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM service_intervals WHERE id = ?",
                (interval_id,)
            ).fetchone()

        if not row:
            return None

        return self._row_to_service_interval(dict(row))

    def get_service_intervals(
        self,
        equipment_id: Optional[int] = None,
        active_only: bool = True
    ) -> List[ServiceInterval]:
        """Get service intervals with optional filters."""
        query = "SELECT * FROM service_intervals WHERE 1=1"
        params = []

        if equipment_id:
            query += " AND equipment_id = ?"
            params.append(equipment_id)
        if active_only:
            query += " AND is_active = 1"

        query += " ORDER BY priority DESC, task_name"

        with self._get_connection() as conn:
            rows = conn.execute(query, params).fetchall()

        return [self._row_to_service_interval(dict(row)) for row in rows]

    def update_service_interval(self, interval_id: int, updates: Dict[str, Any]) -> bool:
        """Update service interval."""
        if 'priority' in updates and isinstance(updates['priority'], Priority):
            updates['priority'] = updates['priority'].value
        if 'parts_required' in updates and isinstance(updates['parts_required'], list):
            updates['parts_required'] = json.dumps(updates['parts_required'])

        updates['updated_at'] = datetime.utcnow().isoformat()

        set_clause = ', '.join(f"{k} = ?" for k in updates.keys())
        values = list(updates.values()) + [interval_id]

        with self._get_connection() as conn:
            conn.execute(
                f"UPDATE service_intervals SET {set_clause} WHERE id = ?",
                values
            )
            conn.commit()

        return True

    def _row_to_service_interval(self, row: Dict[str, Any]) -> ServiceInterval:
        """Convert database row to ServiceInterval."""
        parts_required = []
        if row.get('parts_required'):
            try:
                parts_required = json.loads(row['parts_required'])
            except json.JSONDecodeError:
                pass

        return ServiceInterval(
            id=row.get('id'),
            equipment_id=row.get('equipment_id'),
            task_name=row.get('task_name', ''),
            description=row.get('description'),
            interval_hours=row.get('interval_hours'),
            interval_days=row.get('interval_days'),
            interval_miles=row.get('interval_miles'),
            priority=Priority(row['priority']) if row.get('priority') else Priority.NORMAL,
            last_service_date=datetime.fromisoformat(row['last_service_date']) if row.get('last_service_date') else None,
            last_service_hours=row.get('last_service_hours'),
            last_service_miles=row.get('last_service_miles'),
            is_active=bool(row.get('is_active', True)),
            parts_required=parts_required,
            estimated_time_minutes=row.get('estimated_time_minutes'),
            estimated_cost=row.get('estimated_cost'),
            currency=row.get('currency', 'USD'),
            procedure=row.get('procedure'),
            how_to_url=row.get('how_to_url'),
            created_at=datetime.fromisoformat(row['created_at']) if row.get('created_at') else None,
            updated_at=datetime.fromisoformat(row['updated_at']) if row.get('updated_at') else None,
        )

    # =========================================================================
    # Maintenance Records
    # =========================================================================

    def record_maintenance(self, record: MaintenanceRecord) -> int:
        """
        Record completed maintenance.

        Args:
            record: Maintenance record to save

        Returns:
            ID of created record
        """
        with self._get_connection() as conn:
            cursor = conn.execute(
                """INSERT INTO maintenance_records
                   (equipment_id, service_interval_id, timestamp, task_name,
                    description, work_type, status, engine_hours, odometer_miles,
                    time_spent_minutes, labor_cost, parts_cost, total_cost,
                    currency, parts_used, performed_by, location, notes,
                    photos, receipts)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    record.equipment_id,
                    record.service_interval_id,
                    record.timestamp.isoformat() if record.timestamp else datetime.utcnow().isoformat(),
                    record.task_name,
                    record.description,
                    record.work_type.value if isinstance(record.work_type, WorkType) else record.work_type,
                    record.status.value if isinstance(record.status, MaintenanceStatus) else record.status,
                    record.engine_hours,
                    record.odometer_miles,
                    record.time_spent_minutes,
                    record.labor_cost,
                    record.parts_cost,
                    record.total_cost,
                    record.currency,
                    json.dumps(record.parts_used) if record.parts_used else None,
                    record.performed_by,
                    record.location,
                    record.notes,
                    json.dumps(record.photos) if record.photos else None,
                    json.dumps(record.receipts) if record.receipts else None,
                )
            )
            record_id = cursor.lastrowid

            # Update service interval if linked
            if record.service_interval_id and record.status == MaintenanceStatus.COMPLETED:
                conn.execute(
                    """UPDATE service_intervals
                       SET last_service_date = ?,
                           last_service_hours = COALESCE(?, last_service_hours),
                           last_service_miles = COALESCE(?, last_service_miles),
                           updated_at = ?
                       WHERE id = ?""",
                    (
                        record.timestamp.isoformat() if record.timestamp else datetime.utcnow().isoformat(),
                        record.engine_hours,
                        record.odometer_miles,
                        datetime.utcnow().isoformat(),
                        record.service_interval_id,
                    )
                )

            conn.commit()

        logger.info(f"Recorded maintenance: {record.task_name} (ID: {record_id})")
        return record_id

    def get_maintenance_record(self, record_id: int) -> Optional[MaintenanceRecord]:
        """Get maintenance record by ID."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM maintenance_records WHERE id = ?",
                (record_id,)
            ).fetchone()

        if not row:
            return None

        return self._row_to_maintenance_record(dict(row))

    def get_maintenance_history(
        self,
        equipment_id: Optional[int] = None,
        work_type: Optional[WorkType] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[MaintenanceRecord]:
        """Get maintenance history with optional filters."""
        query = "SELECT * FROM maintenance_records WHERE 1=1"
        params = []

        if equipment_id:
            query += " AND equipment_id = ?"
            params.append(equipment_id)
        if work_type:
            query += " AND work_type = ?"
            params.append(work_type.value)
        if start_date:
            query += " AND timestamp >= ?"
            params.append(start_date.isoformat())
        if end_date:
            query += " AND timestamp <= ?"
            params.append(end_date.isoformat())

        query += " ORDER BY timestamp DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])

        with self._get_connection() as conn:
            rows = conn.execute(query, params).fetchall()

        return [self._row_to_maintenance_record(dict(row)) for row in rows]

    def _row_to_maintenance_record(self, row: Dict[str, Any]) -> MaintenanceRecord:
        """Convert database row to MaintenanceRecord."""
        parts_used = []
        if row.get('parts_used'):
            try:
                parts_used = json.loads(row['parts_used'])
            except json.JSONDecodeError:
                pass

        photos = []
        if row.get('photos'):
            try:
                photos = json.loads(row['photos'])
            except json.JSONDecodeError:
                pass

        receipts = []
        if row.get('receipts'):
            try:
                receipts = json.loads(row['receipts'])
            except json.JSONDecodeError:
                pass

        return MaintenanceRecord(
            id=row.get('id'),
            equipment_id=row.get('equipment_id'),
            service_interval_id=row.get('service_interval_id'),
            timestamp=datetime.fromisoformat(row['timestamp']) if row.get('timestamp') else datetime.utcnow(),
            task_name=row.get('task_name', ''),
            description=row.get('description'),
            work_type=WorkType(row['work_type']) if row.get('work_type') else WorkType.SCHEDULED,
            status=MaintenanceStatus(row['status']) if row.get('status') else MaintenanceStatus.COMPLETED,
            engine_hours=row.get('engine_hours'),
            odometer_miles=row.get('odometer_miles'),
            time_spent_minutes=row.get('time_spent_minutes'),
            labor_cost=row.get('labor_cost'),
            parts_cost=row.get('parts_cost'),
            total_cost=row.get('total_cost'),
            currency=row.get('currency', 'USD'),
            parts_used=parts_used,
            performed_by=row.get('performed_by'),
            location=row.get('location'),
            notes=row.get('notes'),
            photos=photos,
            receipts=receipts,
            created_at=datetime.fromisoformat(row['created_at']) if row.get('created_at') else None,
        )

    # =========================================================================
    # Upcoming Maintenance Alerts
    # =========================================================================

    def get_upcoming_maintenance(
        self,
        days_ahead: int = 30,
        include_overdue: bool = True
    ) -> List[UpcomingMaintenance]:
        """
        Get upcoming maintenance items.

        Args:
            days_ahead: How many days ahead to look
            include_overdue: Include overdue items

        Returns:
            List of upcoming maintenance items sorted by urgency
        """
        with self._get_connection() as conn:
            rows = conn.execute(
                """SELECT * FROM v_upcoming_maintenance
                   WHERE (days_until_due <= ? OR days_until_due IS NULL)
                   ORDER BY
                       CASE priority
                           WHEN 'critical' THEN 1
                           WHEN 'high' THEN 2
                           WHEN 'normal' THEN 3
                           WHEN 'low' THEN 4
                       END,
                       days_until_due ASC NULLS LAST""",
                (days_ahead,)
            ).fetchall()

        results = []
        for row in rows:
            days_until_due = row['days_until_due']
            is_overdue = days_until_due is not None and days_until_due < 0

            if is_overdue and not include_overdue:
                continue

            results.append(UpcomingMaintenance(
                interval_id=row['id'],
                task_name=row['task_name'],
                equipment_name=row['equipment_name'],
                category=row['category'],
                priority=Priority(row['priority']) if row['priority'] else Priority.NORMAL,
                last_service_date=datetime.fromisoformat(row['last_service_date']) if row['last_service_date'] else None,
                next_due_date=date.fromisoformat(row['next_due_date']) if row['next_due_date'] else None,
                days_until_due=int(days_until_due) if days_until_due is not None else None,
                is_overdue=is_overdue,
            ))

        return results

    def get_overdue_maintenance(self) -> List[UpcomingMaintenance]:
        """Get all overdue maintenance items."""
        all_upcoming = self.get_upcoming_maintenance(days_ahead=365, include_overdue=True)
        return [item for item in all_upcoming if item.is_overdue]

    def set_current_engine_hours(self, hours: float):
        """Set current engine hours for interval calculations."""
        self._current_engine_hours = hours

    def set_current_odometer(self, miles: float):
        """Set current odometer reading for interval calculations."""
        self._current_odometer = miles

    # =========================================================================
    # Parts Inventory
    # =========================================================================

    def add_part(self, part: Part) -> int:
        """Add part to inventory."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """INSERT INTO parts_inventory
                   (name, part_number, manufacturer, category, equipment_id,
                    quantity, minimum_quantity, unit, storage_location,
                    bin_number, unit_cost, currency, supplier,
                    supplier_part_number, reorder_url, notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    part.name,
                    part.part_number,
                    part.manufacturer,
                    part.category,
                    part.equipment_id,
                    part.quantity,
                    part.minimum_quantity,
                    part.unit,
                    part.storage_location,
                    part.bin_number,
                    part.unit_cost,
                    part.currency,
                    part.supplier,
                    part.supplier_part_number,
                    part.reorder_url,
                    part.notes,
                )
            )
            part_id = cursor.lastrowid
            conn.commit()

        logger.info(f"Added part: {part.name} (ID: {part_id})")
        return part_id

    def get_part(self, part_id: int) -> Optional[Part]:
        """Get part by ID."""
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM parts_inventory WHERE id = ?",
                (part_id,)
            ).fetchone()

        if not row:
            return None

        return self._row_to_part(dict(row))

    def get_all_parts(
        self,
        category: Optional[str] = None,
        equipment_id: Optional[int] = None,
        low_stock_only: bool = False,
        search: Optional[str] = None
    ) -> List[Part]:
        """Get parts inventory with optional filters."""
        query = "SELECT * FROM parts_inventory WHERE 1=1"
        params = []

        if category:
            query += " AND category = ?"
            params.append(category)
        if equipment_id:
            query += " AND equipment_id = ?"
            params.append(equipment_id)
        if low_stock_only:
            query += " AND quantity < minimum_quantity"
        if search:
            query += " AND (name LIKE ? OR part_number LIKE ?)"
            search_param = f"%{search}%"
            params.extend([search_param, search_param])

        query += " ORDER BY storage_location, name"

        with self._get_connection() as conn:
            rows = conn.execute(query, params).fetchall()

        return [self._row_to_part(dict(row)) for row in rows]

    def update_part_quantity(self, part_id: int, quantity_change: int) -> int:
        """
        Update part quantity (positive to add, negative to remove).

        Args:
            part_id: Part ID
            quantity_change: Amount to add (positive) or remove (negative)

        Returns:
            New quantity
        """
        with self._get_connection() as conn:
            conn.execute(
                """UPDATE parts_inventory
                   SET quantity = quantity + ?,
                       updated_at = ?
                   WHERE id = ?""",
                (quantity_change, datetime.utcnow().isoformat(), part_id)
            )

            row = conn.execute(
                "SELECT quantity FROM parts_inventory WHERE id = ?",
                (part_id,)
            ).fetchone()

            conn.commit()

        return row['quantity'] if row else 0

    def get_low_stock_parts(self) -> List[Part]:
        """Get parts that are below minimum quantity."""
        return self.get_all_parts(low_stock_only=True)

    def _row_to_part(self, row: Dict[str, Any]) -> Part:
        """Convert database row to Part."""
        return Part(
            id=row.get('id'),
            name=row.get('name', ''),
            part_number=row.get('part_number'),
            manufacturer=row.get('manufacturer'),
            category=row.get('category'),
            equipment_id=row.get('equipment_id'),
            quantity=row.get('quantity', 0),
            minimum_quantity=row.get('minimum_quantity', 1),
            unit=row.get('unit', 'piece'),
            storage_location=row.get('storage_location'),
            bin_number=row.get('bin_number'),
            unit_cost=row.get('unit_cost'),
            currency=row.get('currency', 'USD'),
            supplier=row.get('supplier'),
            supplier_part_number=row.get('supplier_part_number'),
            reorder_url=row.get('reorder_url'),
            notes=row.get('notes'),
            created_at=datetime.fromisoformat(row['created_at']) if row.get('created_at') else None,
            updated_at=datetime.fromisoformat(row['updated_at']) if row.get('updated_at') else None,
        )

    # =========================================================================
    # Documentation / How-To Guides
    # =========================================================================

    def add_documentation(self, doc: Documentation) -> int:
        """Add documentation or how-to guide."""
        with self._get_connection() as conn:
            cursor = conn.execute(
                """INSERT INTO documentation
                   (title, doc_type, category, equipment_id, tags, content,
                    file_path, url, author, source, created_date, notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    doc.title,
                    doc.doc_type.value if isinstance(doc.doc_type, DocType) else doc.doc_type,
                    doc.category,
                    doc.equipment_id,
                    json.dumps(doc.tags) if doc.tags else None,
                    doc.content,
                    doc.file_path,
                    doc.url,
                    doc.author,
                    doc.source,
                    doc.created_date.isoformat() if doc.created_date else None,
                    doc.notes,
                )
            )
            doc_id = cursor.lastrowid
            conn.commit()

        logger.info(f"Added documentation: {doc.title} (ID: {doc_id})")
        return doc_id

    def get_documentation(
        self,
        doc_type: Optional[DocType] = None,
        equipment_id: Optional[int] = None,
        category: Optional[str] = None,
        search: Optional[str] = None
    ) -> List[Documentation]:
        """Get documentation with optional filters."""
        query = "SELECT * FROM documentation WHERE 1=1"
        params = []

        if doc_type:
            query += " AND doc_type = ?"
            params.append(doc_type.value)
        if equipment_id:
            query += " AND equipment_id = ?"
            params.append(equipment_id)
        if category:
            query += " AND category = ?"
            params.append(category)
        if search:
            query += " AND (title LIKE ? OR content LIKE ? OR tags LIKE ?)"
            search_param = f"%{search}%"
            params.extend([search_param, search_param, search_param])

        query += " ORDER BY title"

        with self._get_connection() as conn:
            rows = conn.execute(query, params).fetchall()

        return [self._row_to_documentation(dict(row)) for row in rows]

    def get_manuals_for_equipment(self, equipment_id: int) -> List[Documentation]:
        """Get all manuals and documentation for specific equipment."""
        return self.get_documentation(equipment_id=equipment_id)

    def _row_to_documentation(self, row: Dict[str, Any]) -> Documentation:
        """Convert database row to Documentation."""
        tags = []
        if row.get('tags'):
            try:
                tags = json.loads(row['tags'])
            except json.JSONDecodeError:
                pass

        return Documentation(
            id=row.get('id'),
            title=row.get('title', ''),
            doc_type=DocType(row['doc_type']) if row.get('doc_type') else DocType.MANUAL,
            category=row.get('category'),
            equipment_id=row.get('equipment_id'),
            tags=tags,
            content=row.get('content'),
            file_path=row.get('file_path'),
            url=row.get('url'),
            author=row.get('author'),
            source=row.get('source'),
            created_date=date.fromisoformat(row['created_date']) if row.get('created_date') else None,
            notes=row.get('notes'),
            created_at=datetime.fromisoformat(row['created_at']) if row.get('created_at') else None,
            updated_at=datetime.fromisoformat(row['updated_at']) if row.get('updated_at') else None,
        )

    # =========================================================================
    # Statistics
    # =========================================================================

    def get_maintenance_statistics(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """Get maintenance statistics."""
        if not start_date:
            start_date = datetime.utcnow() - timedelta(days=365)
        if not end_date:
            end_date = datetime.utcnow()

        with self._get_connection() as conn:
            # Total maintenance records
            total = conn.execute(
                """SELECT COUNT(*) as count,
                          SUM(total_cost) as total_cost,
                          SUM(time_spent_minutes) as total_time
                   FROM maintenance_records
                   WHERE timestamp BETWEEN ? AND ?""",
                (start_date.isoformat(), end_date.isoformat())
            ).fetchone()

            # By work type
            by_type = conn.execute(
                """SELECT work_type,
                          COUNT(*) as count,
                          SUM(total_cost) as total_cost
                   FROM maintenance_records
                   WHERE timestamp BETWEEN ? AND ?
                   GROUP BY work_type""",
                (start_date.isoformat(), end_date.isoformat())
            ).fetchall()

            # By category
            by_category = conn.execute(
                """SELECT e.category,
                          COUNT(*) as count,
                          SUM(mr.total_cost) as total_cost
                   FROM maintenance_records mr
                   JOIN equipment e ON mr.equipment_id = e.id
                   WHERE mr.timestamp BETWEEN ? AND ?
                   GROUP BY e.category""",
                (start_date.isoformat(), end_date.isoformat())
            ).fetchall()

        return {
            'total_records': total['count'],
            'total_cost': total['total_cost'] or 0,
            'total_time_minutes': total['total_time'] or 0,
            'by_work_type': {row['work_type']: {'count': row['count'], 'cost': row['total_cost'] or 0} for row in by_type},
            'by_category': {row['category']: {'count': row['count'], 'cost': row['total_cost'] or 0} for row in by_category},
            'start_date': start_date.isoformat(),
            'end_date': end_date.isoformat(),
        }
