"""
Port Clearance Helper for OpenHelm

Country-specific requirements, crew list generation, forms templates,
Q flag protocols, agent contacts, and fees database.
"""

import json
import logging
from pathlib import Path
from datetime import datetime, date
from typing import Any, Dict, List, Optional, Union
from dataclasses import dataclass, field, asdict
from enum import Enum

logger = logging.getLogger(__name__)


class FormType(Enum):
    """Types of clearance forms."""
    CUSTOMS_DECLARATION = "customs_declaration"
    IMMIGRATION_ARRIVAL = "immigration_arrival"
    IMMIGRATION_DEPARTURE = "immigration_departure"
    CREW_LIST = "crew_list"
    STORES_LIST = "stores_list"
    HEALTH_DECLARATION = "health_declaration"
    WEAPONS_DECLARATION = "weapons_declaration"
    ANIMALS_DECLARATION = "animals_declaration"
    ZARPE = "zarpe"  # Cruising permit (Latin America)
    DERATISATION = "deratisation"
    PORT_CLEARANCE = "port_clearance"


@dataclass
class QFlagProtocol:
    """Q (quarantine) flag protocol for a country."""
    country_code: str
    country_name: str
    q_flag_required: bool = True
    fly_until_cleared: bool = True
    night_arrival_allowed: bool = False
    weekend_arrival_allowed: bool = True
    holiday_surcharge: bool = False
    overtime_hours: str = ""  # e.g., "After 1600 or before 0800"
    vhf_channel: Optional[int] = None
    call_ahead_required: bool = False
    call_ahead_hours: int = 0
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


@dataclass
class ClearanceRequirement:
    """Requirements for clearing into a country."""
    country_code: str
    country_name: str
    region: str  # Caribbean, Mediterranean, etc.

    # Documents required
    required_documents: List[str] = field(default_factory=list)
    optional_documents: List[str] = field(default_factory=list)

    # Process info
    clearance_ports: List[str] = field(default_factory=list)
    typical_duration_hours: float = 2.0
    advance_notice_hours: int = 0

    # Forms
    forms_required: List[FormType] = field(default_factory=list)
    forms_copies: Dict[str, int] = field(default_factory=dict)  # form -> number of copies

    # Fees
    fees: Dict[str, float] = field(default_factory=dict)
    currency: str = "USD"
    payment_methods: List[str] = field(default_factory=list)

    # Rules
    q_flag: Optional[QFlagProtocol] = None
    max_stay_days: Optional[int] = None
    visa_on_arrival: bool = False
    visa_on_arrival_nationalities: List[str] = field(default_factory=list)
    restricted_nationalities: List[str] = field(default_factory=list)

    # Practical info
    tips: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    useful_phrases: Dict[str, str] = field(default_factory=dict)

    last_updated: datetime = field(default_factory=datetime.now)
    source: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        data = asdict(self)
        data['forms_required'] = [f.value for f in self.forms_required]
        data['q_flag'] = self.q_flag.to_dict() if self.q_flag else None
        data['last_updated'] = self.last_updated.isoformat()
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ClearanceRequirement':
        """Create from dictionary."""
        data = data.copy()
        data['forms_required'] = [FormType(f) for f in data.get('forms_required', [])]
        if data.get('q_flag'):
            data['q_flag'] = QFlagProtocol(**data['q_flag'])
        if data.get('last_updated'):
            data['last_updated'] = datetime.fromisoformat(data['last_updated'])
        return cls(**data)


@dataclass
class PortAgent:
    """Port agent or clearance service contact."""
    name: str
    port: str
    country_code: str
    services: List[str] = field(default_factory=list)
    phone: str = ""
    email: str = ""
    vhf_channel: Optional[int] = None
    whatsapp: str = ""
    website: str = ""
    address: str = ""
    languages: List[str] = field(default_factory=list)
    fees_estimated: Dict[str, float] = field(default_factory=dict)
    rating: Optional[float] = None  # 1-5 stars
    notes: str = ""
    recommended: bool = False
    last_verified: Optional[date] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        data['last_verified'] = self.last_verified.isoformat() if self.last_verified else None
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'PortAgent':
        """Create from dictionary."""
        data = data.copy()
        if data.get('last_verified'):
            data['last_verified'] = date.fromisoformat(data['last_verified'])
        return cls(**data)


