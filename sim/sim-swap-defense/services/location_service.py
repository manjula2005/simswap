"""
Location Service for SIM Swap Defense.
Supports all 28 Indian States, 8 Union Territories, and districts with accurate coordinates.
Provides canonical alias normalization, Haversine geodesic distance calculation,
and IANA timezone-aware local time conversions (Asia/Kolkata / IST).
"""

import json
import math
import os
from datetime import datetime, timezone
from typing import Dict, Any, Optional, Tuple, List
from zoneinfo import ZoneInfo

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_PATH = os.path.join(BASE_DIR, "data", "india_locations.json")

# Default IANA Timezone for India
DEFAULT_INDIA_TIMEZONE = "Asia/Kolkata"

# In-memory storage for structured location hierarchy
_HIERARCHY: Dict[str, Any] = {}
_FLAT_DISTRICTS: Dict[str, Dict[str, Any]] = {}
_CANONICAL_INDEX: Dict[str, Dict[str, Any]] = {}

# Backward-compatible aliases mapping legacy names or variants to canonical key
LEGACY_ALIASES: Dict[str, str] = {
    # Haveri
    "haveri": "Haveri, Karnataka, India",
    "haveri, india": "Haveri, Karnataka, India",
    "haveri, karnataka": "Haveri, Karnataka, India",
    "haveri, karnataka, india": "Haveri, Karnataka, India",

    # Bengaluru / Bangalore
    "bengaluru": "Bengaluru Urban, Karnataka, India",
    "bengaluru, india": "Bengaluru Urban, Karnataka, India",
    "bengaluru, karnataka": "Bengaluru Urban, Karnataka, India",
    "bengaluru urban, karnataka, india": "Bengaluru Urban, Karnataka, India",
    "bengaluru urban": "Bengaluru Urban, Karnataka, India",
    "bangalore": "Bengaluru Urban, Karnataka, India",
    "bangalore, india": "Bengaluru Urban, Karnataka, India",
    "bangalore, karnataka": "Bengaluru Urban, Karnataka, India",

    # Mumbai / Bombay
    "mumbai": "Mumbai, Maharashtra, India",
    "mumbai, india": "Mumbai, Maharashtra, India",
    "mumbai, maharashtra": "Mumbai, Maharashtra, India",
    "mumbai, maharashtra, india": "Mumbai, Maharashtra, India",
    "bombay": "Mumbai, Maharashtra, India",
    "bombay, india": "Mumbai, Maharashtra, India",

    # Delhi / New Delhi
    "delhi": "New Delhi, Delhi, India",
    "delhi, india": "New Delhi, Delhi, India",
    "new delhi": "New Delhi, Delhi, India",
    "new delhi, india": "New Delhi, Delhi, India",
    "new delhi, delhi, india": "New Delhi, Delhi, India",

    # Hyderabad
    "hyderabad": "Hyderabad, Telangana, India",
    "hyderabad, india": "Hyderabad, Telangana, India",
    "hyderabad, telangana": "Hyderabad, Telangana, India",
    "hyderabad, telangana, india": "Hyderabad, Telangana, India",

    # Chennai / Madras
    "chennai": "Chennai, Tamil Nadu, India",
    "chennai, india": "Chennai, Tamil Nadu, India",
    "chennai, tamil nadu": "Chennai, Tamil Nadu, India",
    "chennai, tamil nadu, india": "Chennai, Tamil Nadu, India",
    "madras": "Chennai, Tamil Nadu, India",
    "madras, india": "Chennai, Tamil Nadu, India",

    # Pune
    "pune": "Pune, Maharashtra, India",
    "pune, india": "Pune, Maharashtra, India",
    "pune, maharashtra": "Pune, Maharashtra, India",
    "pune, maharashtra, india": "Pune, Maharashtra, India",
    "poona": "Pune, Maharashtra, India",

    # Kolkata / Calcutta
    "kolkata": "Kolkata, West Bengal, India",
    "kolkata, india": "Kolkata, West Bengal, India",
    "kolkata, west bengal": "Kolkata, West Bengal, India",
    "kolkata, west bengal, india": "Kolkata, West Bengal, India",
    "calcutta": "Kolkata, West Bengal, India",
    "calcutta, india": "Kolkata, West Bengal, India",

    # Ahmedabad
    "ahmedabad": "Ahmedabad, Gujarat, India",
    "ahmedabad, india": "Ahmedabad, Gujarat, India",
    "ahmedabad, gujarat": "Ahmedabad, Gujarat, India",
    "ahmedabad, gujarat, india": "Ahmedabad, Gujarat, India",

    # Mysuru / Mysore
    "mysuru": "Mysuru, Karnataka, India",
    "mysuru, india": "Mysuru, Karnataka, India",
    "mysuru, karnataka": "Mysuru, Karnataka, India",
    "mysuru, karnataka, india": "Mysuru, Karnataka, India",
    "mysore": "Mysuru, Karnataka, India",
    "mysore, india": "Mysuru, Karnataka, India",

    # Hubballi / Hubli
    "hubballi": "Hubballi, Karnataka, India",
    "hubballi, india": "Hubballi, Karnataka, India",
    "hubballi, karnataka": "Hubballi, Karnataka, India",
    "hubballi, karnataka, india": "Hubballi, Karnataka, India",
    "hubli": "Hubballi, Karnataka, India",
    "hubli, india": "Hubballi, Karnataka, India",

    # Dharwad
    "dharwad": "Dharwad, Karnataka, India",
    "dharwad, india": "Dharwad, Karnataka, India",
    "dharwad, karnataka": "Dharwad, Karnataka, India",
    "dharwad, karnataka, india": "Dharwad, Karnataka, India",

    # Mangaluru / Mangalore
    "mangaluru": "Dakshina Kannada (Mangaluru), Karnataka, India",
    "mangaluru, india": "Dakshina Kannada (Mangaluru), Karnataka, India",
    "mangalore": "Dakshina Kannada (Mangaluru), Karnataka, India",
    "mangalore, india": "Dakshina Kannada (Mangaluru), Karnataka, India",
    "dakshina kannada": "Dakshina Kannada (Mangaluru), Karnataka, India",
    "dakshina kannada (mangaluru), karnataka, india": "Dakshina Kannada (Mangaluru), Karnataka, India",

    # Jaipur
    "jaipur": "Jaipur, Rajasthan, India",
    "jaipur, india": "Jaipur, Rajasthan, India",
    "jaipur, rajasthan": "Jaipur, Rajasthan, India",
    "jaipur, rajasthan, india": "Jaipur, Rajasthan, India",

    # Lucknow
    "lucknow": "Lucknow, Uttar Pradesh, India",
    "lucknow, india": "Lucknow, Uttar Pradesh, India",
    "lucknow, uttar pradesh": "Lucknow, Uttar Pradesh, India",
    "lucknow, uttar pradesh, india": "Lucknow, Uttar Pradesh, India",

    # Kochi / Cochin / Ernakulam
    "kochi": "Ernakulam (Kochi), Kerala, India",
    "kochi, india": "Ernakulam (Kochi), Kerala, India",
    "cochin": "Ernakulam (Kochi), Kerala, India",
    "cochin, india": "Ernakulam (Kochi), Kerala, India",
    "ernakulam": "Ernakulam (Kochi), Kerala, India",
    "ernakulam (kochi), kerala, india": "Ernakulam (Kochi), Kerala, India",

    # Goa / Panaji
    "goa": "Goa, Goa, India",
    "goa, india": "Goa, Goa, India",
    "goa, goa, india": "Goa, Goa, India",
    "panaji": "North Goa (Panaji), Goa, India",
    "panaji, goa": "North Goa (Panaji), Goa, India",
    "north goa": "North Goa (Panaji), Goa, India",
    "south goa": "South Goa (Margao), Goa, India",
}


