"""
OpenHelm Inventory Management System

Comprehensive ship's inventory tracking with:
- Item categorization (food, spares, tools, safety, medical)
- Storage location tracking (locker/compartment)
- Quantity and unit management
- Barcode/QR code support
- Expiry date tracking with alerts
- Low stock warnings
- Photo attachments for items/locations
"""

import json
import uuid
import base64
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Dict, Any, Union
from dataclasses import dataclass, field, asdict
from enum import Enum
import hashlib


class ItemCategory(str, Enum):
    """Categories for inventory items."""
    FOOD = "food"
    SPARES = "spares"
    TOOLS = "tools"
    SAFETY = "safety"
    MEDICAL = "medical"
    CLEANING = "cleaning"
    ELECTRONICS = "electronics"
    RIGGING = "rigging"
    NAVIGATION = "navigation"
    GALLEY = "galley"
    CLOTHING = "clothing"
    DOCUMENTS = "documents"
    MISCELLANEOUS = "miscellaneous"


class Unit(str, Enum):
    """Units of measurement for inventory items."""
    # Count
    EACH = "each"
    PAIR = "pair"
    SET = "set"
    PACK = "pack"
    BOX = "box"
    CASE = "case"
    ROLL = "roll"

    # Weight
    GRAM = "g"
    KILOGRAM = "kg"
    OUNCE = "oz"
    POUND = "lb"

    # Volume
    MILLILITER = "ml"
    LITER = "l"
    GALLON = "gal"

    # Length
    METER = "m"
    CENTIMETER = "cm"
    FOOT = "ft"
    INCH = "in"


class AlertLevel(str, Enum):
    """Alert severity levels."""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class InventoryAlert:
    """Represents an inventory alert."""
    id: str
    item_id: str
    item_name: str
    alert_type: str  # "expiry", "low_stock", "expired"
    level: AlertLevel
    message: str
    created_at: datetime
    acknowledged: bool = False
    acknowledged_at: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "item_id": self.item_id,
            "item_name": self.item_name,
            "alert_type": self.alert_type,
            "level": self.level.value,
            "message": self.message,
            "created_at": self.created_at.isoformat(),
            "acknowledged": self.acknowledged,
            "acknowledged_at": self.acknowledged_at.isoformat() if self.acknowledged_at else None
        }


