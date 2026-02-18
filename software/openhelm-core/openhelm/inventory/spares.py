"""
OpenHelm Spare Parts Management System

Comprehensive spare parts tracking for boat systems:
- Critical spares checklist
- Part numbers and suppliers
- Cross-reference to equipment
- Reorder reminders
- Maintenance integration
"""

import json
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Dict, Any, Union
from dataclasses import dataclass, field
from enum import Enum

from .inventory import InventoryManager, InventoryItem, ItemCategory, Unit


class SystemCategory(str, Enum):
    """Boat system categories for spare parts."""
    ENGINE = "engine"
    TRANSMISSION = "transmission"
    FUEL_SYSTEM = "fuel_system"
    COOLING_SYSTEM = "cooling_system"
    ELECTRICAL = "electrical"
    PLUMBING = "plumbing"
    STEERING = "steering"
    RIGGING = "rigging"
    SAILS = "sails"
    DECK_HARDWARE = "deck_hardware"
    ELECTRONICS = "electronics"
    NAVIGATION = "navigation"
    SAFETY = "safety"
    ANCHORING = "anchoring"
    DINGHY = "dinghy"
    WATERMAKER = "watermaker"
    REFRIGERATION = "refrigeration"
    HVAC = "hvac"
    WINDLASS = "windlass"
    AUTOPILOT = "autopilot"


class CriticalityLevel(str, Enum):
    """How critical is this spare part."""
    CRITICAL = "critical"  # Vessel cannot operate safely without
    IMPORTANT = "important"  # Significant impact on operations
    USEFUL = "useful"  # Nice to have but can work around
    OPTIONAL = "optional"  # Convenience item


class PartStatus(str, Enum):
    """Current status of a spare part."""
    IN_STOCK = "in_stock"
    LOW_STOCK = "low_stock"
    OUT_OF_STOCK = "out_of_stock"
    ON_ORDER = "on_order"
    DISCONTINUED = "discontinued"


@dataclass
class Supplier:
    """Supplier information for spare parts."""
    id: str
    name: str
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    website: Optional[str] = None
    address: Optional[str] = None
    notes: Optional[str] = None
    preferred: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "contact_email": self.contact_email,
            "contact_phone": self.contact_phone,
            "website": self.website,
            "address": self.address,
            "notes": self.notes,
            "preferred": self.preferred
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Supplier':
        return cls(**data)


@dataclass
class Equipment:
    """Equipment that uses spare parts."""
    id: str
    name: str
    system: SystemCategory
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    serial_number: Optional[str] = None
    year_installed: Optional[int] = None
    location: Optional[str] = None
    manual_url: Optional[str] = None
    notes: Optional[str] = None
    service_interval_hours: Optional[int] = None
    service_interval_months: Optional[int] = None
    last_service: Optional[datetime] = None
    total_hours: float = 0

    def __post_init__(self):
        if isinstance(self.system, str):
            self.system = SystemCategory(self.system)
        if isinstance(self.last_service, str):
            self.last_service = datetime.fromisoformat(self.last_service)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "system": self.system.value,
            "manufacturer": self.manufacturer,
            "model": self.model,
            "serial_number": self.serial_number,
            "year_installed": self.year_installed,
            "location": self.location,
            "manual_url": self.manual_url,
            "notes": self.notes,
            "service_interval_hours": self.service_interval_hours,
            "service_interval_months": self.service_interval_months,
            "last_service": self.last_service.isoformat() if self.last_service else None,
            "total_hours": self.total_hours
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Equipment':
        return cls(**data)

    def next_service_due(self) -> Optional[datetime]:
        """Calculate when next service is due."""
        if not self.last_service or not self.service_interval_months:
            return None
        return self.last_service + timedelta(days=self.service_interval_months * 30)

    def is_service_due(self) -> bool:
        """Check if service is due."""
        next_due = self.next_service_due()
        if next_due:
            return datetime.now() >= next_due
        return False


