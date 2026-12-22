"""
Risk Engine for SIM Swap Defense.
Evaluates multi-factor cybersecurity telemetry to calculate an adaptive risk score (0-100),
assigning categorical risk levels and prescriptive automated security actions.
"""

from typing import Dict, Any, List, Tuple

# Risk Weights per Project Specification
WEIGHT_BASE = 5
WEIGHT_LOCATION_MISMATCH = 20
WEIGHT_LARGE_DISTANCE = 10       # Distance > 500 km
WEIGHT_IMPOSSIBLE_TRAVEL = 30
WEIGHT_SIM_SWAP_DETECTED = 40
WEIGHT_NEW_DEVICE = 10
WEIGHT_OTP_FAILURE = 10          # Per failure, capped at 30


def get_risk_level_and_action(score: int) -> Tuple[str, str]:
    """
    Maps 0-100 risk score to level and prescriptive action:
      0–24:   LOW      -> ALLOW
      25–49:  MEDIUM   -> MONITOR
      50–74:  HIGH     -> STEP-UP VERIFICATION
      75–100: CRITICAL -> BLOCK / REQUIRE VERIFICATION
    """
    if score < 25:
        return ("LOW", "ALLOW")
    elif score < 50:
        return ("MEDIUM", "MONITOR")
    elif score < 75:
        return ("HIGH", "STEP-UP VERIFICATION")
    else:
        return ("CRITICAL", "BLOCK / REQUIRE VERIFICATION")


def calculate_risk(
    location_match: str,
    distance_km: float = 0.0,
    is_impossible_travel: bool = False,
    is_sim_swap: bool = False,
    is_new_device: bool = False,
    otp_failures: int = 0
) -> Dict[str, Any]:
    """
    Calculates composite risk score and produces detailed factor breakdown.
    """
    score = WEIGHT_BASE
    breakdown: List[Dict[str, Any]] = [
        {"factor": "Baseline Telemetry", "points": WEIGHT_BASE, "description": "Standard baseline access risk"}
    ]

    # 1. Location Mismatch
    if location_match == "MISMATCH":
        score += WEIGHT_LOCATION_MISMATCH
        breakdown.append({
            "factor": "Location Mismatch",
            "points": WEIGHT_LOCATION_MISMATCH,
            "description": "Login location diverges from registered baseline"
        })
    elif location_match == "LOCATION UNRESOLVED":
        score += 15
        breakdown.append({
            "factor": "Unresolved Location",
            "points": 15,
            "description": "Declared location could not be verified against telemetry database"
        })

    # 2. Large Distance (> 500 km)
    if distance_km and distance_km > 500.0:
        score += WEIGHT_LARGE_DISTANCE
        breakdown.append({
            "factor": "Large Geographic Separation",
            "points": WEIGHT_LARGE_DISTANCE,
            "description": f"Physical displacement is {distance_km:.1f} km (> 500 km threshold)"
        })

    # 3. Impossible Travel
    if is_impossible_travel:
        score += WEIGHT_IMPOSSIBLE_TRAVEL
        breakdown.append({
            "factor": "Impossible Travel Velocity",
            "points": WEIGHT_IMPOSSIBLE_TRAVEL,
            "description": "Required transit speed exceeds commercial flight physics (> 800 km/h)"
        })

    # 4. SIM Swap Detected
    if is_sim_swap:
        score += WEIGHT_SIM_SWAP_DETECTED
        breakdown.append({
            "factor": "Carrier SIM Swap Trigger",
            "points": WEIGHT_SIM_SWAP_DETECTED,
            "description": "Telecom signaling detected recent IMSI / SIM card replacement"
        })

    # 5. New Device Fingerprint
    if is_new_device:
        score += WEIGHT_NEW_DEVICE
        breakdown.append({
            "factor": "New Device Fingerprint",
            "points": WEIGHT_NEW_DEVICE,
            "description": "User-Agent and device characteristics differ from registered baseline"
        })

    # 6. OTP Failures
    if otp_failures > 0:
        pts = min(otp_failures * WEIGHT_OTP_FAILURE, 30)
        score += pts
        breakdown.append({
            "factor": "Authentication Verification Failures",
            "points": pts,
            "description": f"{otp_failures} failed verification attempt(s)"
        })

    # Clamp score between 0 and 100
    clamped_score = max(0, min(100, score))
    level, action = get_risk_level_and_action(clamped_score)

    return {
        "score": clamped_score,
        "level": level,
        "action": action,
        "breakdown": breakdown
    }
