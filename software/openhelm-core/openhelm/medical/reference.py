"""
Medical Reference - Offline medical database for offshore sailing.

Based on:
- WHO International Medical Guide for Ships (3rd edition)
- Maritime medical protocols
- Remote/wilderness medicine guidelines
"""

import json
import logging
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class Severity(Enum):
    """Medical condition severity levels."""
    MINOR = "minor"              # Self-care, no urgency
    MODERATE = "moderate"        # Needs attention, not urgent
    SERIOUS = "serious"          # Needs prompt treatment
    CRITICAL = "critical"        # Life-threatening, immediate action
    EMERGENCY = "emergency"      # Call for evacuation immediately


class BodySystem(Enum):
    """Body system categories."""
    CARDIOVASCULAR = "cardiovascular"
    RESPIRATORY = "respiratory"
    GASTROINTESTINAL = "gastrointestinal"
    NEUROLOGICAL = "neurological"
    MUSCULOSKELETAL = "musculoskeletal"
    SKIN = "skin"
    EYES = "eyes"
    EARS_NOSE_THROAT = "ent"
    UROLOGICAL = "urological"
    INFECTIOUS = "infectious"
    TRAUMA = "trauma"
    ENVIRONMENTAL = "environmental"
    PSYCHOLOGICAL = "psychological"
    DENTAL = "dental"


@dataclass
class Treatment:
    """Treatment protocol."""
    name: str
    description: str
    steps: List[str]
    medications: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    when_to_evacuate: Optional[str] = None


@dataclass
class MedicalCondition:
    """Medical condition with symptoms and treatment."""
    id: str
    name: str
    description: str
    system: BodySystem
    severity: Severity
    symptoms: List[str]
    causes: List[str]
    assessment: List[str]
    treatments: List[Treatment]
    prevention: List[str]
    maritime_specific: bool = False
    keywords: List[str] = field(default_factory=list)


