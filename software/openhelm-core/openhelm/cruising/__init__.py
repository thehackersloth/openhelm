"""
OpenHelm Cruising Guide Database

Offline cruising information system including:
- Anchorage and marina database
- Noonsite.com integration
- Cruising guide library
- Local information database
- Community features
"""

__version__ = "0.1.0"

from openhelm.cruising.database import (
    CruisingDatabase,
    Anchorage,
    Marina,
    Hazard,
    Review,
    PhotoGallery,
    Waypoint,
)

from openhelm.cruising.noonsite import (
    NoonsiteClient,
    CountryProfile,
    PortGuide,
    CruiserReport,
)

from openhelm.cruising.guides import (
    GuideLibrary,
    CruisingGuide,
    Bookmark,
    GuideNote,
)

from openhelm.cruising.local import (
    LocalInfo,
    LanguagePhrases,
    Currency,
    Customs,
    ProvisioningTip,
    PointOfInterest,
    WikipediaCache,
)

from openhelm.cruising.community import (
    CruiserCommunity,
    BuddyBoat,
    CruiserNet,
    Rally,
    PositionShare,
)

__all__ = [
    # Database
    "CruisingDatabase",
    "Anchorage",
    "Marina",
    "Hazard",
    "Review",
    "PhotoGallery",
    "Waypoint",
    # Noonsite
    "NoonsiteClient",
    "CountryProfile",
    "PortGuide",
    "CruiserReport",
    # Guides
    "GuideLibrary",
    "CruisingGuide",
    "Bookmark",
    "GuideNote",
    # Local
    "LocalInfo",
    "LanguagePhrases",
    "Currency",
    "Customs",
    "ProvisioningTip",
    "PointOfInterest",
    "WikipediaCache",
    # Community
    "CruiserCommunity",
    "BuddyBoat",
    "CruiserNet",
    "Rally",
    "PositionShare",
]
