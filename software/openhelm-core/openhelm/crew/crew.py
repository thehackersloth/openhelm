"""
OpenHelm Crew Management System.

Manages crew profiles including personal information, medical data,
certifications, dietary requirements, and skills matrix.
"""

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Optional, List, Dict, Any
from pathlib import Path
import json
import uuid


class BloodType(Enum):
    """Blood type classifications."""
    A_POSITIVE = "A+"
    A_NEGATIVE = "A-"
    B_POSITIVE = "B+"
    B_NEGATIVE = "B-"
    AB_POSITIVE = "AB+"
    AB_NEGATIVE = "AB-"
    O_POSITIVE = "O+"
    O_NEGATIVE = "O-"
    UNKNOWN = "Unknown"


class SkillLevel(Enum):
    """Skill proficiency levels."""
    NONE = 0
    BEGINNER = 1
    INTERMEDIATE = 2
    ADVANCED = 3
    EXPERT = 4


class CertificationType(Enum):
    """Marine certification types."""
    # Sailing certifications
    BASIC_KEELBOAT = "basic_keelboat"
    BAREBOAT_CHARTER = "bareboat_charter"
    COASTAL_CRUISING = "coastal_cruising"
    OFFSHORE_PASSAGE = "offshore_passage"
    YACHTMASTER_COASTAL = "yachtmaster_coastal"
    YACHTMASTER_OFFSHORE = "yachtmaster_offshore"
    YACHTMASTER_OCEAN = "yachtmaster_ocean"

    # Safety certifications
    FIRST_AID = "first_aid"
    SEA_SURVIVAL = "sea_survival"
    FIRE_FIGHTING = "fire_fighting"
    STCW = "stcw"

    # Radio certifications
    VHF_RADIO = "vhf_radio"
    GMDSS_ROC = "gmdss_roc"
    GMDSS_GOC = "gmdss_goc"

    # Other
    DIESEL_ENGINE = "diesel_engine"
    RADAR = "radar"
    SCUBA_DIVER = "scuba_diver"
    LIFEGUARD = "lifeguard"
    OTHER = "other"


@dataclass
class EmergencyContact:
    """Emergency contact information."""
    name: str
    relationship: str
    phone_primary: str
    phone_secondary: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None


@dataclass
class MedicalInfo:
    """Medical information for crew member."""
    blood_type: BloodType = BloodType.UNKNOWN
    allergies: List[str] = field(default_factory=list)
    medications: List[str] = field(default_factory=list)
    medical_conditions: List[str] = field(default_factory=list)
    last_tetanus: Optional[date] = None
    doctor_name: Optional[str] = None
    doctor_phone: Optional[str] = None
    insurance_provider: Optional[str] = None
    insurance_policy: Optional[str] = None
    notes: str = ""

    def has_allergies(self) -> bool:
        """Check if crew member has any allergies."""
        return len(self.allergies) > 0

    def has_medications(self) -> bool:
        """Check if crew member takes any medications."""
        return len(self.medications) > 0

    def needs_tetanus_update(self) -> bool:
        """Check if tetanus shot needs updating (10 years)."""
        if self.last_tetanus is None:
            return True
        years_since = (date.today() - self.last_tetanus).days / 365
        return years_since >= 10


@dataclass
class Certification:
    """Sailing or safety certification."""
    cert_type: CertificationType
    name: str
    issuing_body: str
    issue_date: date
    expiry_date: Optional[date] = None
    certificate_number: Optional[str] = None
    document_path: Optional[str] = None

    def is_valid(self) -> bool:
        """Check if certification is currently valid."""
        if self.expiry_date is None:
            return True
        return date.today() <= self.expiry_date

    def days_until_expiry(self) -> Optional[int]:
        """Get days until certification expires."""
        if self.expiry_date is None:
            return None
        return (self.expiry_date - date.today()).days


