"""
Predefined Maintenance Templates.

Industry-standard maintenance schedules for sailboat systems.
Users can auto-populate their schedule from these templates
for truly "mindless" maintenance tracking.

Sources:
- Engine manufacturer recommendations
- ABYC standards
- Surveyor best practices
- Cruising guides
"""

from dataclasses import dataclass, field
from typing import Optional

from openhelm.maintenance.scheduler import TriggerType


@dataclass
class MaintenanceTemplate:
    """Template for a maintenance item."""
    id: str
    name: str
    description: str
    category: str
    trigger_type: TriggerType
    interval: int
    warning_threshold: float = 0.1
    parts: list[str] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)
    estimated_time_minutes: int = 30
    difficulty: str = "easy"
    reference_url: str = ""
    engine_types: list[str] = field(default_factory=list)  # Empty = all engines


# =============================================================================
# ENGINE MAINTENANCE
# =============================================================================

ENGINE_TEMPLATES = [
    # Oil & Filters
    MaintenanceTemplate(
        id="engine_oil_change",
        name="Engine Oil Change",
        description="Change engine oil and filter. Check for metal particles in old oil.",
        category="engine",
        trigger_type=TriggerType.HOURS,
        interval=100,
        parts=["Oil filter", "Engine oil (appropriate grade)", "Drain plug washer"],
        tools=["Oil drain pan", "Filter wrench", "Funnel"],
        estimated_time_minutes=45,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="engine_oil_check",
        name="Check Engine Oil Level",
        description="Check oil level and top up if needed. Look for milky appearance (water contamination).",
        category="engine",
        trigger_type=TriggerType.DAYS,
        interval=7,
        estimated_time_minutes=5,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="fuel_filter_primary",
        name="Primary Fuel Filter/Water Separator",
        description="Replace primary fuel filter. Drain water from separator bowl.",
        category="engine",
        trigger_type=TriggerType.HOURS,
        interval=200,
        parts=["Primary fuel filter element"],
        tools=["Filter wrench", "Fuel absorbent pads"],
        estimated_time_minutes=30,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="fuel_filter_secondary",
        name="Secondary Fuel Filter",
        description="Replace engine-mounted secondary fuel filter.",
        category="engine",
        trigger_type=TriggerType.HOURS,
        interval=400,
        parts=["Secondary fuel filter"],
        estimated_time_minutes=20,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="air_filter",
        name="Air Filter",
        description="Clean or replace engine air filter.",
        category="engine",
        trigger_type=TriggerType.HOURS,
        interval=250,
        parts=["Air filter element"],
        estimated_time_minutes=15,
        difficulty="easy",
    ),

    # Cooling System
    MaintenanceTemplate(
        id="raw_water_impeller",
        name="Raw Water Impeller",
        description="Replace raw water pump impeller. Inspect pump housing and wear plate.",
        category="engine",
        trigger_type=TriggerType.HOURS,
        interval=500,
        warning_threshold=0.15,
        parts=["Impeller", "Impeller gasket", "Wear plate (inspect)"],
        tools=["Impeller puller", "Pliers"],
        estimated_time_minutes=45,
        difficulty="medium",
    ),
    MaintenanceTemplate(
        id="impeller_inspection",
        name="Inspect Raw Water Impeller",
        description="Visual inspection of impeller for cracks, missing vanes, or wear.",
        category="engine",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        estimated_time_minutes=20,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="coolant_check",
        name="Check Coolant Level",
        description="Check coolant level in expansion tank. Look for contamination.",
        category="engine",
        trigger_type=TriggerType.DAYS,
        interval=14,
        estimated_time_minutes=5,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="coolant_change",
        name="Coolant Change",
        description="Drain and replace engine coolant. Inspect hoses and clamps.",
        category="engine",
        trigger_type=TriggerType.MONTHS,
        interval=24,
        parts=["Coolant (50/50 mix)", "Thermostat (inspect)"],
        tools=["Drain pan", "Funnel"],
        estimated_time_minutes=60,
        difficulty="medium",
    ),
    MaintenanceTemplate(
        id="zinc_anodes",
        name="Engine Zinc Anodes",
        description="Inspect and replace sacrificial zinc anodes in heat exchanger and exhaust elbow.",
        category="engine",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        parts=["Pencil zincs (various sizes)"],
        tools=["Socket set"],
        estimated_time_minutes=30,
        difficulty="easy",
    ),

    # Belts & Hoses
    MaintenanceTemplate(
        id="belt_inspection",
        name="Belt Inspection",
        description="Check alternator and water pump belts for wear, cracks, glazing. Check tension.",
        category="engine",
        trigger_type=TriggerType.HOURS,
        interval=100,
        estimated_time_minutes=10,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="belt_replacement",
        name="Belt Replacement",
        description="Replace alternator and water pump belts.",
        category="engine",
        trigger_type=TriggerType.HOURS,
        interval=1000,
        parts=["Alternator belt", "Water pump belt (if separate)"],
        estimated_time_minutes=30,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="hose_inspection",
        name="Hose Inspection",
        description="Inspect all engine hoses for cracks, swelling, soft spots. Check clamps.",
        category="engine",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        estimated_time_minutes=20,
        difficulty="easy",
    ),

    # Transmission
    MaintenanceTemplate(
        id="transmission_fluid_check",
        name="Check Transmission Fluid",
        description="Check transmission/gearbox fluid level.",
        category="engine",
        trigger_type=TriggerType.DAYS,
        interval=14,
        estimated_time_minutes=5,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="transmission_fluid_change",
        name="Transmission Fluid Change",
        description="Change transmission fluid. Use manufacturer-specified fluid only.",
        category="engine",
        trigger_type=TriggerType.HOURS,
        interval=500,
        parts=["Transmission fluid (ATF or gear oil per spec)"],
        estimated_time_minutes=30,
        difficulty="easy",
    ),

    # Fuel System
    MaintenanceTemplate(
        id="fuel_tank_inspection",
        name="Fuel Tank Inspection",
        description="Inspect fuel tank for water, sludge, contamination. Use fuel polish if needed.",
        category="engine",
        trigger_type=TriggerType.MONTHS,
        interval=12,
        parts=["Fuel biocide", "Fuel stabilizer"],
        estimated_time_minutes=30,
        difficulty="medium",
    ),
    MaintenanceTemplate(
        id="injector_service",
        name="Injector Service",
        description="Professional cleaning or replacement of fuel injectors.",
        category="engine",
        trigger_type=TriggerType.HOURS,
        interval=2000,
        estimated_time_minutes=180,
        difficulty="professional",
    ),

    # Exhaust
    MaintenanceTemplate(
        id="exhaust_elbow_inspection",
        name="Exhaust Elbow Inspection",
        description="Inspect mixing elbow for corrosion. This is a critical failure point.",
        category="engine",
        trigger_type=TriggerType.MONTHS,
        interval=12,
        warning_threshold=0.2,
        estimated_time_minutes=30,
        difficulty="medium",
    ),

    # General
    MaintenanceTemplate(
        id="engine_mounts",
        name="Engine Mount Inspection",
        description="Check engine mounts for deterioration, cracks, proper alignment.",
        category="engine",
        trigger_type=TriggerType.MONTHS,
        interval=12,
        estimated_time_minutes=20,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="valve_clearance",
        name="Valve Clearance Adjustment",
        description="Check and adjust valve clearances per manufacturer spec.",
        category="engine",
        trigger_type=TriggerType.HOURS,
        interval=1000,
        tools=["Feeler gauges", "Valve adjustment tools"],
        estimated_time_minutes=120,
        difficulty="hard",
    ),
]

