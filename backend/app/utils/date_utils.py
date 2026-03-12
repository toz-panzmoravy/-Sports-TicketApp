"""
Převod event_date na UTC pro konzistentní porovnání ve scheduleru (live skóre).
Sázkové kanceláře CZ (Tipsport, Betano, Fortuna) typicky posílají čas v lokálním čase (Europe/Prague).
"""
from datetime import datetime, timezone
from typing import Optional

from zoneinfo import ZoneInfo

# CZ sázkovky: naivní datetime z extension považujeme za Prague
DEFAULT_TZ = "Europe/Prague"


def ensure_event_date_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """
    Převede event_date na naivní UTC pro uložení do DB.
    - None -> None
    - timezone-aware -> převod na UTC, pak .replace(tzinfo=None)
    - naivní -> považujeme za Europe/Prague, převod na UTC
    """
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    local_tz = ZoneInfo(DEFAULT_TZ)
    return dt.replace(tzinfo=local_tz).astimezone(timezone.utc).replace(tzinfo=None)
