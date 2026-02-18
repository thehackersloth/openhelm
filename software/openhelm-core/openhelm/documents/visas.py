"""
Visa Tracking System for OpenHelm

Track visa requirements, status, entry stamps, maximum stays,
and overstay warnings for cruising crew.
"""

import json
import logging
from pathlib import Path
from datetime import datetime, date, timedelta
from typing import Any, Dict, List, Optional, Tuple, Union
from dataclasses import dataclass, field, asdict
from enum import Enum

logger = logging.getLogger(__name__)


class VisaType(Enum):
    """Types of visas and entry permissions."""
    VISA_FREE = "visa_free"
    VISA_ON_ARRIVAL = "visa_on_arrival"
    E_VISA = "e_visa"
    STANDARD_VISA = "standard_visa"
    TRANSIT_VISA = "transit_visa"
    CREW_VISA = "crew_visa"
    SCHENGEN = "schengen"
    CARICOM = "caricom"
    SPECIAL_PERMIT = "special_permit"


class VisaStatusType(Enum):
    """Current status of a visa."""
    VALID = "valid"
    EXPIRED = "expired"
    EXPIRING_SOON = "expiring_soon"
    NOT_YET_VALID = "not_yet_valid"
    USED = "used"  # Single entry visa that's been used
    PENDING = "pending"  # Application in progress


@dataclass
class VisaRequirement:
    """Visa requirements for a nationality visiting a country."""
    nationality: str  # ISO 2-letter country code
    destination: str  # ISO 2-letter country code
    destination_name: str
    visa_type: VisaType
    max_stay_days: int = 90
    extensions_allowed: bool = False
    max_extension_days: int = 0
    fee_usd: float = 0.0
    processing_days: int = 0
    validity_months: int = 3
    entries: str = "single"  # single, double, multiple
    requires_proof_of_funds: bool = False
    requires_onward_ticket: bool = False
    requires_accommodation_proof: bool = False
    notes: List[str] = field(default_factory=list)
    application_url: str = ""
    embassy_required: bool = False
    last_updated: date = field(default_factory=date.today)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        data['visa_type'] = self.visa_type.value
        data['last_updated'] = self.last_updated.isoformat()
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'VisaRequirement':
        """Create from dictionary."""
        data = data.copy()
        data['visa_type'] = VisaType(data['visa_type'])
        if data.get('last_updated'):
            data['last_updated'] = date.fromisoformat(data['last_updated'])
        return cls(**data)


@dataclass
class EntryStamp:
    """Record of an entry stamp in passport."""
    country_code: str
    country_name: str
    port_of_entry: str
    entry_date: date
    exit_date: Optional[date] = None
    visa_type: VisaType = VisaType.VISA_FREE
    max_stay_days: int = 90
    stamp_number: str = ""
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'country_code': self.country_code,
            'country_name': self.country_name,
            'port_of_entry': self.port_of_entry,
            'entry_date': self.entry_date.isoformat(),
            'exit_date': self.exit_date.isoformat() if self.exit_date else None,
            'visa_type': self.visa_type.value,
            'max_stay_days': self.max_stay_days,
            'stamp_number': self.stamp_number,
            'notes': self.notes,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'EntryStamp':
        """Create from dictionary."""
        data = data.copy()
        data['entry_date'] = date.fromisoformat(data['entry_date'])
        if data.get('exit_date'):
            data['exit_date'] = date.fromisoformat(data['exit_date'])
        data['visa_type'] = VisaType(data['visa_type'])
        return cls(**data)

    @property
    def days_in_country(self) -> int:
        """Calculate days spent in country."""
        end_date = self.exit_date or date.today()
        return (end_date - self.entry_date).days + 1

    @property
    def days_remaining(self) -> int:
        """Calculate days remaining in allowed stay."""
        if self.exit_date:
            return 0
        return max(0, self.max_stay_days - self.days_in_country)

    @property
    def is_overstay(self) -> bool:
        """Check if currently overstaying."""
        if self.exit_date:
            return self.days_in_country > self.max_stay_days
        return self.days_in_country > self.max_stay_days

    @property
    def must_leave_by(self) -> date:
        """Calculate the date one must leave by."""
        return self.entry_date + timedelta(days=self.max_stay_days - 1)