@dataclass
class CrewMember:
    """Crew member information for crew lists."""
    full_name: str
    nationality: str
    passport_number: str
    passport_expiry: date
    date_of_birth: date
    place_of_birth: str
    gender: str
    rank: str = "Crew"
    visa_number: Optional[str] = None
    previous_port: str = ""
    embarked_port: str = ""
    embarked_date: Optional[date] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'full_name': self.full_name,
            'nationality': self.nationality,
            'passport_number': self.passport_number,
            'passport_expiry': self.passport_expiry.isoformat(),
            'date_of_birth': self.date_of_birth.isoformat(),
            'place_of_birth': self.place_of_birth,
            'gender': self.gender,
            'rank': self.rank,
            'visa_number': self.visa_number,
            'previous_port': self.previous_port,
            'embarked_port': self.embarked_port,
            'embarked_date': self.embarked_date.isoformat() if self.embarked_date else None,
        }


@dataclass
class VesselInfo:
    """Vessel information for clearance forms."""
    name: str
    flag: str
    registration_number: str
    registration_port: str
    call_sign: str
    mmsi: str = ""
    vessel_type: str = "Sailing Yacht"
    gross_tonnage: float = 0
    length_meters: float = 0
    beam_meters: float = 0
    draft_meters: float = 0
    year_built: int = 0
    hull_material: str = ""
    engine_type: str = ""
    owner_name: str = ""
    owner_address: str = ""
    insurance_company: str = ""
    insurance_policy: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


class CrewListGenerator:
    """
    Generate crew lists and related forms for port clearance.
    """

    def __init__(
        self,
        vessel: VesselInfo,
        crew: List[CrewMember],
    ):
        """
        Initialize crew list generator.

        Args:
            vessel: Vessel information
            crew: List of crew members
        """
        self.vessel = vessel
        self.crew = crew

    def generate_crew_list(
        self,
        arrival_port: str,
        arrival_country: str,
        departure_port: str,
        departure_country: str,
        arrival_date: date,
        format_type: str = "standard"
    ) -> Dict[str, Any]:
        """
        Generate a crew list in specified format.

        Args:
            arrival_port: Port of arrival
            arrival_country: Country of arrival
            departure_port: Previous port
            departure_country: Previous country
            arrival_date: Date of arrival
            format_type: Format (standard, impa, caribbean, etc.)

        Returns:
            Dictionary with crew list data
        """
        return {
            'generated_at': datetime.now().isoformat(),
            'format': format_type,
            'vessel': self.vessel.to_dict(),
            'voyage': {
                'arrival_port': arrival_port,
                'arrival_country': arrival_country,
                'arrival_date': arrival_date.isoformat(),
                'departure_port': departure_port,
                'departure_country': departure_country,
            },
            'crew_count': len(self.crew),
            'crew': [member.to_dict() for member in self.crew],
        }

    def generate_customs_declaration(
        self,
        arrival_port: str,
        stores: Dict[str, Any] = None,
        firearms: List[Dict[str, Any]] = None,
        animals: List[Dict[str, Any]] = None,
        currency_amounts: Dict[str, float] = None,
    ) -> Dict[str, Any]:
        """
        Generate customs declaration form data.

        Args:
            arrival_port: Port of arrival
            stores: Ship's stores (alcohol, tobacco, etc.)
            firearms: List of firearms/weapons on board
            animals: List of animals on board
            currency_amounts: Currency amounts being carried

        Returns:
            Dictionary with customs declaration data
        """
        return {
            'generated_at': datetime.now().isoformat(),
            'vessel': self.vessel.to_dict(),
            'arrival_port': arrival_port,
            'stores': stores or {
                'alcohol_liters': 0,
                'tobacco_cigarettes': 0,
                'tobacco_cigars': 0,
                'other_stores': [],
            },
            'firearms': firearms or [],
            'animals': animals or [],
            'currency': currency_amounts or {},
            'declaration': "I hereby declare that the above information is true and complete.",
        }

    def generate_health_declaration(
        self,
        last_ports: List[Dict[str, Any]] = None,
        illness_on_board: bool = False,
        illness_details: str = "",
    ) -> Dict[str, Any]:
        """
        Generate maritime health declaration.

        Args:
            last_ports: List of last ports visited with dates
            illness_on_board: Whether there's illness on board
            illness_details: Details of any illness

        Returns:
            Dictionary with health declaration data
        """
        return {
            'generated_at': datetime.now().isoformat(),
            'vessel': {
                'name': self.vessel.name,
                'flag': self.vessel.flag,
                'call_sign': self.vessel.call_sign,
            },
            'crew_count': len(self.crew),
            'last_ports': last_ports or [],
            'health_status': {
                'illness_on_board': illness_on_board,
                'illness_details': illness_details,
                'deaths_during_voyage': False,
                'stowaways_found': False,
            },
            'declaration': "I declare that the health particulars in this declaration are true.",
        }


