"""
Medical Inventory - Track ship's medical supplies.

Based on WHO Ship's Medicine Chest recommendations.
"""

import json
import logging
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class MedicationCategory(Enum):
    """Categories of medications."""
    ANALGESIC = "analgesic"           # Pain relief
    ANTIBIOTIC = "antibiotic"         # Infection
    ANTIHISTAMINE = "antihistamine"   # Allergies
    GASTROINTESTINAL = "gi"           # Stomach/gut
    CARDIAC = "cardiac"               # Heart
    RESPIRATORY = "respiratory"       # Breathing
    DERMATOLOGICAL = "skin"           # Skin
    OPHTHALMIC = "eye"                # Eyes
    ANTISEPTIC = "antiseptic"         # Wound cleaning
    EMERGENCY = "emergency"           # Life-saving
    SEASICKNESS = "seasickness"       # Motion sickness
    TOPICAL = "topical"               # Creams/ointments


@dataclass
class Medication:
    """A medication or medical supply."""
    id: str
    name: str
    generic_name: str
    category: MedicationCategory
    form: str  # tablet, liquid, cream, etc.
    strength: str
    quantity: int
    min_quantity: int  # Reorder level
    expiry_date: Optional[date]
    location: str  # Where stored on boat
    indications: List[str]
    dosage: str
    warnings: List[str] = field(default_factory=list)
    prescription_required: bool = False
    notes: str = ""


@dataclass
class SupplyItem:
    """Medical supply item (non-medication)."""
    id: str
    name: str
    category: str
    quantity: int
    min_quantity: int
    expiry_date: Optional[date]
    location: str
    description: str = ""


