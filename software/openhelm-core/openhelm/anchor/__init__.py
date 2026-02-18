"""
OpenHelm Anchor Watch System.

Provides comprehensive anchor monitoring including:
- GPS boundary monitoring with drag detection
- Historical anchorage database
- Anchorage analysis and predictions
- Anchoring calculators

This is a safety-critical system designed to prevent unintended drifting
while at anchor through multi-level alarms and continuous monitoring.
"""

from .watch import (
    AnchorWatch,
    AnchorWatchConfig,
    AnchorAlarmLevel,
    AnchorStatus,
    BoundaryType,
)
from .history import (
    AnchorageDatabase,
    Anchorage,
    BottomType,
    HoldingQuality,
)
from .analysis import (
    AnchorageAnalyzer,
    SwingAnalysis,
    FetchCalculation,
    CrowdingStatus,
)
from .calculator import (
    AnchorCalculator,
    ScopeRecommendation,
    ChainCatenary,
    TwoAnchorGeometry,
)

__all__ = [
    # Watch
    "AnchorWatch",
    "AnchorWatchConfig",
    "AnchorAlarmLevel",
    "AnchorStatus",
    "BoundaryType",
    # History
    "AnchorageDatabase",
    "Anchorage",
    "BottomType",
    "HoldingQuality",
    # Analysis
    "AnchorageAnalyzer",
    "SwingAnalysis",
    "FetchCalculation",
    "CrowdingStatus",
    # Calculator
    "AnchorCalculator",
    "ScopeRecommendation",
    "ChainCatenary",
    "TwoAnchorGeometry",
]