@dataclass
class SparePart:
    """A spare part with full tracking information."""
    id: str
    name: str
    part_number: str
    system: SystemCategory
    criticality: CriticalityLevel

    # Quantities
    quantity: int = 0
    minimum_quantity: int = 1
    reorder_quantity: int = 1
    unit: Unit = Unit.EACH

    # Equipment linkage
    equipment_ids: List[str] = field(default_factory=list)

    # Supplier information
    supplier_id: Optional[str] = None
    supplier_part_number: Optional[str] = None
    alternate_part_numbers: List[str] = field(default_factory=list)

    # Pricing
    unit_price: Optional[float] = None
    currency: str = "USD"
    last_price_update: Optional[datetime] = None

    # Physical details
    weight_kg: Optional[float] = None
    dimensions: Optional[str] = None  # "L x W x H"

    # Storage
    locker_id: Optional[str] = None
    inventory_item_id: Optional[str] = None  # Link to main inventory

    # Details
    description: Optional[str] = None
    notes: Optional[str] = None
    photo: Optional[str] = None

    # Cross-reference
    oem_part_number: Optional[str] = None
    cross_reference: Dict[str, str] = field(default_factory=dict)  # brand: part_number

    # Metadata
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    last_used: Optional[datetime] = None

    def __post_init__(self):
        if isinstance(self.system, str):
            self.system = SystemCategory(self.system)
        if isinstance(self.criticality, str):
            self.criticality = CriticalityLevel(self.criticality)
        if isinstance(self.unit, str):
            self.unit = Unit(self.unit)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "part_number": self.part_number,
            "system": self.system.value,
            "criticality": self.criticality.value,
            "quantity": self.quantity,
            "minimum_quantity": self.minimum_quantity,
            "reorder_quantity": self.reorder_quantity,
            "unit": self.unit.value,
            "equipment_ids": self.equipment_ids,
            "supplier_id": self.supplier_id,
            "supplier_part_number": self.supplier_part_number,
            "alternate_part_numbers": self.alternate_part_numbers,
            "unit_price": self.unit_price,
            "currency": self.currency,
            "last_price_update": self.last_price_update.isoformat() if self.last_price_update else None,
            "weight_kg": self.weight_kg,
            "dimensions": self.dimensions,
            "locker_id": self.locker_id,
            "inventory_item_id": self.inventory_item_id,
            "description": self.description,
            "notes": self.notes,
            "photo": self.photo,
            "oem_part_number": self.oem_part_number,
            "cross_reference": self.cross_reference,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "last_used": self.last_used.isoformat() if self.last_used else None
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SparePart':
        # Handle datetime fields
        if data.get("created_at") and isinstance(data["created_at"], str):
            data["created_at"] = datetime.fromisoformat(data["created_at"])
        if data.get("updated_at") and isinstance(data["updated_at"], str):
            data["updated_at"] = datetime.fromisoformat(data["updated_at"])
        if data.get("last_used") and isinstance(data["last_used"], str):
            data["last_used"] = datetime.fromisoformat(data["last_used"])
        if data.get("last_price_update") and isinstance(data["last_price_update"], str):
            data["last_price_update"] = datetime.fromisoformat(data["last_price_update"])
        return cls(**data)

    def status(self) -> PartStatus:
        """Get current status of this spare part."""
        if self.quantity == 0:
            return PartStatus.OUT_OF_STOCK
        elif self.quantity <= self.minimum_quantity:
            return PartStatus.LOW_STOCK
        return PartStatus.IN_STOCK

    def is_critical(self) -> bool:
        """Check if this is a critical spare."""
        return self.criticality == CriticalityLevel.CRITICAL

    def needs_reorder(self) -> bool:
        """Check if this part needs to be reordered."""
        return self.quantity <= self.minimum_quantity


@dataclass
class UsageRecord:
    """Record of spare part usage."""
    id: str
    spare_part_id: str
    quantity_used: int
    equipment_id: Optional[str] = None
    reason: Optional[str] = None
    used_at: datetime = field(default_factory=datetime.now)
    notes: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "spare_part_id": self.spare_part_id,
            "quantity_used": self.quantity_used,
            "equipment_id": self.equipment_id,
            "reason": self.reason,
            "used_at": self.used_at.isoformat(),
            "notes": self.notes
        }