# Engine-specific templates
LEHMAN_TEMPLATES = [
    MaintenanceTemplate(
        id="lehman_injector_line",
        name="Injector Line Inspection (Lehman)",
        description="Inspect copper injector lines for cracks or fatigue. Lehman-specific item.",
        category="engine",
        trigger_type=TriggerType.MONTHS,
        interval=12,
        engine_types=["lehman"],
        estimated_time_minutes=30,
        difficulty="medium",
    ),
]

YANMAR_TEMPLATES = [
    MaintenanceTemplate(
        id="yanmar_lift_pump",
        name="Lift Pump Diaphragm (Yanmar)",
        description="Replace mechanical fuel lift pump diaphragm.",
        category="engine",
        trigger_type=TriggerType.HOURS,
        interval=1500,
        engine_types=["yanmar"],
        parts=["Lift pump rebuild kit"],
        estimated_time_minutes=45,
        difficulty="medium",
    ),
]


# =============================================================================
# RIGGING MAINTENANCE
# =============================================================================

RIGGING_TEMPLATES = [
    MaintenanceTemplate(
        id="standing_rigging_inspection",
        name="Standing Rigging Inspection",
        description="Visual inspection of all shrouds, stays, and chainplates for corrosion, broken strands, or cracks.",
        category="rigging",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        estimated_time_minutes=60,
        difficulty="medium",
    ),
    MaintenanceTemplate(
        id="standing_rigging_replacement",
        name="Standing Rigging Replacement",
        description="Replace all standing rigging (typical lifespan 10-15 years or per surveyor).",
        category="rigging",
        trigger_type=TriggerType.MONTHS,
        interval=120,  # 10 years
        warning_threshold=0.15,
        estimated_time_minutes=480,
        difficulty="professional",
    ),
    MaintenanceTemplate(
        id="running_rigging_inspection",
        name="Running Rigging Inspection",
        description="Inspect halyards, sheets, and control lines for chafe, UV damage, and wear.",
        category="rigging",
        trigger_type=TriggerType.MONTHS,
        interval=3,
        estimated_time_minutes=30,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="turnbuckle_lubrication",
        name="Turnbuckle Lubrication",
        description="Clean and lubricate all turnbuckles. Check for cotter pins.",
        category="rigging",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        parts=["Lanolin or Boeshield", "Cotter pins"],
        estimated_time_minutes=45,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="masthead_inspection",
        name="Masthead Inspection",
        description="Go up mast to inspect masthead fittings, sheaves, wiring, and lights.",
        category="rigging",
        trigger_type=TriggerType.MONTHS,
        interval=12,
        tools=["Bosun's chair or mast steps", "Binoculars (from deck)"],
        estimated_time_minutes=90,
        difficulty="hard",
    ),
    MaintenanceTemplate(
        id="roller_furler_service",
        name="Roller Furler Service",
        description="Clean and lubricate roller furling drum, bearings, and swivel.",
        category="rigging",
        trigger_type=TriggerType.MONTHS,
        interval=12,
        parts=["Marine grease", "Furler bearing grease"],
        estimated_time_minutes=60,
        difficulty="medium",
    ),
    MaintenanceTemplate(
        id="winch_service",
        name="Winch Service",
        description="Disassemble, clean, inspect, and lubricate all winches.",
        category="rigging",
        trigger_type=TriggerType.MONTHS,
        interval=12,
        parts=["Winch grease", "Winch oil"],
        tools=["Winch service kit"],
        estimated_time_minutes=120,
        difficulty="medium",
    ),
    MaintenanceTemplate(
        id="block_inspection",
        name="Block & Clutch Inspection",
        description="Inspect all blocks and clutches for wear, free movement, and proper operation.",
        category="rigging",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        parts=["McLube or similar"],
        estimated_time_minutes=30,
        difficulty="easy",
    ),
]