@dataclass
class VisaStatus:
    """Current visa/entry status for a crew member."""
    crew_member: str
    nationality: str
    passport_number: str
    passport_expiry: date

    # Current active visa (if any)
    active_visa_country: Optional[str] = None
    active_visa_type: Optional[VisaType] = None
    active_visa_number: Optional[str] = None
    active_visa_issue_date: Optional[date] = None
    active_visa_expiry_date: Optional[date] = None
    active_visa_entries_remaining: Optional[int] = None

    # Entry history
    entry_stamps: List[EntryStamp] = field(default_factory=list)

    # Schengen-specific tracking (90/180 rule)
    schengen_days_used: int = 0
    schengen_window_start: Optional[date] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'crew_member': self.crew_member,
            'nationality': self.nationality,
            'passport_number': self.passport_number,
            'passport_expiry': self.passport_expiry.isoformat(),
            'active_visa_country': self.active_visa_country,
            'active_visa_type': self.active_visa_type.value if self.active_visa_type else None,
            'active_visa_number': self.active_visa_number,
            'active_visa_issue_date': self.active_visa_issue_date.isoformat() if self.active_visa_issue_date else None,
            'active_visa_expiry_date': self.active_visa_expiry_date.isoformat() if self.active_visa_expiry_date else None,
            'active_visa_entries_remaining': self.active_visa_entries_remaining,
            'entry_stamps': [stamp.to_dict() for stamp in self.entry_stamps],
            'schengen_days_used': self.schengen_days_used,
            'schengen_window_start': self.schengen_window_start.isoformat() if self.schengen_window_start else None,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'VisaStatus':
        """Create from dictionary."""
        data = data.copy()
        data['passport_expiry'] = date.fromisoformat(data['passport_expiry'])
        if data.get('active_visa_type'):
            data['active_visa_type'] = VisaType(data['active_visa_type'])
        if data.get('active_visa_issue_date'):
            data['active_visa_issue_date'] = date.fromisoformat(data['active_visa_issue_date'])
        if data.get('active_visa_expiry_date'):
            data['active_visa_expiry_date'] = date.fromisoformat(data['active_visa_expiry_date'])
        if data.get('entry_stamps'):
            data['entry_stamps'] = [EntryStamp.from_dict(s) for s in data['entry_stamps']]
        if data.get('schengen_window_start'):
            data['schengen_window_start'] = date.fromisoformat(data['schengen_window_start'])
        return cls(**data)

    @property
    def current_country(self) -> Optional[str]:
        """Get current country based on entry stamps."""
        for stamp in reversed(self.entry_stamps):
            if not stamp.exit_date:
                return stamp.country_code
        return None

    @property
    def current_entry(self) -> Optional[EntryStamp]:
        """Get current entry stamp."""
        for stamp in reversed(self.entry_stamps):
            if not stamp.exit_date:
                return stamp
        return None


@dataclass
class OverstayWarning:
    """Warning for potential or actual overstay."""
    crew_member: str
    country_code: str
    country_name: str
    entry_date: date
    max_stay_date: date
    days_remaining: int
    is_overstay: bool
    severity: str  # info, warning, critical, overstay
    message: str
    action_required: str

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'crew_member': self.crew_member,
            'country_code': self.country_code,
            'country_name': self.country_name,
            'entry_date': self.entry_date.isoformat(),
            'max_stay_date': self.max_stay_date.isoformat(),
            'days_remaining': self.days_remaining,
            'is_overstay': self.is_overstay,
            'severity': self.severity,
            'message': self.message,
            'action_required': self.action_required,
        }