class SparesManager:
    """
    Manages spare parts inventory and tracking.

    Features:
    - Part tracking with criticality levels
    - Equipment cross-reference
    - Supplier management
    - Reorder alerts
    - Usage history
    - Critical spares checklist
    """

    def __init__(
        self,
        data_dir: Union[str, Path] = None,
        inventory_manager: Optional[InventoryManager] = None
    ):
        """
        Initialize spares manager.

        Args:
            data_dir: Directory for data storage
            inventory_manager: Optional inventory manager for integration
        """
        if data_dir is None:
            data_dir = Path.home() / ".openhelm" / "spares"
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.parts_file = self.data_dir / "parts.json"
        self.equipment_file = self.data_dir / "equipment.json"
        self.suppliers_file = self.data_dir / "suppliers.json"
        self.usage_file = self.data_dir / "usage.json"

        self.parts: Dict[str, SparePart] = {}
        self.equipment: Dict[str, Equipment] = {}
        self.suppliers: Dict[str, Supplier] = {}
        self.usage_history: List[UsageRecord] = []
        self.inventory = inventory_manager

        self._load_data()
        self._add_default_critical_spares()

    def _load_data(self):
        """Load all data from storage."""
        # Load parts
        if self.parts_file.exists():
            try:
                with open(self.parts_file, 'r') as f:
                    data = json.load(f)
                for part_data in data.get("parts", []):
                    part = SparePart.from_dict(part_data)
                    self.parts[part.id] = part
            except (json.JSONDecodeError, KeyError) as e:
                print(f"Warning: Could not load parts: {e}")

        # Load equipment
        if self.equipment_file.exists():
            try:
                with open(self.equipment_file, 'r') as f:
                    data = json.load(f)
                for eq_data in data.get("equipment", []):
                    eq = Equipment.from_dict(eq_data)
                    self.equipment[eq.id] = eq
            except (json.JSONDecodeError, KeyError) as e:
                print(f"Warning: Could not load equipment: {e}")

        # Load suppliers
        if self.suppliers_file.exists():
            try:
                with open(self.suppliers_file, 'r') as f:
                    data = json.load(f)
                for sup_data in data.get("suppliers", []):
                    sup = Supplier.from_dict(sup_data)
                    self.suppliers[sup.id] = sup
            except (json.JSONDecodeError, KeyError) as e:
                print(f"Warning: Could not load suppliers: {e}")

    def _save_parts(self):
        """Save parts to storage."""
        data = {
            "parts": [p.to_dict() for p in self.parts.values()],
            "updated_at": datetime.now().isoformat()
        }
        with open(self.parts_file, 'w') as f:
            json.dump(data, f, indent=2)

    def _save_equipment(self):
        """Save equipment to storage."""
        data = {
            "equipment": [e.to_dict() for e in self.equipment.values()],
            "updated_at": datetime.now().isoformat()
        }
        with open(self.equipment_file, 'w') as f:
            json.dump(data, f, indent=2)

    def _save_suppliers(self):
        """Save suppliers to storage."""
        data = {
            "suppliers": [s.to_dict() for s in self.suppliers.values()],
            "updated_at": datetime.now().isoformat()
        }
        with open(self.suppliers_file, 'w') as f:
            json.dump(data, f, indent=2)

    def _save_usage(self):
        """Save usage history to storage."""
        data = {
            "usage": [u.to_dict() for u in self.usage_history],
            "updated_at": datetime.now().isoformat()
        }
        with open(self.usage_file, 'w') as f:
            json.dump(data, f, indent=2)

    def _add_default_critical_spares(self):
        """Add default critical spares checklist if empty."""
        if len(self.parts) > 0:
            return

        # Common critical spares for sailboats
        critical_spares = [
            # Engine
            SparePart(
                id="eng_filter_oil",
                name="Engine Oil Filter",
                part_number="GENERIC-OIL-FILTER",
                system=SystemCategory.ENGINE,
                criticality=CriticalityLevel.CRITICAL,
                minimum_quantity=2,
                description="Oil filter for main engine"
            ),
            SparePart(
                id="eng_filter_fuel",
                name="Fuel Filter Element",
                part_number="GENERIC-FUEL-FILTER",
                system=SystemCategory.FUEL_SYSTEM,
                criticality=CriticalityLevel.CRITICAL,
                minimum_quantity=3,
                description="Primary and secondary fuel filter elements"
            ),
            SparePart(
                id="eng_impeller",
                name="Raw Water Pump Impeller",
                part_number="GENERIC-IMPELLER",
                system=SystemCategory.COOLING_SYSTEM,
                criticality=CriticalityLevel.CRITICAL,
                minimum_quantity=2,
                description="Impeller for raw water cooling pump"
            ),
            SparePart(
                id="eng_belts",
                name="Alternator/Water Pump Belt",
                part_number="GENERIC-BELT",
                system=SystemCategory.ENGINE,
                criticality=CriticalityLevel.CRITICAL,
                minimum_quantity=2,
                description="Drive belts for alternator and water pump"
            ),
            SparePart(
                id="eng_zincs",
                name="Engine Zinc Anodes",
                part_number="GENERIC-ZINC",
                system=SystemCategory.ENGINE,
                criticality=CriticalityLevel.IMPORTANT,
                minimum_quantity=3,
                description="Sacrificial zinc anodes"
            ),

            # Electrical
            SparePart(
                id="elec_fuses",
                name="Fuse Assortment",
                part_number="FUSE-KIT",
                system=SystemCategory.ELECTRICAL,
                criticality=CriticalityLevel.CRITICAL,
                minimum_quantity=1,
                description="Assorted blade fuses"
            ),
            SparePart(
                id="elec_bulbs",
                name="Navigation Light Bulbs",
                part_number="NAV-LIGHT-BULB",
                system=SystemCategory.ELECTRICAL,
                criticality=CriticalityLevel.IMPORTANT,
                minimum_quantity=4,
                description="Spare bulbs for all navigation lights"
            ),

            # Plumbing
            SparePart(
                id="plumb_hose_clamps",
                name="Stainless Hose Clamps Assorted",
                part_number="HOSE-CLAMP-KIT",
                system=SystemCategory.PLUMBING,
                criticality=CriticalityLevel.CRITICAL,
                minimum_quantity=1,
                description="Assorted sizes of stainless steel hose clamps"
            ),
            SparePart(
                id="plumb_thru_hull",
                name="Emergency Thru-Hull Plugs",
                part_number="THRU-HULL-PLUG-KIT",
                system=SystemCategory.PLUMBING,
                criticality=CriticalityLevel.CRITICAL,
                minimum_quantity=1,
                description="Tapered wooden plugs for all thru-hull sizes"
            ),

            # Rigging
            SparePart(
                id="rig_shackles",
                name="Assorted Shackles",
                part_number="SHACKLE-KIT",
                system=SystemCategory.RIGGING,
                criticality=CriticalityLevel.IMPORTANT,
                minimum_quantity=1,
                description="Various sizes of stainless shackles"
            ),
            SparePart(
                id="rig_tape",
                name="Rigging Tape",
                part_number="RIG-TAPE",
                system=SystemCategory.RIGGING,
                criticality=CriticalityLevel.USEFUL,
                minimum_quantity=2,
                description="Self-amalgamating rigging tape"
            ),

            # Safety
            SparePart(
                id="safety_flares",
                name="Flares (Parachute)",
                part_number="FLARE-PARA",
                system=SystemCategory.SAFETY,
                criticality=CriticalityLevel.CRITICAL,
                minimum_quantity=4,
                description="Parachute flares - check expiry dates"
            ),
        ]

        for part in critical_spares:
            self.parts[part.id] = part

        self._save_parts()

    # Part Management
    def add_part(
        self,
        name: str,
        part_number: str,
        system: Union[SystemCategory, str],
        criticality: Union[CriticalityLevel, str] = CriticalityLevel.USEFUL,
        **kwargs
    ) -> SparePart:
        """Add a new spare part."""
        part_id = str(uuid.uuid4())[:8]

        if isinstance(system, str):
            system = SystemCategory(system)
        if isinstance(criticality, str):
            criticality = CriticalityLevel(criticality)

        part = SparePart(
            id=part_id,
            name=name,
            part_number=part_number,
            system=system,
            criticality=criticality,
            **kwargs
        )

        self.parts[part_id] = part
        self._save_parts()

        # Optionally add to main inventory
        if self.inventory:
            inv_item = self.inventory.add_item(
                name=name,
                category=ItemCategory.SPARES,
                quantity=part.quantity,
                unit=part.unit,
                part_number=part_number,
                locker_id=part.locker_id,
                minimum_quantity=part.minimum_quantity,
                description=part.description
            )
            part.inventory_item_id = inv_item.id
            self._save_parts()

        return part

    def get_part(self, part_id: str) -> Optional[SparePart]:
        """Get spare part by ID."""
        return self.parts.get(part_id)

    def get_part_by_number(self, part_number: str) -> Optional[SparePart]:
        """Find part by part number."""
        part_number_lower = part_number.lower()
        for part in self.parts.values():
            if part.part_number.lower() == part_number_lower:
                return part
            if part.oem_part_number and part.oem_part_number.lower() == part_number_lower:
                return part
            if part_number_lower in [p.lower() for p in part.alternate_part_numbers]:
                return part
            if part_number_lower in [p.lower() for p in part.cross_reference.values()]:
                return part
        return None

    def update_part(self, part_id: str, **kwargs) -> Optional[SparePart]:
        """Update a spare part."""
        part = self.parts.get(part_id)
        if not part:
            return None

        for key, value in kwargs.items():
            if hasattr(part, key):
                setattr(part, key, value)

        part.updated_at = datetime.now()
        self._save_parts()

        # Sync with inventory if linked
        if part.inventory_item_id and self.inventory:
            self.inventory.update_item(
                part.inventory_item_id,
                quantity=part.quantity,
                minimum_quantity=part.minimum_quantity
            )

        return part

    def delete_part(self, part_id: str) -> bool:
        """Delete a spare part."""
        if part_id in self.parts:
            del self.parts[part_id]
            self._save_parts()
            return True
        return False

    def use_part(
        self,
        part_id: str,
        quantity: int = 1,
        equipment_id: Optional[str] = None,
        reason: Optional[str] = None,
        notes: Optional[str] = None
    ) -> Optional[SparePart]:
        """Record usage of a spare part."""
        part = self.parts.get(part_id)
        if not part:
            return None

        if part.quantity < quantity:
            return None  # Not enough in stock

        part.quantity -= quantity
        part.last_used = datetime.now()
        part.updated_at = datetime.now()

        # Record usage
        usage = UsageRecord(
            id=str(uuid.uuid4())[:8],
            spare_part_id=part_id,
            quantity_used=quantity,
            equipment_id=equipment_id,
            reason=reason,
            notes=notes
        )
        self.usage_history.append(usage)

        self._save_parts()
        self._save_usage()

        # Sync with inventory
        if part.inventory_item_id and self.inventory:
            self.inventory.adjust_quantity(
                part.inventory_item_id,
                -quantity,
                reason=reason or "Used spare part"
            )

        return part

    def restock_part(
        self,
        part_id: str,
        quantity: int,
        unit_price: Optional[float] = None,
        supplier_id: Optional[str] = None
    ) -> Optional[SparePart]:
        """Add stock to a spare part."""
        part = self.parts.get(part_id)
        if not part:
            return None

        part.quantity += quantity
        part.updated_at = datetime.now()

        if unit_price:
            part.unit_price = unit_price
            part.last_price_update = datetime.now()

        if supplier_id:
            part.supplier_id = supplier_id

        self._save_parts()

        # Sync with inventory
        if part.inventory_item_id and self.inventory:
            self.inventory.adjust_quantity(
                part.inventory_item_id,
                quantity,
                reason="Restocked spare part"
            )

        return part

    def search_parts(
        self,
        query: Optional[str] = None,
        system: Optional[SystemCategory] = None,
        criticality: Optional[CriticalityLevel] = None,
        equipment_id: Optional[str] = None,
        low_stock_only: bool = False,
        out_of_stock_only: bool = False
    ) -> List[SparePart]:
        """Search spare parts with filters."""
        results = list(self.parts.values())

        if query:
            query_lower = query.lower()
            results = [
                p for p in results
                if query_lower in p.name.lower()
                or query_lower in p.part_number.lower()
                or (p.description and query_lower in p.description.lower())
            ]

        if system:
            results = [p for p in results if p.system == system]

        if criticality:
            results = [p for p in results if p.criticality == criticality]

        if equipment_id:
            results = [p for p in results if equipment_id in p.equipment_ids]

        if low_stock_only:
            results = [p for p in results if p.needs_reorder()]

        if out_of_stock_only:
            results = [p for p in results if p.quantity == 0]

        return results

    # Equipment Management
    def add_equipment(
        self,
        name: str,
        system: Union[SystemCategory, str],
        **kwargs
    ) -> Equipment:
        """Add new equipment."""
        eq_id = str(uuid.uuid4())[:8]

        if isinstance(system, str):
            system = SystemCategory(system)

        equipment = Equipment(
            id=eq_id,
            name=name,
            system=system,
            **kwargs
        )

        self.equipment[eq_id] = equipment
        self._save_equipment()
        return equipment

    def get_equipment(self, eq_id: str) -> Optional[Equipment]:
        """Get equipment by ID."""
        return self.equipment.get(eq_id)

    def update_equipment(self, eq_id: str, **kwargs) -> Optional[Equipment]:
        """Update equipment."""
        eq = self.equipment.get(eq_id)
        if not eq:
            return None

        for key, value in kwargs.items():
            if hasattr(eq, key):
                setattr(eq, key, value)

        self._save_equipment()
        return eq

    def delete_equipment(self, eq_id: str) -> bool:
        """Delete equipment."""
        if eq_id in self.equipment:
            del self.equipment[eq_id]
            self._save_equipment()
            return True
        return False

    def get_parts_for_equipment(self, eq_id: str) -> List[SparePart]:
        """Get all spare parts for a piece of equipment."""
        return [p for p in self.parts.values() if eq_id in p.equipment_ids]

    def link_part_to_equipment(self, part_id: str, eq_id: str) -> bool:
        """Link a spare part to equipment."""
        part = self.parts.get(part_id)
        eq = self.equipment.get(eq_id)

        if not part or not eq:
            return False

        if eq_id not in part.equipment_ids:
            part.equipment_ids.append(eq_id)
            part.updated_at = datetime.now()
            self._save_parts()

        return True

    # Supplier Management
    def add_supplier(
        self,
        name: str,
        **kwargs
    ) -> Supplier:
        """Add a new supplier."""
        sup_id = str(uuid.uuid4())[:8]

        supplier = Supplier(
            id=sup_id,
            name=name,
            **kwargs
        )

        self.suppliers[sup_id] = supplier
        self._save_suppliers()
        return supplier

    def get_supplier(self, sup_id: str) -> Optional[Supplier]:
        """Get supplier by ID."""
        return self.suppliers.get(sup_id)

    def update_supplier(self, sup_id: str, **kwargs) -> Optional[Supplier]:
        """Update supplier."""
        sup = self.suppliers.get(sup_id)
        if not sup:
            return None

        for key, value in kwargs.items():
            if hasattr(sup, key):
                setattr(sup, key, value)

        self._save_suppliers()
        return sup

    def delete_supplier(self, sup_id: str) -> bool:
        """Delete supplier."""
        if sup_id in self.suppliers:
            del self.suppliers[sup_id]
            self._save_suppliers()
            return True
        return False

    # Reports and Checklists
    def get_critical_spares_checklist(self) -> Dict[str, Any]:
        """
        Generate critical spares checklist with status.

        Returns organized list of critical parts by system.
        """
        critical = [p for p in self.parts.values() if p.is_critical()]

        # Organize by system
        by_system: Dict[str, List[Dict]] = {}
        for part in critical:
            system = part.system.value
            if system not in by_system:
                by_system[system] = []

            by_system[system].append({
                "id": part.id,
                "name": part.name,
                "part_number": part.part_number,
                "quantity": part.quantity,
                "minimum": part.minimum_quantity,
                "status": part.status().value,
                "ok": part.quantity >= part.minimum_quantity
            })

        # Summary
        total = len(critical)
        ok_count = len([p for p in critical if p.quantity >= p.minimum_quantity])
        low_count = len([p for p in critical if p.needs_reorder()])
        out_count = len([p for p in critical if p.quantity == 0])

        return {
            "summary": {
                "total_critical": total,
                "ok": ok_count,
                "low_stock": low_count,
                "out_of_stock": out_count,
                "readiness_pct": (ok_count / total * 100) if total > 0 else 0
            },
            "by_system": by_system,
            "generated_at": datetime.now().isoformat()
        }

    def get_reorder_list(self) -> List[Dict[str, Any]]:
        """Generate list of parts that need reordering."""
        reorder_list = []

        for part in self.parts.values():
            if part.needs_reorder():
                supplier = self.suppliers.get(part.supplier_id) if part.supplier_id else None

                reorder_list.append({
                    "part_id": part.id,
                    "name": part.name,
                    "part_number": part.part_number,
                    "system": part.system.value,
                    "criticality": part.criticality.value,
                    "current_quantity": part.quantity,
                    "reorder_quantity": part.reorder_quantity,
                    "unit_price": part.unit_price,
                    "estimated_cost": (part.unit_price * part.reorder_quantity) if part.unit_price else None,
                    "supplier": supplier.name if supplier else None,
                    "supplier_contact": supplier.contact_email if supplier else None
                })

        # Sort by criticality then system
        criticality_order = {
            CriticalityLevel.CRITICAL.value: 0,
            CriticalityLevel.IMPORTANT.value: 1,
            CriticalityLevel.USEFUL.value: 2,
            CriticalityLevel.OPTIONAL.value: 3
        }

        reorder_list.sort(key=lambda x: (criticality_order.get(x["criticality"], 99), x["system"]))

        return reorder_list

    def get_service_due_equipment(self) -> List[Dict[str, Any]]:
        """Get list of equipment with service due."""
        due_list = []

        for eq in self.equipment.values():
            if eq.is_service_due():
                parts = self.get_parts_for_equipment(eq.id)
                parts_ok = all(p.quantity >= p.minimum_quantity for p in parts)

                due_list.append({
                    "equipment_id": eq.id,
                    "name": eq.name,
                    "system": eq.system.value,
                    "last_service": eq.last_service.isoformat() if eq.last_service else None,
                    "next_due": eq.next_service_due().isoformat() if eq.next_service_due() else None,
                    "total_hours": eq.total_hours,
                    "spare_parts_count": len(parts),
                    "spare_parts_ok": parts_ok
                })

        return due_list

    def get_inventory_value(self) -> Dict[str, Any]:
        """Calculate total value of spare parts inventory."""
        total_value = 0
        valued_count = 0
        unvalued_count = 0

        by_system: Dict[str, float] = {}
        by_criticality: Dict[str, float] = {}

        for part in self.parts.values():
            if part.unit_price:
                value = part.quantity * part.unit_price
                total_value += value
                valued_count += 1

                system = part.system.value
                by_system[system] = by_system.get(system, 0) + value

                crit = part.criticality.value
                by_criticality[crit] = by_criticality.get(crit, 0) + value
            else:
                unvalued_count += 1

        return {
            "total_value": total_value,
            "currency": "USD",
            "parts_with_prices": valued_count,
            "parts_without_prices": unvalued_count,
            "by_system": by_system,
            "by_criticality": by_criticality,
            "calculated_at": datetime.now().isoformat()
        }

    def to_json(self) -> str:
        """Export all spares data as JSON."""
        return json.dumps({
            "parts": [p.to_dict() for p in self.parts.values()],
            "equipment": [e.to_dict() for e in self.equipment.values()],
            "suppliers": [s.to_dict() for s in self.suppliers.values()],
            "exported_at": datetime.now().isoformat()
        }, indent=2)