# =============================================================================
# SAFETY EQUIPMENT
# =============================================================================

SAFETY_TEMPLATES = [
    MaintenanceTemplate(
        id="liferaft_service",
        name="Liferaft Service",
        description="Professional liferaft inspection and repacking. MANDATORY.",
        category="safety",
        trigger_type=TriggerType.MONTHS,
        interval=12,
        warning_threshold=0.2,
        estimated_time_minutes=0,  # Professional service
        difficulty="professional",
    ),
    MaintenanceTemplate(
        id="epirb_battery",
        name="EPIRB Battery Replacement",
        description="Replace EPIRB battery before expiry date. Test unit after replacement.",
        category="safety",
        trigger_type=TriggerType.MONTHS,
        interval=48,  # Typically 4-5 years
        warning_threshold=0.15,
        parts=["EPIRB battery (model specific)"],
        estimated_time_minutes=30,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="epirb_test",
        name="EPIRB Self-Test",
        description="Perform monthly self-test of EPIRB. Check battery indicator.",
        category="safety",
        trigger_type=TriggerType.MONTHS,
        interval=1,
        estimated_time_minutes=5,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="fire_extinguisher_inspection",
        name="Fire Extinguisher Inspection",
        description="Check gauge, seal, and condition of all fire extinguishers.",
        category="safety",
        trigger_type=TriggerType.MONTHS,
        interval=1,
        estimated_time_minutes=10,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="fire_extinguisher_service",
        name="Fire Extinguisher Service",
        description="Professional servicing of fire extinguishers.",
        category="safety",
        trigger_type=TriggerType.MONTHS,
        interval=12,
        estimated_time_minutes=0,
        difficulty="professional",
    ),
    MaintenanceTemplate(
        id="flare_expiry",
        name="Flare Expiry Check",
        description="Check expiry dates on all pyrotechnics. Replace before expiry.",
        category="safety",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        warning_threshold=0.3,
        estimated_time_minutes=10,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="lifejacket_inspection",
        name="Lifejacket Inspection",
        description="Inspect all lifejackets and PFDs. Check auto-inflate cartridges and oral tubes.",
        category="safety",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        parts=["CO2 cartridges (if used)", "Bobbin or pill (for auto-inflate)"],
        estimated_time_minutes=30,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="lifejacket_service",
        name="Lifejacket Service",
        description="Professional service of auto-inflate lifejackets.",
        category="safety",
        trigger_type=TriggerType.MONTHS,
        interval=24,
        estimated_time_minutes=0,
        difficulty="professional",
    ),
    MaintenanceTemplate(
        id="man_overboard_gear",
        name="MOB Equipment Check",
        description="Test MOB module, horseshoe buoys, dan buoy, throw lines, and rescue ladder.",
        category="safety",
        trigger_type=TriggerType.MONTHS,
        interval=3,
        estimated_time_minutes=20,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="first_aid_kit",
        name="First Aid Kit Inspection",
        description="Check expiry dates and restock first aid supplies.",
        category="safety",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        estimated_time_minutes=30,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="smoke_co_detector",
        name="Smoke/CO Detector Test",
        description="Test smoke and carbon monoxide detectors. Replace batteries.",
        category="safety",
        trigger_type=TriggerType.MONTHS,
        interval=1,
        parts=["9V batteries"],
        estimated_time_minutes=10,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="bilge_pump_test",
        name="Bilge Pump Test",
        description="Test all bilge pumps (electric and manual). Clean strum boxes.",
        category="safety",
        trigger_type=TriggerType.MONTHS,
        interval=1,
        estimated_time_minutes=15,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="seacock_exercise",
        name="Exercise Seacocks",
        description="Open and close all seacocks to ensure they operate freely.",
        category="safety",
        trigger_type=TriggerType.MONTHS,
        interval=1,
        parts=["Waterproof grease"],
        estimated_time_minutes=30,
        difficulty="easy",
    ),
]