class PortClearanceHelper:
    """
    Helper for port clearance procedures with country-specific requirements.

    Features:
    - Country-specific requirements database
    - Crew list and forms generation
    - Q flag protocols
    - Port agent contacts
    - Fees estimation
    """

    def __init__(self, data_path: Union[str, Path]):
        """
        Initialize port clearance helper.

        Args:
            data_path: Path to clearance data directory
        """
        self.data_path = Path(data_path)
        self._requirements: Dict[str, ClearanceRequirement] = {}
        self._agents: Dict[str, List[PortAgent]] = {}
        self._load_data()

    def _load_data(self) -> None:
        """Load clearance data from JSON files."""
        # Load requirements
        req_path = self.data_path / "requirements"
        if req_path.exists():
            for file in req_path.glob("*.json"):
                try:
                    data = json.loads(file.read_text())
                    for country_code, req_data in data.items():
                        self._requirements[country_code] = ClearanceRequirement.from_dict(req_data)
                except Exception as e:
                    logger.error(f"Error loading {file}: {e}")

        # Load agents
        agents_path = self.data_path / "agents"
        if agents_path.exists():
            for file in agents_path.glob("*.json"):
                try:
                    data = json.loads(file.read_text())
                    for port, agents_data in data.items():
                        self._agents[port] = [
                            PortAgent.from_dict(a) for a in agents_data
                        ]
                except Exception as e:
                    logger.error(f"Error loading {file}: {e}")

        logger.info(
            f"Loaded requirements for {len(self._requirements)} countries, "
            f"agents for {len(self._agents)} ports"
        )

    def get_requirements(self, country_code: str) -> Optional[ClearanceRequirement]:
        """
        Get clearance requirements for a country.

        Args:
            country_code: ISO 2-letter country code

        Returns:
            ClearanceRequirement or None if not found
        """
        return self._requirements.get(country_code.upper())

    def get_requirements_by_region(self, region: str) -> List[ClearanceRequirement]:
        """
        Get all requirements for a region.

        Args:
            region: Region name (Caribbean, Mediterranean, etc.)

        Returns:
            List of ClearanceRequirement objects
        """
        return [
            req for req in self._requirements.values()
            if req.region.lower() == region.lower()
        ]

    def get_agents(
        self,
        port: Optional[str] = None,
        country_code: Optional[str] = None,
        recommended_only: bool = False,
    ) -> List[PortAgent]:
        """
        Get port agents/services.

        Args:
            port: Port name
            country_code: Country code
            recommended_only: Only return recommended agents

        Returns:
            List of PortAgent objects
        """
        results = []

        if port:
            agents = self._agents.get(port.lower(), [])
            if recommended_only:
                agents = [a for a in agents if a.recommended]
            results.extend(agents)

        elif country_code:
            for port_name, agents in self._agents.items():
                for agent in agents:
                    if agent.country_code.upper() == country_code.upper():
                        if not recommended_only or agent.recommended:
                            results.append(agent)

        return results

    def estimate_fees(
        self,
        country_code: str,
        vessel_length: float,
        crew_count: int,
        is_weekend: bool = False,
        is_overtime: bool = False,
    ) -> Dict[str, Any]:
        """
        Estimate clearance fees for a country.

        Args:
            country_code: ISO 2-letter country code
            vessel_length: Vessel length in meters
            crew_count: Number of crew
            is_weekend: Arriving on weekend
            is_overtime: Arriving during overtime hours

        Returns:
            Dictionary with fee estimates
        """
        req = self.get_requirements(country_code)
        if not req:
            return {'error': f'No data for country: {country_code}'}

        fees = req.fees.copy()
        total = sum(fees.values())

        # Apply multipliers
        multiplier = 1.0
        if is_weekend and req.q_flag and req.q_flag.holiday_surcharge:
            multiplier += 0.5
        if is_overtime:
            multiplier += 0.5

        return {
            'country': req.country_name,
            'currency': req.currency,
            'base_fees': fees,
            'multiplier': multiplier,
            'estimated_total': total * multiplier,
            'payment_methods': req.payment_methods,
            'notes': "Fees are estimates and may vary",
        }

    def get_clearance_checklist(
        self,
        country_code: str,
        vessel: VesselInfo,
        crew: List[CrewMember],
    ) -> Dict[str, Any]:
        """
        Generate a clearance checklist for a specific country.

        Args:
            country_code: ISO 2-letter country code
            vessel: Vessel information
            crew: List of crew members

        Returns:
            Dictionary with checklist items and status
        """
        req = self.get_requirements(country_code)
        if not req:
            return {'error': f'No data for country: {country_code}'}

        # Document checklist
        doc_checklist = []
        for doc in req.required_documents:
            doc_checklist.append({
                'document': doc,
                'required': True,
                'copies': req.forms_copies.get(doc, 1),
            })
        for doc in req.optional_documents:
            doc_checklist.append({
                'document': doc,
                'required': False,
                'copies': req.forms_copies.get(doc, 1),
            })

        # Crew document status
        crew_status = []
        today = date.today()
        for member in crew:
            days_until_expiry = (member.passport_expiry - today).days
            crew_status.append({
                'name': member.full_name,
                'nationality': member.nationality,
                'passport_valid': days_until_expiry > 180,
                'passport_days_remaining': days_until_expiry,
                'needs_visa': member.nationality not in req.visa_on_arrival_nationalities,
            })

        return {
            'country': req.country_name,
            'region': req.region,
            'clearance_ports': req.clearance_ports,
            'documents': doc_checklist,
            'forms_required': [f.value for f in req.forms_required],
            'crew_status': crew_status,
            'q_flag_protocol': req.q_flag.to_dict() if req.q_flag else None,
            'typical_duration': f"{req.typical_duration_hours} hours",
            'max_stay': f"{req.max_stay_days} days" if req.max_stay_days else "No limit specified",
            'tips': req.tips,
            'warnings': req.warnings,
        }

    def get_q_flag_protocol(self, country_code: str) -> Optional[QFlagProtocol]:
        """
        Get Q flag protocol for a country.

        Args:
            country_code: ISO 2-letter country code

        Returns:
            QFlagProtocol or None
        """
        req = self.get_requirements(country_code)
        return req.q_flag if req else None

    def search_clearance_ports(
        self,
        query: str,
        region: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search for clearance ports.

        Args:
            query: Search query
            region: Optional region filter

        Returns:
            List of matching ports with country info
        """
        results = []
        query_lower = query.lower()

        for req in self._requirements.values():
            if region and req.region.lower() != region.lower():
                continue

            for port in req.clearance_ports:
                if query_lower in port.lower():
                    results.append({
                        'port': port,
                        'country': req.country_name,
                        'country_code': req.country_code,
                        'region': req.region,
                    })

        return results

    def add_requirement(self, requirement: ClearanceRequirement) -> None:
        """
        Add or update a clearance requirement.

        Args:
            requirement: ClearanceRequirement to add
        """
        self._requirements[requirement.country_code] = requirement
        logger.info(f"Added/updated requirement for {requirement.country_name}")

    def add_agent(self, agent: PortAgent) -> None:
        """
        Add a port agent.

        Args:
            agent: PortAgent to add
        """
        port_key = agent.port.lower()
        if port_key not in self._agents:
            self._agents[port_key] = []
        self._agents[port_key].append(agent)
        logger.info(f"Added agent {agent.name} for port {agent.port}")

    def save_data(self) -> None:
        """Save clearance data to JSON files."""
        # Group requirements by region
        by_region: Dict[str, Dict[str, Any]] = {}
        for code, req in self._requirements.items():
            region = req.region.lower().replace(" ", "_")
            if region not in by_region:
                by_region[region] = {}
            by_region[region][code] = req.to_dict()

        # Save requirements
        req_path = self.data_path / "requirements"
        req_path.mkdir(parents=True, exist_ok=True)
        for region, data in by_region.items():
            file_path = req_path / f"{region}.json"
            file_path.write_text(json.dumps(data, indent=2))

        # Save agents by region
        agents_path = self.data_path / "agents"
        agents_path.mkdir(parents=True, exist_ok=True)
        agents_by_country: Dict[str, Dict[str, List]] = {}
        for port, agents in self._agents.items():
            for agent in agents:
                country = agent.country_code.lower()
                if country not in agents_by_country:
                    agents_by_country[country] = {}
                if port not in agents_by_country[country]:
                    agents_by_country[country][port] = []
                agents_by_country[country][port].append(agent.to_dict())

        for country, ports in agents_by_country.items():
            file_path = agents_path / f"{country}.json"
            file_path.write_text(json.dumps(ports, indent=2))

        logger.info("Clearance data saved")

    def get_all_countries(self) -> List[Dict[str, str]]:
        """
        Get list of all countries with data.

        Returns:
            List of country info dictionaries
        """
        return [
            {
                'code': req.country_code,
                'name': req.country_name,
                'region': req.region,
            }
            for req in self._requirements.values()
        ]