@dataclass
class InventoryItem:
    """Represents a single inventory item."""
    id: str
    name: str
    category: ItemCategory
    quantity: float
    unit: Unit
    locker_id: Optional[str] = None
    locker_name: Optional[str] = None

    # Identification
    barcode: Optional[str] = None
    qr_code: Optional[str] = None
    part_number: Optional[str] = None
    manufacturer: Optional[str] = None

    # Stock management
    minimum_quantity: float = 0
    reorder_quantity: float = 0

    # Expiry tracking
    expiry_date: Optional[datetime] = None
    expiry_warning_days: int = 30

    # Details
    description: Optional[str] = None
    notes: Optional[str] = None
    tags: List[str] = field(default_factory=list)

    # Photos (stored as paths or base64)
    photos: List[str] = field(default_factory=list)

    # Metadata
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    last_checked: Optional[datetime] = None

    # Purchase info
    purchase_date: Optional[datetime] = None
    purchase_price: Optional[float] = None
    supplier: Optional[str] = None

    def __post_init__(self):
        if isinstance(self.category, str):
            self.category = ItemCategory(self.category)
        if isinstance(self.unit, str):
            self.unit = Unit(self.unit)
        if isinstance(self.expiry_date, str):
            self.expiry_date = datetime.fromisoformat(self.expiry_date)
        if isinstance(self.created_at, str):
            self.created_at = datetime.fromisoformat(self.created_at)
        if isinstance(self.updated_at, str):
            self.updated_at = datetime.fromisoformat(self.updated_at)

    def to_dict(self) -> Dict[str, Any]:
        """Convert item to dictionary for serialization."""
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category.value,
            "quantity": self.quantity,
            "unit": self.unit.value,
            "locker_id": self.locker_id,
            "locker_name": self.locker_name,
            "barcode": self.barcode,
            "qr_code": self.qr_code,
            "part_number": self.part_number,
            "manufacturer": self.manufacturer,
            "minimum_quantity": self.minimum_quantity,
            "reorder_quantity": self.reorder_quantity,
            "expiry_date": self.expiry_date.isoformat() if self.expiry_date else None,
            "expiry_warning_days": self.expiry_warning_days,
            "description": self.description,
            "notes": self.notes,
            "tags": self.tags,
            "photos": self.photos,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "last_checked": self.last_checked.isoformat() if self.last_checked else None,
            "purchase_date": self.purchase_date.isoformat() if self.purchase_date else None,
            "purchase_price": self.purchase_price,
            "supplier": self.supplier
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'InventoryItem':
        """Create item from dictionary."""
        return cls(**data)

    def is_low_stock(self) -> bool:
        """Check if item is below minimum quantity."""
        return self.quantity <= self.minimum_quantity

    def is_expired(self) -> bool:
        """Check if item is expired."""
        if not self.expiry_date:
            return False
        return datetime.now() > self.expiry_date

    def is_expiring_soon(self) -> bool:
        """Check if item is expiring within warning period."""
        if not self.expiry_date:
            return False
        warning_date = datetime.now() + timedelta(days=self.expiry_warning_days)
        return datetime.now() <= self.expiry_date <= warning_date

    def days_until_expiry(self) -> Optional[int]:
        """Get days until expiry."""
        if not self.expiry_date:
            return None
        delta = self.expiry_date - datetime.now()
        return delta.days

    def generate_barcode(self) -> str:
        """Generate a unique barcode for this item."""
        # Generate EAN-13 style code with OpenHelm prefix
        base = f"OH{self.id[:8]}"
        checksum = sum(ord(c) for c in base) % 10
        self.barcode = f"{base}{checksum}"
        return self.barcode