# =============================================================================
# ELECTRICAL SYSTEMS
# =============================================================================

ELECTRICAL_TEMPLATES = [
    MaintenanceTemplate(
        id="battery_inspection",
        name="Battery Inspection",
        description="Check battery terminals, electrolyte levels (if applicable), and connections.",
        category="electrical",
        trigger_type=TriggerType.MONTHS,
        interval=1,
        parts=["Distilled water (for flooded)", "Terminal protector spray"],
        estimated_time_minutes=20,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="battery_load_test",
        name="Battery Load Test",
        description="Perform load test on batteries to verify capacity.",
        category="electrical",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        tools=["Battery load tester or hydrometer"],
        estimated_time_minutes=30,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="battery_equalization",
        name="Battery Equalization",
        description="Perform equalization charge on flooded lead-acid batteries.",
        category="electrical",
        trigger_type=TriggerType.MONTHS,
        interval=3,
        estimated_time_minutes=240,
        difficulty="medium",
    ),
    MaintenanceTemplate(
        id="solar_panel_cleaning",
        name="Solar Panel Cleaning",
        description="Clean solar panels with fresh water. Check connections and mounting.",
        category="electrical",
        trigger_type=TriggerType.MONTHS,
        interval=1,
        estimated_time_minutes=20,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="navigation_light_test",
        name="Navigation Light Test",
        description="Test all navigation lights for proper operation and visibility.",
        category="electrical",
        trigger_type=TriggerType.MONTHS,
        interval=1,
        parts=["Spare LED bulbs"],
        estimated_time_minutes=15,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="shore_power_inspection",
        name="Shore Power Inspection",
        description="Inspect shore power cord, inlet, and connections for corrosion or damage.",
        category="electrical",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        estimated_time_minutes=15,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="alternator_output_test",
        name="Alternator Output Test",
        description="Verify alternator output voltage and charging current.",
        category="electrical",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        tools=["Multimeter", "Clamp ammeter"],
        estimated_time_minutes=20,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="bonding_system_check",
        name="Bonding System Check",
        description="Verify continuity of bonding system and lightning ground.",
        category="electrical",
        trigger_type=TriggerType.MONTHS,
        interval=12,
        tools=["Multimeter"],
        estimated_time_minutes=45,
        difficulty="medium",
    ),
]