class MedicalReference:
    """
    Comprehensive offshore medical reference.

    Provides searchable database of conditions, symptoms,
    and treatment protocols for use when professional
    medical help is not available.
    """

    def __init__(self, data_path: str = "/var/lib/openhelm/medical"):
        self.data_path = Path(data_path)
        self.conditions: Dict[str, MedicalCondition] = {}
        self._symptom_index: Dict[str, List[str]] = {}
        self._keyword_index: Dict[str, List[str]] = {}

    async def initialize(self):
        """Load medical database."""
        await self._load_builtin_conditions()
        await self._load_custom_conditions()
        self._build_indices()
        logger.info(f"Medical reference loaded: {len(self.conditions)} conditions")

    async def _load_builtin_conditions(self):
        """Load built-in maritime medical conditions."""
        # Common maritime conditions
        conditions = [
            MedicalCondition(
                id="seasickness",
                name="Seasickness (Motion Sickness)",
                description="Nausea and disorientation caused by motion at sea",
                system=BodySystem.NEUROLOGICAL,
                severity=Severity.MINOR,
                symptoms=[
                    "Nausea", "Vomiting", "Dizziness", "Sweating",
                    "Pale skin", "Fatigue", "Loss of appetite"
                ],
                causes=["Conflicting motion signals to brain", "Rough seas", "Below deck activities"],
                assessment=[
                    "Ask about onset and duration",
                    "Check for dehydration signs",
                    "Rule out other causes (head injury, poisoning)"
                ],
                treatments=[
                    Treatment(
                        name="Initial management",
                        description="First-line treatment for seasickness",
                        steps=[
                            "Move patient to fresh air on deck",
                            "Have them look at the horizon",
                            "Keep them in center of boat where motion is least",
                            "Encourage small sips of water",
                            "Avoid strong smells and greasy foods"
                        ],
                        medications=["Dramamine (dimenhydrinate)", "Stugeron (cinnarizine)", "Scopolamine patch"],
                        warnings=["Can cause drowsiness", "Don't operate vessel if sedated"]
                    )
                ],
                prevention=[
                    "Take medication before departure",
                    "Stay on deck, watch horizon",
                    "Avoid alcohol and heavy meals before sailing",
                    "Stay hydrated",
                    "Get adequate sleep before passage"
                ],
                maritime_specific=True,
                keywords=["mal de mer", "motion", "nausea", "vomiting", "dizzy"]
            ),
            MedicalCondition(
                id="hypothermia",
                name="Hypothermia",
                description="Dangerous drop in core body temperature",
                system=BodySystem.ENVIRONMENTAL,
                severity=Severity.CRITICAL,
                symptoms=[
                    "Shivering (stops in severe cases)",
                    "Confusion",
                    "Slurred speech",
                    "Drowsiness",
                    "Weak pulse",
                    "Slow breathing",
                    "Loss of coordination"
                ],
                causes=["Cold water immersion", "Wet clothing in wind", "Prolonged cold exposure"],
                assessment=[
                    "Check responsiveness",
                    "Assess breathing and pulse",
                    "Estimate core temperature if possible",
                    "Mild: 32-35°C, Moderate: 28-32°C, Severe: <28°C"
                ],
                treatments=[
                    Treatment(
                        name="Field rewarming",
                        description="Gradual rewarming protocol",
                        steps=[
                            "Remove wet clothing, handle gently",
                            "Insulate from cold surface",
                            "Apply heat packs to neck, armpits, groin",
                            "Cover head and neck",
                            "Give warm sweet drinks if conscious",
                            "Monitor breathing continuously"
                        ],
                        warnings=[
                            "NEVER rub extremities",
                            "NEVER give alcohol",
                            "NEVER put in hot bath (can cause cardiac arrest)",
                            "Handle gently - rough handling can trigger cardiac arrest"
                        ],
                        when_to_evacuate="All moderate to severe cases - unconscious, not shivering, temp <32°C"
                    )
                ],
                prevention=[
                    "Proper foul weather gear",
                    "Stay dry",
                    "Regular hot drinks on watch",
                    "Safety harness to prevent MOB"
                ],
                maritime_specific=True,
                keywords=["cold", "freezing", "immersion", "shivering", "core temperature"]
            ),
            MedicalCondition(
                id="heatstroke",
                name="Heat Stroke",
                description="Life-threatening overheating of the body",
                system=BodySystem.ENVIRONMENTAL,
                severity=Severity.EMERGENCY,
                symptoms=[
                    "High body temperature (>40°C)",
                    "Altered mental state",
                    "Hot, dry skin (no sweating)",
                    "Rapid pulse",
                    "Headache",
                    "Nausea",
                    "Seizures possible"
                ],
                causes=["Prolonged sun exposure", "Dehydration", "Heavy physical work in heat"],
                assessment=[
                    "Check temperature",
                    "Assess mental status",
                    "Check skin - hot and dry is serious"
                ],
                treatments=[
                    Treatment(
                        name="Rapid cooling",
                        description="Emergency cooling protocol",
                        steps=[
                            "Move to shade immediately",
                            "Remove excess clothing",
                            "Immerse in cool water if possible",
                            "Apply ice packs to neck, armpits, groin",
                            "Fan continuously",
                            "Give cool fluids if conscious"
                        ],
                        warnings=["This is a medical emergency", "Do not delay cooling"],
                        when_to_evacuate="ALL cases of heat stroke require medical evaluation"
                    )
                ],
                prevention=[
                    "Stay hydrated",
                    "Wear hat and light clothing",
                    "Take breaks in shade",
                    "Acclimatize gradually"
                ],
                maritime_specific=True,
                keywords=["heat", "sun", "dehydration", "hot", "temperature"]
            ),
            MedicalCondition(
                id="cuts_lacerations",
                name="Cuts and Lacerations",
                description="Open wounds from sharp objects",
                system=BodySystem.TRAUMA,
                severity=Severity.MODERATE,
                symptoms=["Bleeding", "Pain", "Wound visible"],
                causes=["Sharp edges on boat", "Tools", "Fishing gear", "Broken glass"],
                assessment=[
                    "Control bleeding first",
                    "Assess depth and length",
                    "Check for foreign objects",
                    "Assess tendon/nerve damage (movement, sensation)"
                ],
                treatments=[
                    Treatment(
                        name="Wound care",
                        description="Standard wound management",
                        steps=[
                            "Apply direct pressure to control bleeding",
                            "Clean wound with clean water or saline",
                            "Remove debris if visible and loose",
                            "Close with butterfly strips or sutures if trained",
                            "Apply sterile dressing",
                            "Monitor for infection signs"
                        ],
                        medications=["Antibiotic ointment", "Tetanus prophylaxis if available"],
                        warnings=[
                            "Seek evacuation for deep wounds",
                            "Face/hand wounds may need specialist care",
                            "Watch for infection: redness spreading, pus, fever"
                        ]
                    )
                ],
                prevention=[
                    "Wear gloves when handling lines",
                    "Keep sharp tools secured",
                    "Good lighting at night",
                    "Non-slip footwear"
                ],
                maritime_specific=True,
                keywords=["cut", "wound", "bleeding", "laceration", "gash"]
            ),
            MedicalCondition(
                id="fractures",
                name="Fractures",
                description="Broken bones",
                system=BodySystem.MUSCULOSKELETAL,
                severity=Severity.SERIOUS,
                symptoms=[
                    "Pain at injury site",
                    "Swelling",
                    "Deformity",
                    "Loss of function",
                    "Crepitus (grinding sensation)",
                    "Bruising"
                ],
                causes=["Falls", "Boom strike", "Heavy weather injuries"],
                assessment=[
                    "Check circulation below injury (pulse, color, sensation)",
                    "Assess for open fracture (bone visible)",
                    "Compare to uninjured side",
                    "Check for multiple injuries"
                ],
                treatments=[
                    Treatment(
                        name="Splinting",
                        description="Immobilization of suspected fracture",
                        steps=[
                            "Do not move if spine injury suspected",
                            "Control any bleeding first",
                            "Splint in position found",
                            "Immobilize joint above and below fracture",
                            "Apply cold packs wrapped in cloth",
                            "Elevate if possible",
                            "Check circulation every 15 minutes"
                        ],
                        medications=["Pain relief: Ibuprofen, Paracetamol, stronger if available"],
                        warnings=[
                            "Never try to realign obviously deformed limb",
                            "Open fractures need antibiotics",
                            "Spine/pelvis fractures: do not move patient"
                        ],
                        when_to_evacuate="All fractures need X-ray and proper treatment"
                    )
                ],
                prevention=[
                    "One hand for boat, one for yourself",
                    "Non-slip footwear",
                    "Safety harness in rough weather",
                    "Beware the boom"
                ],
                maritime_specific=True,
                keywords=["broken", "bone", "fracture", "crack", "snap"]
            ),
            MedicalCondition(
                id="burns",
                name="Burns",
                description="Thermal, chemical, or electrical burns",
                system=BodySystem.SKIN,
                severity=Severity.SERIOUS,
                symptoms=[
                    "Pain (may be absent in severe burns)",
                    "Redness",
                    "Blistering",
                    "Charred skin (severe)"
                ],
                causes=["Engine/exhaust contact", "Galley accidents", "Flares", "Electrical"],
                assessment=[
                    "Determine burn type",
                    "Estimate area using Rule of 9s",
                    "Assess depth: 1st (red), 2nd (blisters), 3rd (white/charred)",
                    "Check airway if face/smoke involved"
                ],
                treatments=[
                    Treatment(
                        name="Burn treatment",
                        description="Initial burn management",
                        steps=[
                            "Cool with running cool water for 20 minutes",
                            "Remove jewelry near burn (swelling will occur)",
                            "Do NOT pop blisters",
                            "Cover with cling film or clean non-fluffy dressing",
                            "Give pain relief",
                            "Keep patient warm (risk of hypothermia)"
                        ],
                        medications=["Pain relief", "Silvadene cream if available"],
                        warnings=[
                            "Never apply butter, oil, or ice",
                            "Face/hands/genitals are high priority",
                            "Burns >10% body area are serious"
                        ],
                        when_to_evacuate="Burns to face, hands, feet, genitals, or >10% body area"
                    )
                ],
                prevention=[
                    "Be careful in the galley",
                    "Secure hot drinks in rough weather",
                    "Know your fire extinguisher locations"
                ],
                maritime_specific=True,
                keywords=["burn", "scald", "fire", "hot", "thermal"]
            ),
            MedicalCondition(
                id="drowning",
                name="Drowning / Near-Drowning",
                description="Water aspiration emergency",
                system=BodySystem.RESPIRATORY,
                severity=Severity.EMERGENCY,
                symptoms=[
                    "Unconsciousness",
                    "Not breathing",
                    "Blue lips/skin",
                    "Coughing",
                    "Confusion"
                ],
                causes=["Man overboard", "Capsizing", "Wave knockdown"],
                assessment=[
                    "Scene safety first",
                    "Check responsiveness",
                    "Check breathing"
                ],
                treatments=[
                    Treatment(
                        name="Rescue breathing / CPR",
                        description="Emergency resuscitation",
                        steps=[
                            "Remove from water safely",
                            "Call mayday",
                            "If not breathing: start rescue breathing",
                            "If no pulse: start CPR (30:2 ratio)",
                            "Continue CPR until help arrives or exhaustion",
                            "Keep attempting - cold water drowning victims can survive long CPR"
                        ],
                        warnings=[
                            "Assume spinal injury if diving/surf accident",
                            "ALL near-drowning victims need hospital evaluation",
                            "Secondary drowning can occur hours later"
                        ],
                        when_to_evacuate="ALL drowning victims need immediate evacuation"
                    )
                ],
                prevention=[
                    "Safety harness on deck at night/rough weather",
                    "Lifejacket wear",
                    "MOB procedures practiced",
                    "AIS MOB beacon"
                ],
                maritime_specific=True,
                keywords=["drowning", "water", "MOB", "man overboard", "submersion"]
            ),
            MedicalCondition(
                id="dehydration",
                name="Dehydration",
                description="Insufficient fluid in the body",
                system=BodySystem.GASTROINTESTINAL,
                severity=Severity.MODERATE,
                symptoms=[
                    "Thirst",
                    "Dark urine",
                    "Dry mouth",
                    "Fatigue",
                    "Dizziness",
                    "Headache",
                    "Reduced urine output"
                ],
                causes=["Inadequate fluid intake", "Vomiting", "Diarrhea", "Heat", "Seasickness"],
                assessment=[
                    "Check urine color",
                    "Skin turgor test (pinch skin)",
                    "Mental status",
                    "Blood pressure if possible"
                ],
                treatments=[
                    Treatment(
                        name="Rehydration",
                        description="Oral rehydration protocol",
                        steps=[
                            "Give oral rehydration solution (ORS)",
                            "Or make: 1L water + 6 tsp sugar + 0.5 tsp salt",
                            "Small frequent sips",
                            "Avoid caffeine and alcohol",
                            "Monitor urine output and color"
                        ],
                        medications=["Oral rehydration salts"],
                        warnings=["Severe dehydration may need IV fluids"]
                    )
                ],
                prevention=[
                    "Drink before feeling thirsty",
                    "Monitor urine color",
                    "Extra fluids in hot weather",
                    "Replace fluids lost to seasickness"
                ],
                maritime_specific=True,
                keywords=["dehydration", "water", "fluid", "thirst", "dry"]
            ),
            MedicalCondition(
                id="jellyfish_sting",
                name="Jellyfish Sting",
                description="Envenomation from jellyfish tentacles",
                system=BodySystem.SKIN,
                severity=Severity.MODERATE,
                symptoms=[
                    "Immediate burning pain",
                    "Red welts",
                    "Itching",
                    "Swelling",
                    "Nausea (severe stings)"
                ],
                causes=["Swimming", "Snorkeling", "Handling anchor chain"],
                assessment=[
                    "Identify jellyfish if safe",
                    "Check for tentacle fragments",
                    "Watch for allergic reaction signs"
                ],
                treatments=[
                    Treatment(
                        name="Sting treatment",
                        description="Jellyfish sting first aid",
                        steps=[
                            "Rinse with seawater (NOT fresh water)",
                            "Remove tentacles with tweezers (not bare hands)",
                            "Apply vinegar for box jellyfish areas",
                            "Apply heat (hot water 45°C) for 20+ minutes",
                            "Take antihistamines for itching",
                            "Pain relief as needed"
                        ],
                        medications=["Antihistamines", "Hydrocortisone cream", "Pain relief"],
                        warnings=[
                            "Box jellyfish (tropics) can be fatal",
                            "Portuguese man-o-war: do NOT use vinegar",
                            "Watch for allergic reaction"
                        ],
                        when_to_evacuate="Box jellyfish sting, difficulty breathing, extensive stings"
                    )
                ],
                prevention=[
                    "Wear wetsuit/rash guard",
                    "Check water before swimming",
                    "Shuffle feet in shallows"
                ],
                maritime_specific=True,
                keywords=["jellyfish", "sting", "tentacle", "welts"]
            ),
            MedicalCondition(
                id="food_poisoning",
                name="Food Poisoning",
                description="Illness from contaminated food",
                system=BodySystem.GASTROINTESTINAL,
                severity=Severity.MODERATE,
                symptoms=[
                    "Nausea",
                    "Vomiting",
                    "Diarrhea",
                    "Abdominal cramps",
                    "Fever",
                    "Weakness"
                ],
                causes=["Improperly stored food", "Contaminated water", "Undercooked seafood"],
                assessment=[
                    "When did symptoms start?",
                    "What was eaten?",
                    "Are others affected?",
                    "Signs of dehydration?"
                ],
                treatments=[
                    Treatment(
                        name="Supportive care",
                        description="Managing food poisoning",
                        steps=[
                            "Rest the stomach - nothing by mouth for 1-2 hours",
                            "Then clear fluids: water, ORS, weak tea",
                            "Progress to bland foods: crackers, rice, toast",
                            "Maintain hydration",
                            "Avoid dairy, caffeine, alcohol"
                        ],
                        medications=[
                            "ORS for rehydration",
                            "Loperamide for diarrhea (NOT if fever/bloody stool)",
                            "Antibiotics for severe/prolonged cases"
                        ],
                        warnings=[
                            "Bloody diarrhea or high fever needs antibiotics",
                            "Fish poisoning (ciguatera) - avoid fish in tropical areas",
                            "Scombroid (histamine) - looks like allergic reaction"
                        ]
                    )
                ],
                prevention=[
                    "Proper food storage",
                    "Thorough cooking",
                    "Good galley hygiene",
                    "Safe water sources"
                ],
                maritime_specific=True,
                keywords=["food", "vomiting", "diarrhea", "stomach", "sick"]
            ),
        ]

        for condition in conditions:
            self.conditions[condition.id] = condition

    async def _load_custom_conditions(self):
        """Load additional conditions from data directory."""
        conditions_file = self.data_path / "conditions.json"
        if not conditions_file.exists():
            return

        try:
            with open(conditions_file) as f:
                data = json.load(f)
            # Parse and add custom conditions
        except Exception as e:
            logger.error(f"Failed to load custom conditions: {e}")

    def _build_indices(self):
        """Build search indices."""
        for cid, condition in self.conditions.items():
            # Index by symptoms
            for symptom in condition.symptoms:
                symptom_key = symptom.lower()
                if symptom_key not in self._symptom_index:
                    self._symptom_index[symptom_key] = []
                self._symptom_index[symptom_key].append(cid)

            # Index by keywords
            for keyword in condition.keywords:
                kw = keyword.lower()
                if kw not in self._keyword_index:
                    self._keyword_index[kw] = []
                self._keyword_index[kw].append(cid)

    def search(self, query: str) -> List[MedicalCondition]:
        """Search conditions by symptoms or keywords."""
        query = query.lower()
        matches = set()

        # Direct keyword match
        if query in self._keyword_index:
            matches.update(self._keyword_index[query])

        # Symptom match
        for symptom, cids in self._symptom_index.items():
            if query in symptom:
                matches.update(cids)

        # Partial match on condition names
        for cid, condition in self.conditions.items():
            if query in condition.name.lower():
                matches.add(cid)

        return [self.conditions[cid] for cid in matches]

    def get_condition(self, condition_id: str) -> Optional[MedicalCondition]:
        """Get specific condition by ID."""
        return self.conditions.get(condition_id)

    def get_by_system(self, system: BodySystem) -> List[MedicalCondition]:
        """Get all conditions for a body system."""
        return [c for c in self.conditions.values() if c.system == system]

    def get_by_severity(self, severity: Severity) -> List[MedicalCondition]:
        """Get all conditions of a severity level."""
        return [c for c in self.conditions.values() if c.severity == severity]

    def get_maritime_conditions(self) -> List[MedicalCondition]:
        """Get conditions specific to maritime environment."""
        return [c for c in self.conditions.values() if c.maritime_specific]
