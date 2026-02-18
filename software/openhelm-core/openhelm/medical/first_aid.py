"""
First Aid Protocols - Step-by-step emergency procedures.

Quick reference for emergency situations at sea.
"""

import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional

logger = logging.getLogger(__name__)


class EmergencyType(Enum):
    """Types of medical emergencies."""
    CARDIAC = "cardiac"
    RESPIRATORY = "respiratory"
    BLEEDING = "bleeding"
    CHOKING = "choking"
    DROWNING = "drowning"
    TRAUMA = "trauma"
    ALLERGIC = "allergic"
    POISONING = "poisoning"
    HEAT = "heat"
    COLD = "cold"


@dataclass
class EmergencyProtocol:
    """Emergency response protocol."""
    id: str
    name: str
    type: EmergencyType
    priority: int  # 1 = highest
    recognition: List[str]
    immediate_actions: List[str]
    detailed_steps: List[str]
    do_not: List[str]
    when_to_call_mayday: str
    equipment_needed: List[str] = field(default_factory=list)


class FirstAidGuide:
    """
    Quick reference first aid protocols.

    Designed for rapid access during emergencies.
    """

    def __init__(self):
        self.protocols: dict[str, EmergencyProtocol] = {}
        self._load_protocols()

    def _load_protocols(self):
        """Load emergency protocols."""
        protocols = [
            EmergencyProtocol(
                id="cpr",
                name="CPR - Cardiopulmonary Resuscitation",
                type=EmergencyType.CARDIAC,
                priority=1,
                recognition=[
                    "Unresponsive",
                    "Not breathing normally",
                    "No pulse (check carotid for 10 seconds max)"
                ],
                immediate_actions=[
                    "Call MAYDAY",
                    "Start chest compressions immediately",
                    "Send someone for AED if available"
                ],
                detailed_steps=[
                    "Place heel of hand on center of chest",
                    "Interlock fingers, arms straight",
                    "Push hard and fast: 5-6cm depth, 100-120/min",
                    "After 30 compressions, give 2 rescue breaths",
                    "Tilt head back, lift chin, seal mouth",
                    "Blow for 1 second, watch chest rise",
                    "Continue 30:2 until help or exhaustion",
                    "If AED available, follow voice prompts",
                    "Swap rescuers every 2 minutes if possible"
                ],
                do_not=[
                    "Don't stop to check for pulse often",
                    "Don't give up - cold water drowning can survive long CPR",
                    "Don't delay compressions"
                ],
                when_to_call_mayday="Immediately upon finding unresponsive person",
                equipment_needed=["AED if available", "Pocket mask", "Gloves"]
            ),
            EmergencyProtocol(
                id="choking",
                name="Choking - Airway Obstruction",
                type=EmergencyType.CHOKING,
                priority=1,
                recognition=[
                    "Cannot speak or cry out",
                    "Clutching throat",
                    "Turning blue",
                    "Making high-pitched sounds or silent"
                ],
                immediate_actions=[
                    "Ask: 'Are you choking?'",
                    "If can speak/cough - encourage coughing",
                    "If cannot speak - start back blows"
                ],
                detailed_steps=[
                    "Stand behind victim",
                    "Give 5 sharp back blows between shoulder blades",
                    "Check mouth - remove visible object only",
                    "If unsuccessful, give 5 abdominal thrusts:",
                    "  - Make fist, place above navel",
                    "  - Grasp with other hand",
                    "  - Pull sharply inward and upward",
                    "Alternate 5 back blows and 5 thrusts",
                    "If unconscious: begin CPR"
                ],
                do_not=[
                    "Don't do blind finger sweeps",
                    "Don't give abdominal thrusts to pregnant women (use chest thrusts)",
                    "Don't slap on back if person can cough"
                ],
                when_to_call_mayday="If victim becomes unconscious",
                equipment_needed=[]
            ),
            EmergencyProtocol(
                id="severe_bleeding",
                name="Severe Bleeding Control",
                type=EmergencyType.BLEEDING,
                priority=1,
                recognition=[
                    "Blood spurting or flowing rapidly",
                    "Blood soaking through bandages",
                    "Pool of blood forming",
                    "Patient becoming pale, cold, confused"
                ],
                immediate_actions=[
                    "Apply direct pressure immediately",
                    "Elevate wound above heart if possible",
                    "Call for help"
                ],
                detailed_steps=[
                    "Put on gloves if available",
                    "Apply direct pressure with clean cloth/bandage",
                    "Press HARD - do not release to check",
                    "If blood soaks through, add more dressing on top",
                    "For limbs: apply tourniquet if bleeding won't stop",
                    "  - 2 inches above wound, not on joint",
                    "  - Tighten until bleeding stops",
                    "  - Note time applied",
                    "Keep patient warm - treat for shock",
                    "Lie flat, elevate legs if possible"
                ],
                do_not=[
                    "Don't remove original dressing",
                    "Don't use tourniquet on head/neck/torso",
                    "Don't give food or drink"
                ],
                when_to_call_mayday="Any uncontrolled bleeding or signs of shock",
                equipment_needed=["Gloves", "Sterile dressings", "Tourniquet", "Blanket"]
            ),
            EmergencyProtocol(
                id="anaphylaxis",
                name="Anaphylaxis - Severe Allergic Reaction",
                type=EmergencyType.ALLERGIC,
                priority=1,
                recognition=[
                    "Difficulty breathing / wheezing",
                    "Swelling of face/throat",
                    "Widespread hives",
                    "Feeling of impending doom",
                    "Rapid pulse, low blood pressure"
                ],
                immediate_actions=[
                    "Give EpiPen immediately if available",
                    "Call MAYDAY",
                    "Position patient (sit up if breathing difficult, lie down if faint)"
                ],
                detailed_steps=[
                    "Remove trigger if possible (stinger, food)",
                    "EpiPen: remove safety cap, press firmly into outer thigh",
                    "Hold 10 seconds, massage area",
                    "Give antihistamines (Benadryl) if can swallow",
                    "Monitor breathing constantly",
                    "Second EpiPen after 5-15 min if no improvement",
                    "Be prepared to start CPR"
                ],
                do_not=[
                    "Don't wait to see if it gets worse",
                    "Don't leave patient alone",
                    "Don't give anything by mouth if unconscious"
                ],
                when_to_call_mayday="Immediately - this is life threatening",
                equipment_needed=["EpiPen", "Antihistamines", "Oxygen if available"]
            ),
            EmergencyProtocol(
                id="mob_recovery",
                name="MOB Recovery - Person in Water",
                type=EmergencyType.DROWNING,
                priority=1,
                recognition=[
                    "Person in water",
                    "May be conscious or unconscious",
                    "May be hypothermic"
                ],
                immediate_actions=[
                    "Shout 'Man Overboard!'",
                    "Throw flotation device",
                    "Point at person continuously",
                    "Press MOB button on GPS"
                ],
                detailed_steps=[
                    "Assign pointer - never lose sight",
                    "Activate MOB AIS beacon if available",
                    "Maneuver to recover - approach from downwind",
                    "Get victim aboard as quickly as possible",
                    "If unconscious: check breathing",
                    "Begin CPR if not breathing",
                    "If breathing: treat for hypothermia",
                    "Remove wet clothes, wrap in blankets",
                    "Handle gently - rough handling can cause cardiac arrest"
                ],
                do_not=[
                    "Don't let them swim to boat - bring boat to them",
                    "Don't give alcohol",
                    "Don't put in hot bath",
                    "Don't rub limbs vigorously"
                ],
                when_to_call_mayday="Immediately for any unconscious MOB or extended immersion",
                equipment_needed=[
                    "Life ring", "Throwable PFD", "Recovery device",
                    "Blankets", "AED"
                ]
            ),
            EmergencyProtocol(
                id="heat_stroke",
                name="Heat Stroke",
                type=EmergencyType.HEAT,
                priority=1,
                recognition=[
                    "High body temperature (>40°C)",
                    "Altered mental state / confusion",
                    "Hot, RED, DRY skin (not sweating)",
                    "Rapid pulse",
                    "Possible seizures"
                ],
                immediate_actions=[
                    "Move to shade/cool area",
                    "Start cooling immediately",
                    "Call MAYDAY - this is an emergency"
                ],
                detailed_steps=[
                    "Remove excess clothing",
                    "Cool by any means available:",
                    "  - Immerse in cool water if possible",
                    "  - Spray with water and fan",
                    "  - Apply ice packs to neck, armpits, groin",
                    "Monitor temperature if possible",
                    "Stop active cooling at 39°C to avoid overshoot",
                    "Give cool fluids if conscious and able to swallow",
                    "Be ready for seizures"
                ],
                do_not=[
                    "Don't give aspirin/paracetamol (won't help)",
                    "Don't delay cooling",
                    "Don't give ice water to drink"
                ],
                when_to_call_mayday="Immediately - heat stroke is life threatening",
                equipment_needed=["Water for cooling", "Ice packs", "Fan", "Thermometer"]
            ),
            EmergencyProtocol(
                id="hypothermia",
                name="Hypothermia - Severe Cold",
                type=EmergencyType.COLD,
                priority=1,
                recognition=[
                    "Shivering (absent in severe cases)",
                    "Confusion / drowsiness",
                    "Slurred speech",
                    "Slow pulse and breathing",
                    "Cold pale skin"
                ],
                immediate_actions=[
                    "Move to warm dry area",
                    "Handle VERY gently",
                    "Call MAYDAY for severe cases"
                ],
                detailed_steps=[
                    "Remove wet clothing, cut if necessary",
                    "Handle extremely gently - rough handling can cause cardiac arrest",
                    "Insulate from cold surfaces",
                    "Cover with dry blankets/sleeping bag",
                    "Cover head and neck",
                    "Apply gentle heat to core (heat packs to neck, chest, groin)",
                    "Give warm sweet drinks if conscious",
                    "Monitor breathing constantly"
                ],
                do_not=[
                    "NEVER rub extremities",
                    "NEVER give alcohol",
                    "NEVER use direct high heat",
                    "NEVER put in hot bath",
                    "Don't let them walk if moderate/severe"
                ],
                when_to_call_mayday="Any unconscious patient or temperature <32°C",
                equipment_needed=[
                    "Dry blankets/sleeping bag", "Heat packs",
                    "Warm drinks", "Thermometer"
                ]
            ),
        ]

        for protocol in protocols:
            self.protocols[protocol.id] = protocol

    def get_protocol(self, protocol_id: str) -> Optional[EmergencyProtocol]:
        """Get specific protocol."""
        return self.protocols.get(protocol_id)

    def get_by_type(self, emergency_type: EmergencyType) -> List[EmergencyProtocol]:
        """Get protocols for an emergency type."""
        return [p for p in self.protocols.values() if p.type == emergency_type]

    def get_critical_protocols(self) -> List[EmergencyProtocol]:
        """Get highest priority protocols."""
        return sorted(
            [p for p in self.protocols.values() if p.priority == 1],
            key=lambda x: x.name
        )

    def quick_reference(self) -> dict:
        """Get quick reference summary of all protocols."""
        return {
            p.id: {
                "name": p.name,
                "immediate": p.immediate_actions[:2],
                "priority": p.priority
            }
            for p in self.protocols.values()
        }