# =============================================================================
# PLUMBING SYSTEMS
# =============================================================================

PLUMBING_TEMPLATES = [
    MaintenanceTemplate(
        id="head_rebuild",
        name="Marine Head Rebuild",
        description="Replace joker valve, piston rings, and seals in manual head.",
        category="plumbing",
        trigger_type=TriggerType.MONTHS,
        interval=24,
        parts=["Head rebuild kit"],
        estimated_time_minutes=90,
        difficulty="medium",
    ),
    MaintenanceTemplate(
        id="holding_tank_treatment",
        name="Holding Tank Treatment",
        description="Add enzymatic treatment to holding tank.",
        category="plumbing",
        trigger_type=TriggerType.MONTHS,
        interval=1,
        parts=["Holding tank treatment"],
        estimated_time_minutes=5,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="water_tank_sanitize",
        name="Water Tank Sanitization",
        description="Sanitize freshwater tanks with bleach solution.",
        category="plumbing",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        parts=["Unscented bleach"],
        estimated_time_minutes=60,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="water_filter_replacement",
        name="Water Filter Replacement",
        description="Replace inline water filters.",
        category="plumbing",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        parts=["Water filter cartridge"],
        estimated_time_minutes=15,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="pressure_water_pump",
        name="Pressure Water Pump Service",
        description="Check pressure switch, strainer, and accumulator tank.",
        category="plumbing",
        trigger_type=TriggerType.MONTHS,
        interval=12,
        estimated_time_minutes=30,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="hose_inspection_plumbing",
        name="Plumbing Hose Inspection",
        description="Inspect all water and sanitation hoses for cracks, swelling, or odor permeation.",
        category="plumbing",
        trigger_type=TriggerType.MONTHS,
        interval=12,
        estimated_time_minutes=30,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="watermaker_pickle",
        name="Watermaker Pickle (Storage)",
        description="Pickle watermaker membranes for storage if not used regularly.",
        category="plumbing",
        trigger_type=TriggerType.DAYS,
        interval=7,
        parts=["Watermaker storage solution"],
        estimated_time_minutes=30,
        difficulty="medium",
    ),
    MaintenanceTemplate(
        id="watermaker_membrane",
        name="Watermaker Membrane Cleaning",
        description="Clean reverse osmosis membranes with acid/alkaline solutions.",
        category="plumbing",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        parts=["Membrane cleaning chemicals"],
        estimated_time_minutes=120,
        difficulty="medium",
    ),
]


# =============================================================================
# HULL & DECK
# =============================================================================

