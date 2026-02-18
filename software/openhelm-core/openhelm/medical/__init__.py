"""
OpenHelm Medical Reference Module.

Offline medical reference and first aid guidance for offshore sailing.
Based on WHO Ship's Medicine Chest and maritime medical protocols.
"""

from .reference import MedicalReference, MedicalCondition
from .first_aid import FirstAidGuide, EmergencyProtocol
from .inventory import MedicalInventory, Medication

__all__ = [
    "MedicalReference",
    "MedicalCondition",
    "FirstAidGuide",
    "EmergencyProtocol",
    "MedicalInventory",
    "Medication",
]