@dataclass
class DietaryRequirement:
    """Dietary preferences and restrictions."""
    vegetarian: bool = False
    vegan: bool = False
    pescatarian: bool = False
    gluten_free: bool = False
    lactose_intolerant: bool = False
    nut_allergy: bool = False
    shellfish_allergy: bool = False
    kosher: bool = False
    halal: bool = False
    other_restrictions: List[str] = field(default_factory=list)
    preferences: List[str] = field(default_factory=list)
    dislikes: List[str] = field(default_factory=list)
    notes: str = ""

    def get_restrictions_summary(self) -> List[str]:
        """Get list of all dietary restrictions."""
        restrictions = []
        if self.vegetarian:
            restrictions.append("Vegetarian")
        if self.vegan:
            restrictions.append("Vegan")
        if self.pescatarian:
            restrictions.append("Pescatarian")
        if self.gluten_free:
            restrictions.append("Gluten-Free")
        if self.lactose_intolerant:
            restrictions.append("Lactose-Free")
        if self.nut_allergy:
            restrictions.append("No Nuts")
        if self.shellfish_allergy:
            restrictions.append("No Shellfish")
        if self.kosher:
            restrictions.append("Kosher")
        if self.halal:
            restrictions.append("Halal")
        restrictions.extend(self.other_restrictions)
        return restrictions


@dataclass
class TravelDocument:
    """Passport or visa information."""
    document_type: str  # "passport", "visa", "seamans_book", etc.
    country: str
    number: str
    issue_date: date
    expiry_date: date
    issuing_authority: Optional[str] = None
    document_path: Optional[str] = None
    notes: str = ""

    def is_valid(self) -> bool:
        """Check if document is currently valid."""
        return date.today() <= self.expiry_date

    def days_until_expiry(self) -> int:
        """Get days until document expires."""
        return (self.expiry_date - date.today()).days

    def needs_renewal_warning(self, months_ahead: int = 6) -> bool:
        """Check if document needs renewal warning."""
        warning_date = date.today()
        from dateutil.relativedelta import relativedelta
        try:
            warning_date = date.today() + relativedelta(months=months_ahead)
        except ImportError:
            # Fallback: approximate months as 30 days each
            warning_date = date.today()
            days_ahead = months_ahead * 30
            from datetime import timedelta
            warning_date = date.today() + timedelta(days=days_ahead)
        return self.expiry_date <= warning_date


@dataclass
class SkillRating:
    """Rating for a specific skill."""
    skill_name: str
    level: SkillLevel
    notes: str = ""
    last_practiced: Optional[date] = None