HULL_TEMPLATES = [
    MaintenanceTemplate(
        id="hull_zinc_anodes",
        name="Hull Zinc Anodes",
        description="Inspect and replace sacrificial anodes on hull, prop, and shaft.",
        category="hull",
        trigger_type=TriggerType.MONTHS,
        interval=12,
        parts=["Hull zincs", "Prop zinc", "Shaft zinc"],
        estimated_time_minutes=60,
        difficulty="medium",
    ),
    MaintenanceTemplate(
        id="bottom_paint",
        name="Bottom Paint (Haul Out)",
        description="Haul out, clean, and apply antifouling bottom paint.",
        category="hull",
        trigger_type=TriggerType.MONTHS,
        interval=12,
        warning_threshold=0.15,
        parts=["Antifouling paint (2 gallons typical)"],
        estimated_time_minutes=480,
        difficulty="medium",
    ),
    MaintenanceTemplate(
        id="hull_inspection",
        name="Underwater Hull Inspection",
        description="Dive or use camera to inspect hull, prop, and running gear.",
        category="hull",
        trigger_type=TriggerType.MONTHS,
        interval=3,
        estimated_time_minutes=30,
        difficulty="medium",
    ),
    MaintenanceTemplate(
        id="prop_shaft_seal",
        name="Prop Shaft Seal Inspection",
        description="Inspect PSS or traditional packing for leaks. Adjust if needed.",
        category="hull",
        trigger_type=TriggerType.MONTHS,
        interval=3,
        estimated_time_minutes=15,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="rudder_bearing",
        name="Rudder Bearing Check",
        description="Check rudder for play indicating bearing wear.",
        category="hull",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        estimated_time_minutes=15,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="cutlass_bearing",
        name="Cutlass Bearing Check",
        description="Check cutlass bearing for wear by measuring shaft play.",
        category="hull",
        trigger_type=TriggerType.MONTHS,
        interval=12,
        estimated_time_minutes=15,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="deck_hardware_inspection",
        name="Deck Hardware Inspection",
        description="Inspect all deck hardware for looseness, corrosion, and bedding leaks.",
        category="hull",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        estimated_time_minutes=60,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="teak_treatment",
        name="Teak Deck/Trim Treatment",
        description="Clean and treat teak with oil or sealer.",
        category="hull",
        trigger_type=TriggerType.MONTHS,
        interval=4,
        parts=["Teak oil or sealer", "Teak cleaner"],
        estimated_time_minutes=180,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="gelcoat_wax",
        name="Gelcoat Wax/Polish",
        description="Clean, compound (if needed), and wax gelcoat surfaces.",
        category="hull",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        parts=["Marine wax", "Compound (if faded)"],
        estimated_time_minutes=240,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="chainplate_inspection",
        name="Chainplate Inspection",
        description="Inspect chainplates for corrosion and cracks. Check deck penetration seals.",
        category="hull",
        trigger_type=TriggerType.MONTHS,
        interval=12,
        warning_threshold=0.2,
        estimated_time_minutes=60,
        difficulty="medium",
    ),
]


# =============================================================================
# NAVIGATION & ELECTRONICS
# =============================================================================