class MedicalInventory:
    """
    Track and manage ship's medical supplies.

    Features:
    - Inventory tracking with expiry alerts
    - WHO-based recommended supplies list
    - Location management (where things are stored)
    - Usage logging
    """

    def __init__(self, data_path: str = "/var/lib/openhelm/medical"):
        self.data_path = Path(data_path)
        self.data_path.mkdir(parents=True, exist_ok=True)

        self.medications: Dict[str, Medication] = {}
        self.supplies: Dict[str, SupplyItem] = {}
        self.usage_log: List[dict] = []

    async def initialize(self):
        """Load inventory data."""
        await self._load_data()
        if not self.medications:
            self._create_default_inventory()
        logger.info(f"Medical inventory: {len(self.medications)} medications, {len(self.supplies)} supplies")

    async def _load_data(self):
        """Load inventory from file."""
        data_file = self.data_path / "inventory.json"
        if not data_file.exists():
            return

        try:
            with open(data_file) as f:
                data = json.load(f)

            for mid, med_data in data.get("medications", {}).items():
                exp = med_data.get("expiry_date")
                self.medications[mid] = Medication(
                    id=mid,
                    name=med_data["name"],
                    generic_name=med_data.get("generic_name", ""),
                    category=MedicationCategory(med_data["category"]),
                    form=med_data["form"],
                    strength=med_data.get("strength", ""),
                    quantity=med_data.get("quantity", 0),
                    min_quantity=med_data.get("min_quantity", 1),
                    expiry_date=date.fromisoformat(exp) if exp else None,
                    location=med_data.get("location", "Medical kit"),
                    indications=med_data.get("indications", []),
                    dosage=med_data.get("dosage", ""),
                    warnings=med_data.get("warnings", []),
                    prescription_required=med_data.get("prescription_required", False),
                )

            for sid, supply_data in data.get("supplies", {}).items():
                exp = supply_data.get("expiry_date")
                self.supplies[sid] = SupplyItem(
                    id=sid,
                    name=supply_data["name"],
                    category=supply_data["category"],
                    quantity=supply_data.get("quantity", 0),
                    min_quantity=supply_data.get("min_quantity", 1),
                    expiry_date=date.fromisoformat(exp) if exp else None,
                    location=supply_data.get("location", "Medical kit"),
                    description=supply_data.get("description", ""),
                )

        except Exception as e:
            logger.error(f"Failed to load medical inventory: {e}")

    async def _save_data(self):
        """Save inventory to file."""
        data = {
            "medications": {
                mid: {
                    "name": med.name,
                    "generic_name": med.generic_name,
                    "category": med.category.value,
                    "form": med.form,
                    "strength": med.strength,
                    "quantity": med.quantity,
                    "min_quantity": med.min_quantity,
                    "expiry_date": med.expiry_date.isoformat() if med.expiry_date else None,
                    "location": med.location,
                    "indications": med.indications,
                    "dosage": med.dosage,
                    "warnings": med.warnings,
                    "prescription_required": med.prescription_required,
                }
                for mid, med in self.medications.items()
            },
            "supplies": {
                sid: {
                    "name": supply.name,
                    "category": supply.category,
                    "quantity": supply.quantity,
                    "min_quantity": supply.min_quantity,
                    "expiry_date": supply.expiry_date.isoformat() if supply.expiry_date else None,
                    "location": supply.location,
                    "description": supply.description,
                }
                for sid, supply in self.supplies.items()
            },
            "updated": datetime.now().isoformat(),
        }

        with open(self.data_path / "inventory.json", "w") as f:
            json.dump(data, f, indent=2)

    def _create_default_inventory(self):
        """Create recommended medical inventory for offshore sailing."""
        # Based on WHO Ship's Medicine Chest recommendations
        default_meds = [
            Medication(
                id="paracetamol",
                name="Paracetamol 500mg",
                generic_name="Acetaminophen",
                category=MedicationCategory.ANALGESIC,
                form="tablet",
                strength="500mg",
                quantity=100,
                min_quantity=30,
                expiry_date=None,
                location="Medical kit - Main",
                indications=["Pain relief", "Fever reduction"],
                dosage="1-2 tablets every 4-6 hours, max 8/day",
                warnings=["Do not exceed 4g/day", "Avoid with liver disease"],
            ),
            Medication(
                id="ibuprofen",
                name="Ibuprofen 400mg",
                generic_name="Ibuprofen",
                category=MedicationCategory.ANALGESIC,
                form="tablet",
                strength="400mg",
                quantity=60,
                min_quantity=20,
                expiry_date=None,
                location="Medical kit - Main",
                indications=["Pain relief", "Anti-inflammatory", "Fever"],
                dosage="1 tablet every 6-8 hours with food",
                warnings=["Take with food", "Avoid if asthmatic", "Not with blood thinners"],
            ),
            Medication(
                id="dramamine",
                name="Dramamine",
                generic_name="Dimenhydrinate",
                category=MedicationCategory.SEASICKNESS,
                form="tablet",
                strength="50mg",
                quantity=50,
                min_quantity=20,
                expiry_date=None,
                location="Cockpit easy access",
                indications=["Motion sickness", "Nausea"],
                dosage="1-2 tablets every 4-6 hours",
                warnings=["Causes drowsiness", "Don't operate vessel if affected"],
            ),
            Medication(
                id="stugeron",
                name="Stugeron",
                generic_name="Cinnarizine",
                category=MedicationCategory.SEASICKNESS,
                form="tablet",
                strength="15mg",
                quantity=50,
                min_quantity=20,
                expiry_date=None,
                location="Cockpit easy access",
                indications=["Motion sickness"],
                dosage="2 tablets 2 hours before sailing, then 1 every 8 hours",
                warnings=["Less drowsy than dramamine"],
            ),
            Medication(
                id="loperamide",
                name="Imodium",
                generic_name="Loperamide",
                category=MedicationCategory.GASTROINTESTINAL,
                form="tablet",
                strength="2mg",
                quantity=30,
                min_quantity=10,
                expiry_date=None,
                location="Medical kit - Main",
                indications=["Diarrhea"],
                dosage="2 tablets initially, then 1 after each loose stool, max 8/day",
                warnings=["Do NOT use if bloody stool or fever"],
            ),
            Medication(
                id="benadryl",
                name="Benadryl",
                generic_name="Diphenhydramine",
                category=MedicationCategory.ANTIHISTAMINE,
                form="tablet",
                strength="25mg",
                quantity=30,
                min_quantity=10,
                expiry_date=None,
                location="Medical kit - Main",
                indications=["Allergic reactions", "Itching", "Sleep aid"],
                dosage="1-2 tablets every 4-6 hours",
                warnings=["Causes significant drowsiness"],
            ),
            Medication(
                id="epinephrine",
                name="EpiPen",
                generic_name="Epinephrine",
                category=MedicationCategory.EMERGENCY,
                form="auto-injector",
                strength="0.3mg",
                quantity=2,
                min_quantity=2,
                expiry_date=None,
                location="Medical kit - Emergency",
                indications=["Severe allergic reaction (anaphylaxis)"],
                dosage="Inject into outer thigh, hold 10 seconds",
                warnings=["Check expiry frequently", "Train all crew on use"],
                prescription_required=True,
            ),
            Medication(
                id="amoxicillin",
                name="Amoxicillin 500mg",
                generic_name="Amoxicillin",
                category=MedicationCategory.ANTIBIOTIC,
                form="capsule",
                strength="500mg",
                quantity=30,
                min_quantity=15,
                expiry_date=None,
                location="Medical kit - Main",
                indications=["Bacterial infections", "Wound infections", "Respiratory"],
                dosage="1 capsule 3 times daily for 7 days",
                warnings=["Complete full course", "Check for penicillin allergy"],
                prescription_required=True,
            ),
            Medication(
                id="ciprofloxacin",
                name="Ciprofloxacin 500mg",
                generic_name="Ciprofloxacin",
                category=MedicationCategory.ANTIBIOTIC,
                form="tablet",
                strength="500mg",
                quantity=20,
                min_quantity=10,
                expiry_date=None,
                location="Medical kit - Main",
                indications=["Severe infections", "Travelers diarrhea", "UTI"],
                dosage="1 tablet twice daily",
                warnings=["Avoid with antacids", "Sun sensitivity"],
                prescription_required=True,
            ),
            Medication(
                id="hydrocortisone",
                name="Hydrocortisone Cream 1%",
                generic_name="Hydrocortisone",
                category=MedicationCategory.TOPICAL,
                form="cream",
                strength="1%",
                quantity=3,
                min_quantity=1,
                expiry_date=None,
                location="Medical kit - Main",
                indications=["Insect bites", "Rashes", "Mild eczema"],
                dosage="Apply thin layer 2-3 times daily",
                warnings=["Not for open wounds", "Short term use only"],
            ),
            Medication(
                id="silvadene",
                name="Silvadene Cream",
                generic_name="Silver Sulfadiazine",
                category=MedicationCategory.TOPICAL,
                form="cream",
                strength="1%",
                quantity=2,
                min_quantity=1,
                expiry_date=None,
                location="Medical kit - Burns",
                indications=["Burns", "Wound infection prevention"],
                dosage="Apply to clean burn 1-2 times daily",
                warnings=["Not for sulfa allergy"],
                prescription_required=True,
            ),
        ]

        default_supplies = [
            SupplyItem("bandages_sm", "Adhesive Bandages (assorted)", "wound_care", 100, 30, None, "Medical kit - Main"),
            SupplyItem("gauze_pads", "Sterile Gauze Pads 4x4", "wound_care", 30, 10, None, "Medical kit - Main"),
            SupplyItem("gauze_roll", "Gauze Roll", "wound_care", 5, 2, None, "Medical kit - Main"),
            SupplyItem("tape_medical", "Medical Tape", "wound_care", 5, 2, None, "Medical kit - Main"),
            SupplyItem("butterfly", "Butterfly Closures", "wound_care", 20, 10, None, "Medical kit - Main"),
            SupplyItem("steri_strips", "Steri-Strips", "wound_care", 20, 10, None, "Medical kit - Main"),
            SupplyItem("triangular", "Triangular Bandage", "immobilization", 4, 2, None, "Medical kit - Trauma"),
            SupplyItem("elastic", "Elastic Bandage", "immobilization", 4, 2, None, "Medical kit - Trauma"),
            SupplyItem("splint_sam", "SAM Splint", "immobilization", 2, 1, None, "Medical kit - Trauma"),
            SupplyItem("tourniquet", "CAT Tourniquet", "bleeding", 2, 1, None, "Medical kit - Emergency"),
            SupplyItem("gloves", "Nitrile Gloves (pairs)", "ppe", 50, 20, None, "Medical kit - Main"),
            SupplyItem("scissors", "Trauma Shears", "tools", 2, 1, None, "Medical kit - Main"),
            SupplyItem("tweezers", "Tweezers/Forceps", "tools", 2, 1, None, "Medical kit - Main"),
            SupplyItem("thermometer", "Digital Thermometer", "diagnostics", 2, 1, None, "Medical kit - Main"),
            SupplyItem("bp_cuff", "Blood Pressure Cuff", "diagnostics", 1, 1, None, "Medical kit - Main"),
            SupplyItem("stethoscope", "Stethoscope", "diagnostics", 1, 1, None, "Medical kit - Main"),
            SupplyItem("saline", "Saline Solution 500ml", "irrigation", 4, 2, None, "Medical kit - Main"),
            SupplyItem("ors", "Oral Rehydration Salts", "hydration", 20, 10, None, "Medical kit - Main"),
            SupplyItem("cold_pack", "Instant Cold Pack", "therapy", 5, 2, None, "Medical kit - Main"),
            SupplyItem("hot_pack", "Heat Pack", "therapy", 5, 2, None, "Medical kit - Main"),
            SupplyItem("blanket_em", "Emergency Blanket", "survival", 4, 2, None, "Medical kit - Emergency"),
            SupplyItem("pocket_mask", "CPR Pocket Mask", "resuscitation", 2, 1, None, "Medical kit - Emergency"),
            SupplyItem("suture_kit", "Suture Kit", "wound_care", 2, 1, None, "Medical kit - Advanced"),
        ]

        for med in default_meds:
            self.medications[med.id] = med

        for supply in default_supplies:
            self.supplies[supply.id] = supply

    def update_quantity(self, item_id: str, delta: int, reason: str = ""):
        """Update quantity of an item."""
        if item_id in self.medications:
            med = self.medications[item_id]
            med.quantity = max(0, med.quantity + delta)
            self.usage_log.append({
                "timestamp": datetime.now().isoformat(),
                "item": item_id,
                "type": "medication",
                "delta": delta,
                "new_qty": med.quantity,
                "reason": reason,
            })
        elif item_id in self.supplies:
            supply = self.supplies[item_id]
            supply.quantity = max(0, supply.quantity + delta)
            self.usage_log.append({
                "timestamp": datetime.now().isoformat(),
                "item": item_id,
                "type": "supply",
                "delta": delta,
                "new_qty": supply.quantity,
                "reason": reason,
            })

    def get_low_stock(self) -> List[dict]:
        """Get items below minimum quantity."""
        low = []
        for med in self.medications.values():
            if med.quantity < med.min_quantity:
                low.append({
                    "id": med.id,
                    "name": med.name,
                    "type": "medication",
                    "quantity": med.quantity,
                    "min_quantity": med.min_quantity,
                })
        for supply in self.supplies.values():
            if supply.quantity < supply.min_quantity:
                low.append({
                    "id": supply.id,
                    "name": supply.name,
                    "type": "supply",
                    "quantity": supply.quantity,
                    "min_quantity": supply.min_quantity,
                })
        return low

    def get_expiring_soon(self, days: int = 90) -> List[dict]:
        """Get items expiring within specified days."""
        expiring = []
        cutoff = date.today().toordinal() + days

        for med in self.medications.values():
            if med.expiry_date and med.expiry_date.toordinal() <= cutoff:
                expiring.append({
                    "id": med.id,
                    "name": med.name,
                    "type": "medication",
                    "expiry_date": med.expiry_date.isoformat(),
                    "days_until": (med.expiry_date.toordinal() - date.today().toordinal()),
                })

        for supply in self.supplies.values():
            if supply.expiry_date and supply.expiry_date.toordinal() <= cutoff:
                expiring.append({
                    "id": supply.id,
                    "name": supply.name,
                    "type": "supply",
                    "expiry_date": supply.expiry_date.isoformat(),
                    "days_until": (supply.expiry_date.toordinal() - date.today().toordinal()),
                })

        return sorted(expiring, key=lambda x: x["days_until"])

    def search(self, query: str) -> List[dict]:
        """Search medications by name or indication."""
        query = query.lower()
        results = []

        for med in self.medications.values():
            if (query in med.name.lower() or
                query in med.generic_name.lower() or
                any(query in ind.lower() for ind in med.indications)):
                results.append({
                    "id": med.id,
                    "name": med.name,
                    "generic": med.generic_name,
                    "indications": med.indications,
                    "quantity": med.quantity,
                    "location": med.location,
                })

        return results

    def get_by_category(self, category: MedicationCategory) -> List[Medication]:
        """Get all medications in a category."""
        return [m for m in self.medications.values() if m.category == category]

    def get_inventory_summary(self) -> dict:
        """Get summary of medical inventory."""
        return {
            "medications": len(self.medications),
            "supplies": len(self.supplies),
            "low_stock": len(self.get_low_stock()),
            "expiring_90_days": len(self.get_expiring_soon(90)),
            "categories": {
                cat.value: len([m for m in self.medications.values() if m.category == cat])
                for cat in MedicationCategory
            },
        }

    async def shutdown(self):
        """Save data on shutdown."""
        await self._save_data()