class InventoryManager:
    """
    Manages ship's inventory with persistent storage.

    Features:
    - CRUD operations for inventory items
    - Search and filtering
    - Stock level monitoring
    - Expiry date tracking
    - Barcode/QR code lookup
    - Photo management
    - Alert generation
    """

    def __init__(self, data_dir: Union[str, Path] = None):
        """
        Initialize inventory manager.

        Args:
            data_dir: Directory for inventory data storage
        """
        if data_dir is None:
            data_dir = Path.home() / ".openhelm" / "inventory"
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.items_file = self.data_dir / "items.json"
        self.photos_dir = self.data_dir / "photos"
        self.photos_dir.mkdir(exist_ok=True)

        self.items: Dict[str, InventoryItem] = {}
        self.alerts: List[InventoryAlert] = []

        self._load_items()

    def _load_items(self):
        """Load items from persistent storage."""
        if self.items_file.exists():
            try:
                with open(self.items_file, 'r') as f:
                    data = json.load(f)
                for item_data in data.get("items", []):
                    item = InventoryItem.from_dict(item_data)
                    self.items[item.id] = item
            except (json.JSONDecodeError, KeyError) as e:
                print(f"Warning: Could not load inventory data: {e}")

    def _save_items(self):
        """Save items to persistent storage."""
        data = {
            "items": [item.to_dict() for item in self.items.values()],
            "updated_at": datetime.now().isoformat()
        }
        with open(self.items_file, 'w') as f:
            json.dump(data, f, indent=2)

    def add_item(
        self,
        name: str,
        category: Union[ItemCategory, str],
        quantity: float,
        unit: Union[Unit, str],
        locker_id: Optional[str] = None,
        **kwargs
    ) -> InventoryItem:
        """
        Add a new item to inventory.

        Args:
            name: Item name
            category: Item category
            quantity: Current quantity
            unit: Unit of measurement
            locker_id: Storage locker ID
            **kwargs: Additional item attributes

        Returns:
            Created InventoryItem
        """
        item_id = str(uuid.uuid4())[:8]

        if isinstance(category, str):
            category = ItemCategory(category)
        if isinstance(unit, str):
            unit = Unit(unit)

        item = InventoryItem(
            id=item_id,
            name=name,
            category=category,
            quantity=quantity,
            unit=unit,
            locker_id=locker_id,
            **kwargs
        )

        self.items[item_id] = item
        self._save_items()

        return item

    def get_item(self, item_id: str) -> Optional[InventoryItem]:
        """Get item by ID."""
        return self.items.get(item_id)

    def get_item_by_barcode(self, barcode: str) -> Optional[InventoryItem]:
        """Find item by barcode."""
        for item in self.items.values():
            if item.barcode == barcode:
                return item
        return None

    def get_item_by_qr(self, qr_code: str) -> Optional[InventoryItem]:
        """Find item by QR code."""
        for item in self.items.values():
            if item.qr_code == qr_code:
                return item
        return None

    def update_item(self, item_id: str, **kwargs) -> Optional[InventoryItem]:
        """
        Update an existing item.

        Args:
            item_id: ID of item to update
            **kwargs: Fields to update

        Returns:
            Updated InventoryItem or None if not found
        """
        item = self.items.get(item_id)
        if not item:
            return None

        for key, value in kwargs.items():
            if hasattr(item, key):
                setattr(item, key, value)

        item.updated_at = datetime.now()
        self._save_items()

        return item

    def delete_item(self, item_id: str) -> bool:
        """
        Delete an item from inventory.

        Args:
            item_id: ID of item to delete

        Returns:
            True if deleted, False if not found
        """
        if item_id in self.items:
            # Delete associated photos
            item = self.items[item_id]
            for photo_path in item.photos:
                photo_file = self.photos_dir / photo_path
                if photo_file.exists():
                    photo_file.unlink()

            del self.items[item_id]
            self._save_items()
            return True
        return False

    def adjust_quantity(
        self,
        item_id: str,
        adjustment: float,
        reason: Optional[str] = None
    ) -> Optional[InventoryItem]:
        """
        Adjust item quantity (add or subtract).

        Args:
            item_id: Item ID
            adjustment: Amount to add (positive) or subtract (negative)
            reason: Optional reason for adjustment

        Returns:
            Updated item or None if not found
        """
        item = self.items.get(item_id)
        if not item:
            return None

        item.quantity += adjustment
        item.quantity = max(0, item.quantity)  # Don't go negative
        item.updated_at = datetime.now()

        if reason:
            item.notes = f"{item.notes or ''}\n[{datetime.now().isoformat()}] {reason}".strip()

        self._save_items()
        return item

    def search_items(
        self,
        query: Optional[str] = None,
        category: Optional[ItemCategory] = None,
        locker_id: Optional[str] = None,
        tags: Optional[List[str]] = None,
        low_stock_only: bool = False,
        expiring_only: bool = False,
        expired_only: bool = False
    ) -> List[InventoryItem]:
        """
        Search inventory items with filters.

        Args:
            query: Text search in name, description, barcode
            category: Filter by category
            locker_id: Filter by locker
            tags: Filter by tags (any match)
            low_stock_only: Only show low stock items
            expiring_only: Only show items expiring soon
            expired_only: Only show expired items

        Returns:
            List of matching items
        """
        results = list(self.items.values())

        if query:
            query_lower = query.lower()
            results = [
                item for item in results
                if query_lower in item.name.lower()
                or (item.description and query_lower in item.description.lower())
                or (item.barcode and query_lower in item.barcode.lower())
                or (item.part_number and query_lower in item.part_number.lower())
            ]

        if category:
            results = [item for item in results if item.category == category]

        if locker_id:
            results = [item for item in results if item.locker_id == locker_id]

        if tags:
            results = [
                item for item in results
                if any(tag in item.tags for tag in tags)
            ]

        if low_stock_only:
            results = [item for item in results if item.is_low_stock()]

        if expiring_only:
            results = [item for item in results if item.is_expiring_soon()]

        if expired_only:
            results = [item for item in results if item.is_expired()]

        return results

    def get_items_by_category(self, category: ItemCategory) -> List[InventoryItem]:
        """Get all items in a category."""
        return [item for item in self.items.values() if item.category == category]

    def get_items_by_locker(self, locker_id: str) -> List[InventoryItem]:
        """Get all items in a specific locker."""
        return [item for item in self.items.values() if item.locker_id == locker_id]

    def add_photo(
        self,
        item_id: str,
        photo_data: Union[bytes, str],
        filename: Optional[str] = None
    ) -> Optional[str]:
        """
        Add a photo to an item.

        Args:
            item_id: Item ID
            photo_data: Photo bytes or base64 string
            filename: Optional filename

        Returns:
            Photo filename or None if item not found
        """
        item = self.items.get(item_id)
        if not item:
            return None

        # Handle base64 encoded data
        if isinstance(photo_data, str):
            photo_data = base64.b64decode(photo_data)

        # Generate filename
        if not filename:
            photo_hash = hashlib.md5(photo_data).hexdigest()[:8]
            filename = f"{item_id}_{photo_hash}.jpg"

        # Save photo
        photo_path = self.photos_dir / filename
        with open(photo_path, 'wb') as f:
            f.write(photo_data)

        # Update item
        if filename not in item.photos:
            item.photos.append(filename)
            item.updated_at = datetime.now()
            self._save_items()

        return filename

    def get_photo(self, filename: str) -> Optional[bytes]:
        """Get photo data by filename."""
        photo_path = self.photos_dir / filename
        if photo_path.exists():
            with open(photo_path, 'rb') as f:
                return f.read()
        return None

    def remove_photo(self, item_id: str, filename: str) -> bool:
        """Remove a photo from an item."""
        item = self.items.get(item_id)
        if not item or filename not in item.photos:
            return False

        # Delete file
        photo_path = self.photos_dir / filename
        if photo_path.exists():
            photo_path.unlink()

        # Update item
        item.photos.remove(filename)
        item.updated_at = datetime.now()
        self._save_items()

        return True

    def generate_alerts(self) -> List[InventoryAlert]:
        """
        Generate alerts for inventory issues.

        Returns:
            List of current alerts
        """
        self.alerts = []

        for item in self.items.values():
            # Expired items
            if item.is_expired():
                self.alerts.append(InventoryAlert(
                    id=f"exp_{item.id}",
                    item_id=item.id,
                    item_name=item.name,
                    alert_type="expired",
                    level=AlertLevel.CRITICAL,
                    message=f"'{item.name}' expired on {item.expiry_date.strftime('%Y-%m-%d')}",
                    created_at=datetime.now()
                ))

            # Expiring soon
            elif item.is_expiring_soon():
                days = item.days_until_expiry()
                self.alerts.append(InventoryAlert(
                    id=f"expw_{item.id}",
                    item_id=item.id,
                    item_name=item.name,
                    alert_type="expiry",
                    level=AlertLevel.WARNING,
                    message=f"'{item.name}' expires in {days} days",
                    created_at=datetime.now()
                ))

            # Low stock
            if item.is_low_stock():
                level = AlertLevel.CRITICAL if item.quantity == 0 else AlertLevel.WARNING
                self.alerts.append(InventoryAlert(
                    id=f"low_{item.id}",
                    item_id=item.id,
                    item_name=item.name,
                    alert_type="low_stock",
                    level=level,
                    message=f"'{item.name}' is low: {item.quantity} {item.unit.value} (min: {item.minimum_quantity})",
                    created_at=datetime.now()
                ))

        return self.alerts

    def get_inventory_summary(self) -> Dict[str, Any]:
        """
        Get summary statistics of inventory.

        Returns:
            Dictionary with inventory statistics
        """
        total_items = len(self.items)

        # Count by category
        by_category = {}
        for cat in ItemCategory:
            count = len([i for i in self.items.values() if i.category == cat])
            if count > 0:
                by_category[cat.value] = count

        # Problem counts
        expired = len([i for i in self.items.values() if i.is_expired()])
        expiring = len([i for i in self.items.values() if i.is_expiring_soon()])
        low_stock = len([i for i in self.items.values() if i.is_low_stock()])

        # Recent updates
        recent = sorted(
            self.items.values(),
            key=lambda x: x.updated_at,
            reverse=True
        )[:5]

        return {
            "total_items": total_items,
            "by_category": by_category,
            "expired_count": expired,
            "expiring_count": expiring,
            "low_stock_count": low_stock,
            "alerts_count": len(self.alerts),
            "recently_updated": [item.to_dict() for item in recent]
        }

    def export_to_csv(self, filepath: Union[str, Path]) -> None:
        """Export inventory to CSV file."""
        import csv

        filepath = Path(filepath)

        with open(filepath, 'w', newline='') as f:
            writer = csv.writer(f)

            # Header
            writer.writerow([
                'ID', 'Name', 'Category', 'Quantity', 'Unit',
                'Locker', 'Barcode', 'Part Number', 'Expiry Date',
                'Min Qty', 'Description', 'Notes'
            ])

            # Data
            for item in self.items.values():
                writer.writerow([
                    item.id,
                    item.name,
                    item.category.value,
                    item.quantity,
                    item.unit.value,
                    item.locker_name or item.locker_id or '',
                    item.barcode or '',
                    item.part_number or '',
                    item.expiry_date.strftime('%Y-%m-%d') if item.expiry_date else '',
                    item.minimum_quantity,
                    item.description or '',
                    item.notes or ''
                ])

    def import_from_csv(self, filepath: Union[str, Path]) -> int:
        """
        Import inventory from CSV file.

        Returns:
            Number of items imported
        """
        import csv

        filepath = Path(filepath)
        imported = 0

        with open(filepath, 'r') as f:
            reader = csv.DictReader(f)

            for row in reader:
                try:
                    self.add_item(
                        name=row['Name'],
                        category=row['Category'].lower(),
                        quantity=float(row['Quantity']),
                        unit=row['Unit'].lower(),
                        locker_id=row.get('Locker'),
                        barcode=row.get('Barcode'),
                        part_number=row.get('Part Number'),
                        expiry_date=datetime.strptime(row['Expiry Date'], '%Y-%m-%d') if row.get('Expiry Date') else None,
                        minimum_quantity=float(row.get('Min Qty', 0)),
                        description=row.get('Description'),
                        notes=row.get('Notes')
                    )
                    imported += 1
                except (ValueError, KeyError) as e:
                    print(f"Warning: Could not import row: {e}")

        return imported

    def to_json(self) -> str:
        """Export entire inventory as JSON string."""
        return json.dumps({
            "items": [item.to_dict() for item in self.items.values()],
            "summary": self.get_inventory_summary(),
            "alerts": [alert.to_dict() for alert in self.generate_alerts()],
            "exported_at": datetime.now().isoformat()
        }, indent=2)

    def get_shopping_list(self) -> List[Dict[str, Any]]:
        """
        Generate shopping list from low-stock items.

        Returns:
            List of items to reorder with quantities
        """
        shopping_list = []

        for item in self.items.values():
            if item.is_low_stock() and item.reorder_quantity > 0:
                shopping_list.append({
                    "item_id": item.id,
                    "name": item.name,
                    "category": item.category.value,
                    "current_quantity": item.quantity,
                    "reorder_quantity": item.reorder_quantity,
                    "unit": item.unit.value,
                    "supplier": item.supplier,
                    "part_number": item.part_number
                })
            elif item.quantity <= item.minimum_quantity:
                # Calculate suggested reorder
                suggested = max(item.minimum_quantity * 2, 1)
                shopping_list.append({
                    "item_id": item.id,
                    "name": item.name,
                    "category": item.category.value,
                    "current_quantity": item.quantity,
                    "reorder_quantity": suggested,
                    "unit": item.unit.value,
                    "supplier": item.supplier,
                    "part_number": item.part_number
                })

        return shopping_list