ELECTRONICS_TEMPLATES = [
    MaintenanceTemplate(
        id="chartplotter_update",
        name="Chart Updates",
        description="Update electronic charts to current edition.",
        category="electronics",
        trigger_type=TriggerType.MONTHS,
        interval=12,
        estimated_time_minutes=60,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="radar_test",
        name="Radar Functionality Test",
        description="Test radar operation, verify range accuracy against known targets.",
        category="electronics",
        trigger_type=TriggerType.MONTHS,
        interval=3,
        estimated_time_minutes=15,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="ais_test",
        name="AIS Test",
        description="Verify AIS is transmitting correctly using online AIS tracking.",
        category="electronics",
        trigger_type=TriggerType.MONTHS,
        interval=3,
        estimated_time_minutes=10,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="vhf_radio_test",
        name="VHF Radio Test",
        description="Test VHF on low power with Coast Guard or marina. Check DSC registration.",
        category="electronics",
        trigger_type=TriggerType.MONTHS,
        interval=3,
        estimated_time_minutes=15,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="compass_deviation",
        name="Compass Deviation Check",
        description="Verify compass accuracy against GPS bearing on multiple headings.",
        category="electronics",
        trigger_type=TriggerType.MONTHS,
        interval=12,
        estimated_time_minutes=30,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="depth_sounder_calibration",
        name="Depth Sounder Calibration",
        description="Verify depth sounder accuracy with lead line in known depth.",
        category="electronics",
        trigger_type=TriggerType.MONTHS,
        interval=12,
        tools=["Lead line"],
        estimated_time_minutes=30,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="antenna_connections",
        name="Antenna Connection Inspection",
        description="Inspect all antenna connections for corrosion. Apply dielectric grease.",
        category="electronics",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        parts=["Dielectric grease"],
        estimated_time_minutes=30,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="autopilot_test",
        name="Autopilot Test",
        description="Test autopilot in all modes. Calibrate compass if needed.",
        category="electronics",
        trigger_type=TriggerType.MONTHS,
        interval=3,
        estimated_time_minutes=30,
        difficulty="easy",
    ),
]


# =============================================================================
# ANCHOR & GROUND TACKLE
# =============================================================================

ANCHOR_TEMPLATES = [
    MaintenanceTemplate(
        id="anchor_chain_inspection",
        name="Anchor Chain Inspection",
        description="Inspect entire anchor chain for wear, stretch, and corrosion.",
        category="anchor",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        estimated_time_minutes=60,
        difficulty="medium",
    ),
    MaintenanceTemplate(
        id="anchor_chain_mark",
        name="Anchor Chain Marking",
        description="Re-mark chain at intervals for depth reference.",
        category="anchor",
        trigger_type=TriggerType.MONTHS,
        interval=12,
        parts=["Spray paint", "Zip ties or marking tape"],
        estimated_time_minutes=45,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="windlass_service",
        name="Windlass Service",
        description="Grease windlass gearbox. Check motor connections and clutch.",
        category="anchor",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        parts=["Windlass grease"],
        estimated_time_minutes=45,
        difficulty="medium",
    ),
    MaintenanceTemplate(
        id="anchor_rode_inspection",
        name="Anchor Rode Inspection",
        description="Inspect nylon rode for chafe, UV damage. Check chain-rode splice.",
        category="anchor",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        estimated_time_minutes=30,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="anchor_shackle_check",
        name="Anchor Shackle & Swivel Check",
        description="Inspect shackles and swivels. Ensure pins are secured (wire or lock).",
        category="anchor",
        trigger_type=TriggerType.MONTHS,
        interval=3,
        parts=["Monel wire"],
        estimated_time_minutes=15,
        difficulty="easy",
    ),
]


# =============================================================================
# STEERING
# =============================================================================

STEERING_TEMPLATES = [
    MaintenanceTemplate(
        id="steering_cable_inspection",
        name="Steering Cable Inspection",
        description="Inspect cable steering system for wear, corrosion, and proper tension.",
        category="steering",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        estimated_time_minutes=30,
        difficulty="medium",
    ),
    MaintenanceTemplate(
        id="hydraulic_steering_check",
        name="Hydraulic Steering Fluid",
        description="Check hydraulic steering fluid level and condition.",
        category="steering",
        trigger_type=TriggerType.MONTHS,
        interval=3,
        parts=["Hydraulic steering fluid"],
        estimated_time_minutes=15,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="wheel_steering_lubrication",
        name="Wheel Steering Lubrication",
        description="Lubricate wheel steering pedestal and bearings.",
        category="steering",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        parts=["Marine grease"],
        estimated_time_minutes=20,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="emergency_tiller_test",
        name="Emergency Tiller Test",
        description="Test emergency tiller installation and operation.",
        category="steering",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        estimated_time_minutes=15,
        difficulty="easy",
    ),
]


# =============================================================================
# SAILS
# =============================================================================

