"""
Impossible Travel Velocity Analysis Service for SIM Swap Defense.
Detects physical travel velocity anomalies between sequential logins of the same user.
Formula: velocity_kmh = distance_km / elapsed_hours
Threshold: default 800 km/h
Uses Python timezone-aware datetime calculations throughout.
"""

from datetime import datetime, timezone
from typing import Dict, Any, Optional
from services.location_service import (
    calculate_distance_km,
    get_location_coordinates,
    normalize_location,
    format_local_timestamp,
    get_location_timezone
)

DEFAULT_VELOCITY_THRESHOLD_KMH = 800.0


def parse_timestamp_aware(ts: Any) -> Optional[datetime]:
    """
    Parses timestamp into a timezone-aware UTC datetime object.
    If string or naive, sets tzinfo=timezone.utc.
    If already timezone-aware, converts to UTC.
    """
    if not ts:
        return None

    if isinstance(ts, datetime):
        if ts.tzinfo is None:
            return ts.replace(tzinfo=timezone.utc)
        return ts.astimezone(timezone.utc)

    ts_str = str(ts).strip()
    dt_parsed = None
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
            return None

    if dt_parsed.tzinfo is None:
        return dt_parsed.replace(tzinfo=timezone.utc)
    return dt_parsed.astimezone(timezone.utc)


def evaluate_travel_velocity(
    prev_event: Optional[Dict[str, Any]],
    current_location: str,
    current_time: Any,
    threshold_kmh: float = DEFAULT_VELOCITY_THRESHOLD_KMH
) -> Dict[str, Any]:
    """
    Evaluates travel velocity between the previous successful login event and the current login.
    Uses strictly timezone-aware datetimes for mathematical time-delta calculations.

    Returns dict containing:
      - status: 'IMPOSSIBLE TRAVEL DETECTED', 'PLAUSIBLE TRAVEL VELOCITY', or 'INSUFFICIENT DATA'
      - is_impossible: bool (True only if impossible travel detected)
      - distance_km: float or None
      - elapsed_minutes: float or None
      - elapsed_hours: float or None
      - velocity_kmh: float or None
      - threshold_kmh: float
      - prev_location: str
      - current_location: str
      - prev_time_formatted: str or None
      - current_time_formatted: str or None
      - message: str
    """
    curr_canonical, curr_lat, curr_lon = get_location_coordinates(current_location)
    curr_dt = parse_timestamp_aware(current_time) or datetime.now(timezone.utc)

    # Rule 11: If no previous successful login available
    if not prev_event:
        return {
            "status": "INSUFFICIENT DATA",
            "is_impossible": False,
            "distance_km": None,
            "elapsed_minutes": None,
            "elapsed_hours": None,
            "velocity_kmh": None,
            "threshold_kmh": threshold_kmh,
            "prev_location": "No historical login available",
            "current_location": curr_canonical or current_location,
            "prev_time_formatted": "N/A",
            "current_time_formatted": format_local_timestamp(curr_dt, current_location),
            "message": "First login event or no prior login telemetry exists for this user."
        }

    prev_loc_raw = prev_event.get("login_location")
    prev_canonical, prev_lat, prev_lon = get_location_coordinates(prev_loc_raw)
    prev_dt = parse_timestamp_aware(prev_event.get("timestamp"))

    if not prev_canonical or not curr_canonical or not prev_dt:
        return {
            "status": "INSUFFICIENT DATA",
            "is_impossible": False,
            "distance_km": None,
            "elapsed_minutes": None,
            "elapsed_hours": None,
            "velocity_kmh": None,
            "threshold_kmh": threshold_kmh,
            "prev_location": prev_loc_raw or "Unknown",
            "current_location": curr_canonical or current_location,
            "prev_time_formatted": "N/A",
            "current_time_formatted": format_local_timestamp(curr_dt, current_location),
            "message": "Cannot calculate velocity due to unresolved coordinates or timestamps."
        }

    # Calculate distance in km using Haversine
    distance_km = calculate_distance_km(prev_lat, prev_lon, curr_lat, curr_lon)

    # Timezone-aware elapsed time calculation
    time_diff = (curr_dt - prev_dt).total_seconds()
    # Floor to 1 second to handle immediate execution or sequential sub-second events
    if time_diff < 1.0:
        time_diff = 1.0

    elapsed_hours = time_diff / 3600.0
    elapsed_minutes = round(time_diff / 60.0, 1)

    if distance_km == 0.0:
        velocity_kmh = 0.0
    else:
        velocity_kmh = round(distance_km / elapsed_hours, 1)

    is_impossible = velocity_kmh > threshold_kmh

    prev_formatted = format_local_timestamp(prev_dt, prev_canonical)
    curr_formatted = format_local_timestamp(curr_dt, curr_canonical)

    if is_impossible:
        status = "IMPOSSIBLE TRAVEL DETECTED"
        message = (
            f"Physical travel velocity anomaly detected! {distance_km} km traversed in "
            f"{elapsed_minutes} minutes requires {velocity_kmh} km/h (exceeds {threshold_kmh} km/h threshold)."
        )
    else:
        status = "PLAUSIBLE TRAVEL VELOCITY"
        message = f"Physical travel speed of {velocity_kmh} km/h within normal aviation/ground limits."

    return {
        "status": status,
        "is_impossible": is_impossible,
        "distance_km": distance_km,
        "elapsed_minutes": elapsed_minutes,
        "elapsed_hours": round(elapsed_hours, 3),
        "velocity_kmh": velocity_kmh,
        "threshold_kmh": threshold_kmh,
        "prev_location": prev_canonical,
        "current_location": curr_canonical,
        "prev_time_formatted": prev_formatted,
        "current_time_formatted": curr_formatted,
        "message": message
    }
