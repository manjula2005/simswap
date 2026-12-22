"""
OTP Verification Service for SIM Swap Defense.
Manages cryptographically secure dynamic OTP generation, secure hashing (SHA-256),
lifecycle expiration (5 minutes), brute-force attempt limits (max 5),
and SIM verification states.
"""

import hashlib
import secrets
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional, Tuple

def utc_now() -> datetime:
    """Returns current naive UTC datetime object."""
    return datetime.now(timezone.utc).replace(tzinfo=None)

OTP_EXPIRY_MINUTES = 5
MAX_ATTEMPTS = 5


def generate_otp() -> str:
    """Generates a random cryptographically secure 6-digit numeric OTP string."""
    # secrets.randbelow(900000) + 100000 ensures 100000 to 999999
    return str(secrets.randbelow(900000) + 100000)


def hash_otp(otp: str, salt: str = "sim_defense_salt") -> str:
    """Computes SHA-256 hash of OTP with a deterministic application salt."""
    return hashlib.sha256(f"{salt}:{otp.strip()}".encode("utf-8")).hexdigest()


def create_otp_challenge(user_id: int, conn: sqlite3.Connection) -> Tuple[str, str, datetime]:
    """
    Creates a new OTP challenge in the database.
    Invalidates any previous active challenges for this user.
    Returns (challenge_id, raw_otp, expires_at).
    """
    cursor = conn.cursor()

    # Invalidate previous active challenges
    cursor.execute("""
        UPDATE otp_challenges
        SET status = 'SUPERSEDED'
        WHERE user_id = ? AND status = 'ACTIVE'
    """, (user_id,))

    raw_otp = generate_otp()
    otp_hash_val = hash_otp(raw_otp)
    challenge_id = f"CHAL-{uuid.uuid4().hex[:12].upper()}"
    now = utc_now()
    expires_at = now + timedelta(minutes=OTP_EXPIRY_MINUTES)

    cursor.execute("""
        INSERT INTO otp_challenges (user_id, challenge_id, otp_hash, created_at, expires_at, attempt_count, max_attempts, verified, status)
        VALUES (?, ?, ?, ?, ?, 0, ?, 0, 'ACTIVE')
    """, (user_id, challenge_id, otp_hash_val, now.strftime("%Y-%m-%d %H:%M:%S"), expires_at.strftime("%Y-%m-%d %H:%M:%S"), MAX_ATTEMPTS))

    conn.commit()
    return (challenge_id, raw_otp, expires_at)


def verify_otp_submission(
    user_id: int,
    entered_otp: str,
    conn: sqlite3.Connection,
    challenge_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Verifies an entered OTP for the user.
    Enforces expiration (5 min) and maximum attempt limits (5 attempts).
    Returns dict with verification results and telemetry status.
    """
    cursor = conn.cursor()

    if challenge_id:
        cursor.execute("""
            SELECT id, challenge_id, otp_hash, expires_at, attempt_count, max_attempts, verified, status
            FROM otp_challenges
            WHERE user_id = ? AND challenge_id = ?
        """, (user_id, challenge_id))
    else:
        # Fetch the latest active challenge for this user
        cursor.execute("""
            SELECT id, challenge_id, otp_hash, expires_at, attempt_count, max_attempts, verified, status
            FROM otp_challenges
            WHERE user_id = ? AND status IN ('ACTIVE', 'FAILED')
            ORDER BY id DESC LIMIT 1
        """, (user_id,))

    row = cursor.fetchone()
    if not row:
        return {
            "success": False,
            "status": "NO_ACTIVE_CHALLENGE",
            "message": "No active OTP challenge found. Please trigger a SIM swap simulation to generate one.",
            "remaining_attempts": 0
        }

    c_id, chal_id, stored_hash, exp_str, attempts, max_att, verified, chal_status = row

    # Parse expiration
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            exp_dt = datetime.strptime(str(exp_str).split(".")[0], fmt)
            break
        except ValueError:
            exp_dt = utc_now()

    # Check if locked
    if attempts >= max_att or chal_status == 'LOCKED':
        cursor.execute("UPDATE otp_challenges SET status = 'LOCKED' WHERE id = ?", (c_id,))
        conn.commit()
        return {
            "success": False,
            "status": "LOCKED",
            "message": "OTP VERIFICATION LOCKED: Maximum attempt limit (5 attempts) exceeded for this challenge.",
            "remaining_attempts": 0
        }

    # Check if expired
    if utc_now() > exp_dt or chal_status == 'EXPIRED':
        cursor.execute("UPDATE otp_challenges SET status = 'EXPIRED' WHERE id = ?", (c_id,))
        conn.commit()
        return {
            "success": False,
            "status": "EXPIRED",
            "message": "OTP EXPIRED: The 5-minute security verification window has lapsed.",
            "remaining_attempts": 0
        }

    # Increment attempts
    new_attempts = attempts + 1
    entered_clean = entered_otp.strip() if entered_otp else ""
    submitted_hash = hash_otp(entered_clean)

    # Check match
    if submitted_hash == stored_hash:
        cursor.execute("""
            UPDATE otp_challenges
            SET verified = 1, status = 'VERIFIED', attempt_count = ?
            WHERE id = ?
        """, (new_attempts, c_id))

        # Update user's SIM state
        cursor.execute("""
            UPDATE users
            SET sim_status = 'SIM_SWAP_VERIFIED'
            WHERE id = ?
        """, (user_id,))

        conn.commit()
        return {
            "success": True,
            "status": "VERIFIED",
            "message": "SIM SWAP VERIFICATION ✓ SUCCESSFUL: Telecom identity authenticated successfully.",
            "remaining_attempts": max_att - new_attempts
        }
    else:
        # Failed attempt
        is_now_locked = new_attempts >= max_att
        new_status = 'LOCKED' if is_now_locked else 'FAILED'
        cursor.execute("""
            UPDATE otp_challenges
            SET attempt_count = ?, status = ?
            WHERE id = ?
        """, (new_attempts, new_status, c_id))
        conn.commit()

        remaining = max(0, max_att - new_attempts)
        if is_now_locked:
            return {
                "success": False,
                "status": "LOCKED",
                "message": "OTP VERIFICATION LOCKED: Maximum attempts reached. Please request a new verification challenge.",
                "remaining_attempts": 0
            }
        else:
            return {
                "success": False,
                "status": "INCORRECT",
                "message": f"SIM SWAP VERIFICATION ✕ FAILED: Invalid OTP entered. {remaining} attempt(s) remaining.",
                "remaining_attempts": remaining
            }