SAIL_TEMPLATES = [
    MaintenanceTemplate(
        id="sail_inspection",
        name="Sail Inspection",
        description="Inspect all sails for UV damage, chafe, and stitching wear.",
        category="sails",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        estimated_time_minutes=60,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="sail_wash",
        name="Sail Washing",
        description="Wash sails with fresh water and mild soap. Dry completely before storing.",
        category="sails",
        trigger_type=TriggerType.MONTHS,
        interval=12,
        estimated_time_minutes=180,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="sail_cover_inspection",
        name="Sail Cover Inspection",
        description="Inspect sail covers for UV damage and stitching.",
        category="sails",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        estimated_time_minutes=15,
        difficulty="easy",
    ),
    MaintenanceTemplate(
        id="battens_inspection",
        name="Batten Inspection",
        description="Check battens for cracks or damage. Verify proper tension.",
        category="sails",
        trigger_type=TriggerType.MONTHS,
        interval=6,
        estimated_time_minutes=20,
        difficulty="easy",
    ),
]


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def get_engine_templates(engine_type: str = None) -> list[MaintenanceTemplate]:
    """Get engine maintenance templates, optionally filtered by engine type."""
    templates = ENGINE_TEMPLATES.copy()

    if engine_type:
        engine_type = engine_type.lower()
        if "lehman" in engine_type:
            templates.extend(LEHMAN_TEMPLATES)
        if "yanmar" in engine_type:
            templates.extend(YANMAR_TEMPLATES)

    return templates


def get_rigging_templates() -> list[MaintenanceTemplate]:
    """Get rigging maintenance templates."""
    return RIGGING_TEMPLATES.copy()


def get_safety_templates() -> list[MaintenanceTemplate]:
    """Get safety equipment maintenance templates."""
    return SAFETY_TEMPLATES.copy()


def get_electrical_templates() -> list[MaintenanceTemplate]:
    """Get electrical system maintenance templates."""
    return ELECTRICAL_TEMPLATES.copy()


def get_plumbing_templates() -> list[MaintenanceTemplate]:
    """Get plumbing system maintenance templates."""
    return PLUMBING_TEMPLATES.copy()


def get_hull_templates() -> list[MaintenanceTemplate]:
    """Get hull and deck maintenance templates."""
    return HULL_TEMPLATES.copy()


def get_all_templates(
    engine_type: str = None,
    boat_type: str = "sailboat",
) -> list[MaintenanceTemplate]:
    """
    Get all maintenance templates for a complete boat.

    Args:
        engine_type: Engine model (e.g., "Lehman 120", "Yanmar 3GM")
        boat_type: Type of boat ("sailboat" or "powerboat")

    Returns:
        Complete list of maintenance templates
    """
    templates = []

    # Engine - always included
    templates.extend(get_engine_templates(engine_type))

    # Safety - always included
    templates.extend(get_safety_templates())

    # Electrical - always included
    templates.extend(get_electrical_templates())

    # Plumbing - always included
    templates.extend(get_plumbing_templates())

    # Hull - always included
    templates.extend(get_hull_templates())

    # Electronics - always included
    templates.extend(ELECTRONICS_TEMPLATES)

    # Anchor - always included
    templates.extend(ANCHOR_TEMPLATES)

    # Steering - always included
    templates.extend(STEERING_TEMPLATES)

    # Sailboat-specific
    if boat_type == "sailboat":
        templates.extend(get_rigging_templates())
        templates.extend(SAIL_TEMPLATES)

    return templates


def get_templates_for_engine(engine_model: str) -> list[MaintenanceTemplate]:
    """
    Get engine-specific templates based on model name.

    Recognizes common marine diesel engines:
    - Ford Lehman
    - Yanmar
    - Perkins
    - Volvo Penta
    - Beta Marine
    - Westerbeke
    """
    model_lower = engine_model.lower()

    if "lehman" in model_lower:
        return ENGINE_TEMPLATES + LEHMAN_TEMPLATES
    elif "yanmar" in model_lower:
        return ENGINE_TEMPLATES + YANMAR_TEMPLATES
    else:
        return ENGINE_TEMPLATES