@dataclass
class CrewMember:
    """Complete crew member profile."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))

    # Basic info
    first_name: str = ""
    last_name: str = ""
    nickname: Optional[str] = None
    photo_path: Optional[str] = None
    date_of_birth: Optional[date] = None
    nationality: Optional[str] = None

    # Contact info
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None

    # Emergency contacts
    emergency_contacts: List[EmergencyContact] = field(default_factory=list)

    # Medical info
    medical: MedicalInfo = field(default_factory=MedicalInfo)

    # Certifications
    certifications: List[Certification] = field(default_factory=list)

    # Dietary requirements
    dietary: DietaryRequirement = field(default_factory=DietaryRequirement)

    # Travel documents
    travel_documents: List[TravelDocument] = field(default_factory=list)

    # Skills matrix
    skills: List[SkillRating] = field(default_factory=list)

    # Sailing experience
    years_sailing: int = 0
    ocean_miles: int = 0
    night_watches: int = 0
    storms_weathered: int = 0

    # Role on boat
    role: str = "crew"  # captain, first_mate, crew, guest
    join_date: Optional[date] = None
    departure_date: Optional[date] = None

    # Status
    is_active: bool = True
    notes: str = ""
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    @property
    def full_name(self) -> str:
        """Get full name of crew member."""
        return f"{self.first_name} {self.last_name}"

    @property
    def display_name(self) -> str:
        """Get display name (nickname or first name)."""
        return self.nickname or self.first_name

    @property
    def age(self) -> Optional[int]:
        """Calculate age from date of birth."""
        if self.date_of_birth is None:
            return None
        today = date.today()
        age = today.year - self.date_of_birth.year
        if (today.month, today.day) < (self.date_of_birth.month, self.date_of_birth.day):
            age -= 1
        return age

    def get_skill_level(self, skill_name: str) -> SkillLevel:
        """Get level for a specific skill."""
        for skill in self.skills:
            if skill.skill_name.lower() == skill_name.lower():
                return skill.level
        return SkillLevel.NONE

    def set_skill_level(self, skill_name: str, level: SkillLevel, notes: str = ""):
        """Set or update skill level."""
        for skill in self.skills:
            if skill.skill_name.lower() == skill_name.lower():
                skill.level = level
                skill.notes = notes
                skill.last_practiced = date.today()
                return
        self.skills.append(SkillRating(
            skill_name=skill_name,
            level=level,
            notes=notes,
            last_practiced=date.today()
        ))

    def get_valid_certifications(self) -> List[Certification]:
        """Get list of currently valid certifications."""
        return [c for c in self.certifications if c.is_valid()]

    def get_expiring_certifications(self, days: int = 90) -> List[Certification]:
        """Get certifications expiring within specified days."""
        expiring = []
        for cert in self.certifications:
            days_left = cert.days_until_expiry()
            if days_left is not None and 0 < days_left <= days:
                expiring.append(cert)
        return expiring

    def get_expiring_documents(self, days: int = 180) -> List[TravelDocument]:
        """Get travel documents expiring within specified days."""
        return [d for d in self.travel_documents
                if d.is_valid() and d.days_until_expiry() <= days]

    def has_certification(self, cert_type: CertificationType) -> bool:
        """Check if crew member has a specific valid certification."""
        for cert in self.certifications:
            if cert.cert_type == cert_type and cert.is_valid():
                return True
        return False

    def to_dict(self) -> Dict[str, Any]:
        """Convert crew member to dictionary for serialization."""
        return {
            "id": self.id,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "nickname": self.nickname,
            "photo_path": self.photo_path,
            "date_of_birth": self.date_of_birth.isoformat() if self.date_of_birth else None,
            "nationality": self.nationality,
            "email": self.email,
            "phone": self.phone,
            "role": self.role,
            "years_sailing": self.years_sailing,
            "ocean_miles": self.ocean_miles,
            "is_active": self.is_active,
            "medical": {
                "blood_type": self.medical.blood_type.value,
                "allergies": self.medical.allergies,
                "medications": self.medical.medications,
                "medical_conditions": self.medical.medical_conditions,
            },
            "dietary": {
                "restrictions": self.dietary.get_restrictions_summary(),
                "preferences": self.dietary.preferences,
                "dislikes": self.dietary.dislikes,
            },
            "certifications": [
                {
                    "type": c.cert_type.value,
                    "name": c.name,
                    "issuing_body": c.issuing_body,
                    "is_valid": c.is_valid(),
                    "days_until_expiry": c.days_until_expiry(),
                }
                for c in self.certifications
            ],
            "skills": [
                {
                    "name": s.skill_name,
                    "level": s.level.value,
                    "level_name": s.level.name,
                }
                for s in self.skills
            ],
        }


# Default sailing skills for skills matrix
DEFAULT_SAILING_SKILLS = [
    "Helming",
    "Sail Trim",
    "Navigation",
    "Weather Interpretation",
    "Anchoring",
    "Docking",
    "Mooring",
    "Line Handling",
    "Knots & Splices",
    "Radar Operation",
    "Chart Plotter",
    "VHF Radio",
    "Engine Maintenance",
    "Electrical Systems",
    "Plumbing",
    "Sail Repair",
    "Rigging",
    "Man Overboard Recovery",
    "First Aid",
    "Cooking at Sea",
    "Provisioning",
    "Watch Keeping",
    "Night Sailing",
    "Heavy Weather Sailing",
    "Spinnaker Handling",
    "Reefing",
    "Tacking",
    "Gybing",
    "Heaving To",
]


class CrewRoster:
    """Manages the collection of crew members."""

    def __init__(self, data_path: Optional[Path] = None):
        """
        Initialize crew roster.

        Args:
            data_path: Path to store crew data files
        """
        self.data_path = data_path or Path.home() / ".openhelm" / "crew"
        self.data_path.mkdir(parents=True, exist_ok=True)
        self._crew: Dict[str, CrewMember] = {}
        self._load_crew()

    def _load_crew(self):
        """Load crew members from storage."""
        crew_file = self.data_path / "crew_roster.json"
        if crew_file.exists():
            try:
                with open(crew_file, 'r') as f:
                    data = json.load(f)
                    # Simplified loading - in production, would deserialize fully
                    for member_data in data.get("members", []):
                        member = CrewMember(
                            id=member_data.get("id", str(uuid.uuid4())),
                            first_name=member_data.get("first_name", ""),
                            last_name=member_data.get("last_name", ""),
                            nickname=member_data.get("nickname"),
                            role=member_data.get("role", "crew"),
                            is_active=member_data.get("is_active", True),
                        )
                        self._crew[member.id] = member
            except (json.JSONDecodeError, KeyError) as e:
                print(f"Error loading crew roster: {e}")

    def _save_crew(self):
        """Save crew members to storage."""
        crew_file = self.data_path / "crew_roster.json"
        data = {
            "members": [m.to_dict() for m in self._crew.values()],
            "updated_at": datetime.now().isoformat(),
        }
        with open(crew_file, 'w') as f:
            json.dump(data, f, indent=2)

    def add_crew(self, member: CrewMember) -> str:
        """
        Add a crew member to the roster.

        Args:
            member: CrewMember to add

        Returns:
            ID of the added crew member
        """
        self._crew[member.id] = member
        self._save_crew()
        return member.id

    def remove_crew(self, member_id: str) -> bool:
        """
        Remove a crew member from the roster.

        Args:
            member_id: ID of crew member to remove

        Returns:
            True if removed, False if not found
        """
        if member_id in self._crew:
            del self._crew[member_id]
            self._save_crew()
            return True
        return False

    def get_crew(self, member_id: str) -> Optional[CrewMember]:
        """Get a specific crew member by ID."""
        return self._crew.get(member_id)

    def get_active_crew(self) -> List[CrewMember]:
        """Get all active crew members."""
        return [m for m in self._crew.values() if m.is_active]

    def get_all_crew(self) -> List[CrewMember]:
        """Get all crew members."""
        return list(self._crew.values())

    def get_crew_by_role(self, role: str) -> List[CrewMember]:
        """Get crew members by role."""
        return [m for m in self._crew.values() if m.role == role and m.is_active]

    def get_captain(self) -> Optional[CrewMember]:
        """Get the captain (if designated)."""
        captains = self.get_crew_by_role("captain")
        return captains[0] if captains else None

    def get_dietary_summary(self) -> Dict[str, List[str]]:
        """Get summary of all dietary requirements for provisioning."""
        summary: Dict[str, List[str]] = {
            "restrictions": [],
            "allergies": [],
        }
        for member in self.get_active_crew():
            restrictions = member.dietary.get_restrictions_summary()
            for r in restrictions:
                if r not in summary["restrictions"]:
                    summary["restrictions"].append(r)
            for a in member.medical.allergies:
                if a not in summary["allergies"]:
                    summary["allergies"].append(a)
        return summary

    def get_skills_matrix(self) -> Dict[str, Dict[str, int]]:
        """Get skills matrix for all active crew."""
        matrix: Dict[str, Dict[str, int]] = {}
        for member in self.get_active_crew():
            matrix[member.display_name] = {}
            for skill in DEFAULT_SAILING_SKILLS:
                level = member.get_skill_level(skill)
                matrix[member.display_name][skill] = level.value
        return matrix

    def get_expiring_documents_report(self, days: int = 180) -> List[Dict[str, Any]]:
        """Get report of documents expiring within specified days."""
        report = []
        for member in self.get_active_crew():
            # Check certifications
            for cert in member.get_expiring_certifications(days):
                report.append({
                    "crew_member": member.display_name,
                    "document_type": "certification",
                    "name": cert.name,
                    "expires": cert.expiry_date,
                    "days_left": cert.days_until_expiry(),
                })
            # Check travel documents
            for doc in member.get_expiring_documents(days):
                report.append({
                    "crew_member": member.display_name,
                    "document_type": doc.document_type,
                    "name": f"{doc.document_type} ({doc.country})",
                    "expires": doc.expiry_date,
                    "days_left": doc.days_until_expiry(),
                })
        return sorted(report, key=lambda x: x["days_left"])

    def search_crew(self, query: str) -> List[CrewMember]:
        """Search crew by name or nickname."""
        query = query.lower()
        results = []
        for member in self._crew.values():
            if (query in member.first_name.lower() or
                query in member.last_name.lower() or
                (member.nickname and query in member.nickname.lower())):
                results.append(member)
        return results