class VisaTracker:
    """
    Track visa requirements and crew visa status.

    Features:
    - Visa requirements by nationality + destination
    - Current visa status and expiry tracking
    - Entry stamp tracking
    - Maximum stay calculations
    - Overstay warnings
    - Schengen 90/180 day rule tracking
    """

    def __init__(self, data_path: Union[str, Path]):
        """
        Initialize visa tracker.

        Args:
            data_path: Path to visa data directory
        """
        self.data_path = Path(data_path)
        self._requirements: Dict[str, Dict[str, VisaRequirement]] = {}  # nationality -> destination -> requirement
        self._crew_status: Dict[str, VisaStatus] = {}  # crew_member -> status
        self._load_data()

    def _load_data(self) -> None:
        """Load visa data from files."""
        # Load requirements
        req_path = self.data_path / "visa_requirements"
        if req_path.exists():
            for file in req_path.glob("*.json"):
                try:
                    data = json.loads(file.read_text())
                    nationality = file.stem.upper()
                    self._requirements[nationality] = {
                        dest: VisaRequirement.from_dict(req_data)
                        for dest, req_data in data.items()
                    }
                except Exception as e:
                    logger.error(f"Error loading {file}: {e}")

        # Load crew status
        status_path = self.data_path / "crew_status.json"
        if status_path.exists():
            try:
                data = json.loads(status_path.read_text())
                self._crew_status = {
                    name: VisaStatus.from_dict(status_data)
                    for name, status_data in data.items()
                }
            except Exception as e:
                logger.error(f"Error loading crew status: {e}")

        logger.info(
            f"Loaded visa requirements for {len(self._requirements)} nationalities, "
            f"status for {len(self._crew_status)} crew members"
        )

    def save_data(self) -> None:
        """Save visa data to files."""
        # Save crew status
        status_path = self.data_path / "crew_status.json"
        status_path.parent.mkdir(parents=True, exist_ok=True)
        status_data = {
            name: status.to_dict()
            for name, status in self._crew_status.items()
        }
        status_path.write_text(json.dumps(status_data, indent=2))
        logger.info("Visa data saved")

    def get_visa_requirement(
        self,
        nationality: str,
        destination: str,
    ) -> Optional[VisaRequirement]:
        """
        Get visa requirement for a nationality visiting a destination.

        Args:
            nationality: ISO 2-letter country code of passport
            destination: ISO 2-letter country code of destination

        Returns:
            VisaRequirement or None if not found
        """
        nat_reqs = self._requirements.get(nationality.upper(), {})
        return nat_reqs.get(destination.upper())

    def check_entry_requirements(
        self,
        nationality: str,
        destination: str,
        passport_expiry: date,
        intended_stay_days: int = 30,
    ) -> Dict[str, Any]:
        """
        Check entry requirements for a trip.

        Args:
            nationality: Passport nationality
            destination: Destination country
            passport_expiry: Passport expiry date
            intended_stay_days: Planned length of stay

        Returns:
            Dictionary with requirements and warnings
        """
        result = {
            'can_enter': False,
            'visa_required': True,
            'visa_type': None,
            'max_stay_days': 0,
            'warnings': [],
            'requirements': [],
            'fees': 0.0,
        }

        req = self.get_visa_requirement(nationality, destination)
        if not req:
            result['warnings'].append(f"No visa data available for {nationality} -> {destination}")
            return result

        result['visa_type'] = req.visa_type.value
        result['max_stay_days'] = req.max_stay_days
        result['fees'] = req.fee_usd

        # Check passport validity
        today = date.today()
        passport_validity_days = (passport_expiry - today).days
        if passport_validity_days < 180:
            result['warnings'].append(
                f"Passport expires in {passport_validity_days} days. "
                "Many countries require 6 months validity."
            )

        # Check stay duration
        if intended_stay_days > req.max_stay_days:
            if req.extensions_allowed:
                result['warnings'].append(
                    f"Stay of {intended_stay_days} days exceeds initial {req.max_stay_days} day limit. "
                    f"Extension possible for up to {req.max_extension_days} additional days."
                )
            else:
                result['warnings'].append(
                    f"Stay of {intended_stay_days} days exceeds maximum {req.max_stay_days} days. "
                    "Extensions not available."
                )

        # Determine if visa is required
        if req.visa_type == VisaType.VISA_FREE:
            result['visa_required'] = False
            result['can_enter'] = True
            result['requirements'].append("No visa required - ensure passport is valid")
        elif req.visa_type == VisaType.VISA_ON_ARRIVAL:
            result['visa_required'] = False  # Not required in advance
            result['can_enter'] = True
            result['requirements'].append(f"Visa on arrival available (${req.fee_usd} USD)")
        elif req.visa_type == VisaType.E_VISA:
            result['requirements'].append(f"E-Visa required - apply at {req.application_url}")
            result['requirements'].append(f"Processing time: {req.processing_days} days")
        else:
            result['requirements'].append("Standard visa required")
            if req.embassy_required:
                result['requirements'].append("Embassy visit required for application")

        # Add any proof requirements
        if req.requires_proof_of_funds:
            result['requirements'].append("Proof of sufficient funds required")
        if req.requires_onward_ticket:
            result['requirements'].append("Onward/return ticket required")
        if req.requires_accommodation_proof:
            result['requirements'].append("Proof of accommodation required")

        result['notes'] = req.notes

        return result

    def add_crew_member(
        self,
        name: str,
        nationality: str,
        passport_number: str,
        passport_expiry: date,
    ) -> VisaStatus:
        """
        Add or update a crew member for tracking.

        Args:
            name: Crew member name
            nationality: Nationality (ISO 2-letter code)
            passport_number: Passport number
            passport_expiry: Passport expiry date

        Returns:
            VisaStatus for the crew member
        """
        if name in self._crew_status:
            status = self._crew_status[name]
            status.nationality = nationality.upper()
            status.passport_number = passport_number
            status.passport_expiry = passport_expiry
        else:
            status = VisaStatus(
                crew_member=name,
                nationality=nationality.upper(),
                passport_number=passport_number,
                passport_expiry=passport_expiry,
            )
            self._crew_status[name] = status

        self.save_data()
        return status

    def record_entry(
        self,
        crew_member: str,
        country_code: str,
        country_name: str,
        port_of_entry: str,
        entry_date: date,
        visa_type: VisaType = VisaType.VISA_FREE,
        max_stay_days: int = 90,
        stamp_number: str = "",
    ) -> EntryStamp:
        """
        Record an entry stamp for a crew member.

        Args:
            crew_member: Crew member name
            country_code: Country code
            country_name: Country name
            port_of_entry: Port/airport of entry
            entry_date: Date of entry
            visa_type: Type of entry permission
            max_stay_days: Maximum allowed stay
            stamp_number: Stamp or reference number

        Returns:
            Created EntryStamp
        """
        if crew_member not in self._crew_status:
            raise ValueError(f"Crew member not found: {crew_member}")

        stamp = EntryStamp(
            country_code=country_code.upper(),
            country_name=country_name,
            port_of_entry=port_of_entry,
            entry_date=entry_date,
            visa_type=visa_type,
            max_stay_days=max_stay_days,
            stamp_number=stamp_number,
        )

        self._crew_status[crew_member].entry_stamps.append(stamp)

        # Update Schengen tracking if applicable
        schengen_countries = [
            'AT', 'BE', 'CZ', 'DK', 'EE', 'FI', 'FR', 'DE', 'GR', 'HU',
            'IS', 'IT', 'LV', 'LI', 'LT', 'LU', 'MT', 'NL', 'NO', 'PL',
            'PT', 'SK', 'SI', 'ES', 'SE', 'CH'
        ]
        if country_code.upper() in schengen_countries:
            status = self._crew_status[crew_member]
            if not status.schengen_window_start:
                status.schengen_window_start = entry_date

        self.save_data()
        return stamp

    def record_exit(
        self,
        crew_member: str,
        country_code: str,
        exit_date: date,
    ) -> Optional[EntryStamp]:
        """
        Record an exit from a country.

        Args:
            crew_member: Crew member name
            country_code: Country code
            exit_date: Date of exit

        Returns:
            Updated EntryStamp or None if not found
        """
        if crew_member not in self._crew_status:
            raise ValueError(f"Crew member not found: {crew_member}")

        status = self._crew_status[crew_member]

        # Find the most recent entry for this country
        for stamp in reversed(status.entry_stamps):
            if stamp.country_code == country_code.upper() and not stamp.exit_date:
                stamp.exit_date = exit_date

                # Update Schengen days used
                schengen_countries = [
                    'AT', 'BE', 'CZ', 'DK', 'EE', 'FI', 'FR', 'DE', 'GR', 'HU',
                    'IS', 'IT', 'LV', 'LI', 'LT', 'LU', 'MT', 'NL', 'NO', 'PL',
                    'PT', 'SK', 'SI', 'ES', 'SE', 'CH'
                ]
                if country_code.upper() in schengen_countries:
                    status.schengen_days_used += stamp.days_in_country

                self.save_data()
                return stamp

        return None

    def get_crew_status(self, crew_member: str) -> Optional[VisaStatus]:
        """
        Get visa status for a crew member.

        Args:
            crew_member: Crew member name

        Returns:
            VisaStatus or None if not found
        """
        return self._crew_status.get(crew_member)

    def get_all_crew_status(self) -> List[VisaStatus]:
        """Get status for all crew members."""
        return list(self._crew_status.values())

    def calculate_days_remaining(
        self,
        crew_member: str,
        country_code: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Calculate remaining days in current country.

        Args:
            crew_member: Crew member name
            country_code: Optional specific country (uses current if not specified)

        Returns:
            Dictionary with days calculation
        """
        status = self._crew_status.get(crew_member)
        if not status:
            return {'error': f"Crew member not found: {crew_member}"}

        entry = None
        if country_code:
            for stamp in reversed(status.entry_stamps):
                if stamp.country_code == country_code.upper() and not stamp.exit_date:
                    entry = stamp
                    break
        else:
            entry = status.current_entry

        if not entry:
            return {'error': "No active entry found"}

        return {
            'crew_member': crew_member,
            'country': entry.country_name,
            'entry_date': entry.entry_date.isoformat(),
            'max_stay_days': entry.max_stay_days,
            'days_spent': entry.days_in_country,
            'days_remaining': entry.days_remaining,
            'must_leave_by': entry.must_leave_by.isoformat(),
            'is_overstay': entry.is_overstay,
        }

    def get_overstay_warnings(self, days_ahead: int = 30) -> List[OverstayWarning]:
        """
        Get warnings for upcoming or current overstays.

        Args:
            days_ahead: Days ahead to check for warnings

        Returns:
            List of OverstayWarning objects
        """
        warnings = []

        for status in self._crew_status.values():
            entry = status.current_entry
            if not entry:
                continue

            days_remaining = entry.days_remaining
            is_overstay = entry.is_overstay

            # Determine severity
            if is_overstay:
                severity = "overstay"
                message = f"OVERSTAY by {abs(days_remaining)} days!"
                action = "Leave immediately and seek legal advice"
            elif days_remaining <= 7:
                severity = "critical"
                message = f"Must leave within {days_remaining} days"
                action = "Plan immediate departure"
            elif days_remaining <= 14:
                severity = "warning"
                message = f"{days_remaining} days remaining in {entry.country_name}"
                action = "Finalize departure plans"
            elif days_remaining <= days_ahead:
                severity = "info"
                message = f"{days_remaining} days remaining in {entry.country_name}"
                action = "Consider departure timeline"
            else:
                continue  # No warning needed

            warnings.append(OverstayWarning(
                crew_member=status.crew_member,
                country_code=entry.country_code,
                country_name=entry.country_name,
                entry_date=entry.entry_date,
                max_stay_date=entry.must_leave_by,
                days_remaining=days_remaining,
                is_overstay=is_overstay,
                severity=severity,
                message=message,
                action_required=action,
            ))

        # Sort by urgency (overstays first, then by days remaining)
        warnings.sort(key=lambda w: (not w.is_overstay, w.days_remaining))
        return warnings

    def calculate_schengen_days(self, crew_member: str) -> Dict[str, Any]:
        """
        Calculate Schengen 90/180 rule status.

        The rule: Maximum 90 days within any 180-day period.

        Args:
            crew_member: Crew member name

        Returns:
            Dictionary with Schengen calculations
        """
        status = self._crew_status.get(crew_member)
        if not status:
            return {'error': f"Crew member not found: {crew_member}"}

        schengen_countries = {
            'AT', 'BE', 'CZ', 'DK', 'EE', 'FI', 'FR', 'DE', 'GR', 'HU',
            'IS', 'IT', 'LV', 'LI', 'LT', 'LU', 'MT', 'NL', 'NO', 'PL',
            'PT', 'SK', 'SI', 'ES', 'SE', 'CH'
        }

        # Calculate days in Schengen within last 180 days
        today = date.today()
        window_start = today - timedelta(days=179)

        total_days = 0
        entries_in_window = []

        for stamp in status.entry_stamps:
            if stamp.country_code not in schengen_countries:
                continue

            entry = max(stamp.entry_date, window_start)
            exit_date = stamp.exit_date or today

            if entry > today:
                continue
            if exit_date < window_start:
                continue

            exit_in_window = min(exit_date, today)
            days = (exit_in_window - entry).days + 1
            total_days += days
            entries_in_window.append({
                'country': stamp.country_name,
                'entry': stamp.entry_date.isoformat(),
                'exit': stamp.exit_date.isoformat() if stamp.exit_date else 'current',
                'days_counted': days,
            })

        days_available = 90 - total_days
        can_stay_until = None

        if days_available > 0:
            # Calculate how long they can stay
            can_stay_until = today + timedelta(days=days_available - 1)

        return {
            'crew_member': crew_member,
            'window_start': window_start.isoformat(),
            'window_end': today.isoformat(),
            'days_used': total_days,
            'days_available': max(0, days_available),
            'max_days': 90,
            'is_exceeded': total_days > 90,
            'can_stay_until': can_stay_until.isoformat() if can_stay_until else None,
            'entries': entries_in_window,
        }

    def get_entry_history(
        self,
        crew_member: str,
        country_code: Optional[str] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """
        Get entry history for a crew member.

        Args:
            crew_member: Crew member name
            country_code: Optional filter by country
            limit: Maximum entries to return

        Returns:
            List of entry stamp dictionaries
        """
        status = self._crew_status.get(crew_member)
        if not status:
            return []

        stamps = status.entry_stamps
        if country_code:
            stamps = [s for s in stamps if s.country_code == country_code.upper()]

        # Sort by entry date descending
        stamps = sorted(stamps, key=lambda s: s.entry_date, reverse=True)[:limit]

        return [stamp.to_dict() for stamp in stamps]

    def add_visa_requirement(self, requirement: VisaRequirement) -> None:
        """
        Add or update a visa requirement.

        Args:
            requirement: VisaRequirement to add
        """
        nat = requirement.nationality.upper()
        dest = requirement.destination.upper()

        if nat not in self._requirements:
            self._requirements[nat] = {}
        self._requirements[nat][dest] = requirement

        # Save to file
        req_path = self.data_path / "visa_requirements" / f"{nat}.json"
        req_path.parent.mkdir(parents=True, exist_ok=True)

        data = {
            dest: req.to_dict()
            for dest, req in self._requirements[nat].items()
        }
        req_path.write_text(json.dumps(data, indent=2))

        logger.info(f"Added visa requirement: {nat} -> {dest}")