def _load_data():
    """Loads location hierarchy from JSON and indexes all entries."""
    global _HIERARCHY, _FLAT_DISTRICTS, _CANONICAL_INDEX
    if _HIERARCHY:
        return

    with open(DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    _HIERARCHY = data
    all_regions = {}
    if "states" in data:
        all_regions.update(data["states"])
    if "union_territories" in data:
        all_regions.update(data["union_territories"])

    for state_name, state_data in all_regions.items():
        tz = state_data.get("timezone", DEFAULT_INDIA_TIMEZONE)
        districts = state_data.get("districts", {})
        for dist_name, coords in districts.items():
            canonical = f"{dist_name}, {state_name}, India"
            entry = {
                "canonical": canonical,
                "district": dist_name,
                "state": state_name,
                "lat": coords["latitude"],
                "lon": coords["longitude"],
                "timezone": tz
            }
            _CANONICAL_INDEX[canonical] = entry
            _CANONICAL_INDEX[canonical.lower()] = entry

            # Flat district indexing for direct name lookup
            clean_dist = dist_name.lower().split("(")[0].strip()
            _FLAT_DISTRICTS[dist_name.lower()] = entry
            if clean_dist:
                _FLAT_DISTRICTS[clean_dist] = entry


_load_data()


def get_hierarchy() -> Dict[str, Any]:
    """Returns the full hierarchical dictionary of all 28 states and 8 union territories."""
    _load_data()
    return _HIERARCHY


def normalize_location(raw_name: Optional[str]) -> Optional[str]:
    """
    Normalizes a raw user input location string into a canonical 3-tier string:
    'District, State, India'.
    Preserves 100% backward compatibility for:
      - 'Haveri, India' -> 'Haveri, Karnataka, India'
      - 'Mumbai, India' -> 'Mumbai, Maharashtra, India'
      - 'Bangalore' -> 'Bengaluru Urban, Karnataka, India'
      - 'New Delhi' -> 'New Delhi, Delhi, India'
    """
    if not raw_name:
        return None
    _load_data()
    cleaned = raw_name.strip()
    cleaned_lower = cleaned.lower()

    # 1. Direct Legacy Alias match
    if cleaned_lower in LEGACY_ALIASES:
        return LEGACY_ALIASES[cleaned_lower]

    # 2. Direct Canonical Index match
    if cleaned in _CANONICAL_INDEX:
        return _CANONICAL_INDEX[cleaned]["canonical"]
    if cleaned_lower in _CANONICAL_INDEX:
        return _CANONICAL_INDEX[cleaned_lower]["canonical"]

    # 3. Handle two-part 'District, State' or 'District, India'
    parts = [p.strip() for p in cleaned.split(",") if p.strip()]
    if len(parts) >= 2:
        dist_part = parts[0].lower()
        if dist_part in _FLAT_DISTRICTS:
            return _FLAT_DISTRICTS[dist_part]["canonical"]

    # 4. Handle single district name
    if cleaned_lower in _FLAT_DISTRICTS:
        return _FLAT_DISTRICTS[cleaned_lower]["canonical"]

    # 5. Fuzzy match against any district name contained in input
    for canonical, entry in _CANONICAL_INDEX.items():
        dist_lower = entry["district"].lower()
        clean_dist = dist_lower.split("(")[0].strip()
        if clean_dist in cleaned_lower:
            return entry["canonical"]

    return None


def get_location_details(location_name: Optional[str]) -> Tuple[Optional[str], Optional[str], Optional[str], Optional[float], Optional[float], Optional[str]]:
    """
    Returns (canonical_name, district, state, latitude, longitude, timezone).
    Returns (None, None, None, None, None, None) if not resolvable.
    """
    canonical = normalize_location(location_name)
    if not canonical or canonical not in _CANONICAL_INDEX:
        return (None, None, None, None, None, None)
    entry = _CANONICAL_INDEX[canonical]
    return (
        entry["canonical"],
        entry["district"],
        entry["state"],
        entry["lat"],
        entry["lon"],
        entry["timezone"]
    )


def get_location_coordinates(location_name: Optional[str]) -> Tuple[Optional[str], Optional[float], Optional[float]]:
    """
    Returns (canonical_name, latitude, longitude) for backward compatibility.
    """
    canonical, _, _, lat, lon, _ = get_location_details(location_name)
    return (canonical, lat, lon)


def get_location_timezone(location_name: Optional[str]) -> str:
    """
    Returns the IANA timezone string for a given location.
    Defaults to 'Asia/Kolkata' for Indian regions.
    """
    _, _, _, _, _, tz = get_location_details(location_name)
    return tz or DEFAULT_INDIA_TIMEZONE


def get_local_time(location_name: Optional[str], dt: Optional[datetime] = None) -> Dict[str, Any]:
    """
    Converts a datetime (or current UTC) to the specified location's IANA timezone.
    Returns structured local time payload with formatted strings:
      - formatted: '23 Sep 2026, 09:45 PM IST'
      - time: '09:45 PM'
      - date: '23 Sep 2026'
      - timezone: 'Asia/Kolkata'
      - tz_abbr: 'IST'
    """
    tz_str = get_location_timezone(location_name)
    try:
        target_tz = ZoneInfo(tz_str)
    except Exception:
        target_tz = ZoneInfo(DEFAULT_INDIA_TIMEZONE)
        tz_str = DEFAULT_INDIA_TIMEZONE

    # If dt is not given, start from current UTC
    if dt is None:
        target_dt = datetime.now(target_tz)
    elif dt.tzinfo is None:
        # Naive datetime is assumed UTC from database
        target_dt = dt.replace(tzinfo=timezone.utc).astimezone(target_tz)
    else:
        target_dt = dt.astimezone(target_tz)

    # Timezone abbreviation (e.g. IST)
    tz_abbr = target_dt.strftime("%Z") or "IST"
    day = target_dt.day
    rest = target_dt.strftime("%b %Y, %I:%M %p")
    time_str = target_dt.strftime("%I:%M %p")
    date_str = f"{day} {target_dt.strftime('%b %Y')}"
    formatted = f"{day} {rest} {tz_abbr}"

    return {
        "datetime": target_dt,
        "formatted": formatted,
        "time": f"{time_str} {tz_abbr}",
        "date": date_str,
        "timezone": tz_str,
        "tz_abbr": tz_abbr,
        "iso": target_dt.isoformat()
    }


def format_local_timestamp(ts: Any, location_name: Optional[str] = None, tz_str: Optional[str] = None) -> str:
    """
    Utility to format a database timestamp into the localized format:
    e.g. '23 Sep 2026, 09:45 PM IST'.
    """
    if not ts:
        return "N/A"

    if isinstance(ts, datetime):
        dt = ts
    else:
        dt_parsed = None
        ts_str = str(ts).strip()
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d"):
            try:
                dt_parsed = datetime.strptime(ts_str.split(".")[0], fmt)
                break
            except ValueError:
                continue
        if dt_parsed is None:
            try:
                dt_parsed = datetime.fromisoformat(ts_str)
            except Exception:
                return str(ts)
        dt = dt_parsed

    if not tz_str and location_name:
        tz_str = get_location_timezone(location_name)
    tz_str = tz_str or DEFAULT_INDIA_TIMEZONE

    try:
        loc_tz = ZoneInfo(tz_str)
    except Exception:
        loc_tz = ZoneInfo(DEFAULT_INDIA_TIMEZONE)

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    local_dt = dt.astimezone(loc_tz)
    tz_abbr = "IST" if tz_str == "Asia/Kolkata" else (local_dt.tzname() or "IST")
    return f"{local_dt.day} {local_dt.strftime('%b %Y, %I:%M %p')} {tz_abbr}"


def calculate_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculates great-circle distance between two coordinate pairs using the Haversine formula.
    Returns distance in kilometers rounded to 2 decimal places.
    """
    if lat1 == lat2 and lon1 == lon2:
        return 0.0

    R = 6371.0  # Earth's radius in kilometers
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)

    a = (math.sin(dlat / 2.0) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlon / 2.0) ** 2)

    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(R * c, 2)


def compare_locations(registered_location: str, login_location: str) -> Tuple[str, Optional[float], Optional[str], Optional[str]]:
    """
    Compares registered baseline location with current login location.
    Returns (status, distance_km, reg_canonical, login_canonical) where status is:
      - 'MATCH' (identical canonical district/coordinates, distance = 0.0)
      - 'MISMATCH' (different resolved locations, distance > 0.0)
      - 'LOCATION UNRESOLVED' (one or both locations could not be normalized)
    """
    reg_canonical, reg_lat, reg_lon = get_location_coordinates(registered_location)
    login_canonical, login_lat, login_lon = get_location_coordinates(login_location)

    if not reg_canonical or not login_canonical:
        return ("LOCATION UNRESOLVED", None, reg_canonical, login_canonical)

    if reg_canonical == login_canonical or (reg_lat == login_lat and reg_lon == login_lon):
        return ("MATCH", 0.0, reg_canonical, login_canonical)

    dist = calculate_distance_km(reg_lat, reg_lon, login_lat, login_lon)
    # If coordinates are identical or within 100 meters, count as MATCH
    if dist < 0.1:
        return ("MATCH", 0.0, reg_canonical, login_canonical)

    return ("MISMATCH", dist, reg_canonical, login_canonical)


def get_supported_locations() -> List[str]:
    """Returns a sorted list of all supported canonical location names."""
    _load_data()
    return sorted(list({entry["canonical"] for entry in _CANONICAL_INDEX.values()}))
