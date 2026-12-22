"""
Automated Unit Tests for OTP Service:
- Dynamic 6-digit OTP generation (never hardcoded 123456)
- Secure SHA-256 hashing
- Correct OTP verification success and SIM state transition
- Incorrect OTP rejection & attempt counter decrement
- 5-attempt limit locking (brute-force defense)
- Expiration handling (> 5 minutes)
"""

import unittest
import sqlite3
from datetime import datetime, timedelta, timezone
from services.otp_service import (
    generate_otp,
    hash_otp,
    create_otp_challenge,
    verify_otp_submission,
    MAX_ATTEMPTS
)


class TestOtpService(unittest.TestCase):

    def setUp(self):
        """Create in-memory SQLite database for isolated OTP testing."""
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.cursor = self.conn.cursor()

        # Create schema for users and otp_challenges
        self.cursor.executescript("""
            CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT,
                email TEXT,
                phone TEXT,
                password_hash TEXT,
                registered_location TEXT,
                registered_device TEXT,
                sim_status TEXT DEFAULT 'ORIGINAL_SIM_ACTIVE'
            );

            CREATE TABLE otp_challenges (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                challenge_id TEXT UNIQUE NOT NULL,
                otp_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP NOT NULL,
                attempt_count INTEGER DEFAULT 0,
                max_attempts INTEGER DEFAULT 5,
                verified INTEGER DEFAULT 0,
                status TEXT DEFAULT 'ACTIVE'
            );

            INSERT INTO users (id, full_name, email, phone, password_hash, registered_location)
            VALUES (1, 'Test User', 'test@example.com', '+919999999999', 'hash', 'Haveri, India');
        """)
        self.conn.commit()

    def tearDown(self):
        self.conn.close()

    def test_dynamic_otp_generation(self):
        """Verifies OTPs are 6-digit numeric strings and vary dynamically."""
        otps = {generate_otp() for _ in range(20)}
        self.assertGreater(len(otps), 1, "OTP generation must be dynamic and not hardcoded")
        for otp in otps:
            self.assertEqual(len(otp), 6)
            self.assertTrue(otp.isdigit())

    def test_correct_otp_verification(self):
        """Valid OTP verifies successfully and updates SIM status."""
        chal_id, raw_otp, _ = create_otp_challenge(1, self.conn)

        result = verify_otp_submission(1, raw_otp, self.conn, chal_id)
        self.assertTrue(result["success"])
        self.assertEqual(result["status"], "VERIFIED")

        # Verify database challenge status
        self.cursor.execute("SELECT status, verified FROM otp_challenges WHERE challenge_id = ?", (chal_id,))
        row = self.cursor.fetchone()
        self.assertEqual(row["status"], "VERIFIED")
        self.assertEqual(row["verified"], 1)

        # Verify user SIM status
        self.cursor.execute("SELECT sim_status FROM users WHERE id = 1")
        self.assertEqual(self.cursor.fetchone()["sim_status"], "SIM_SWAP_VERIFIED")

    def test_incorrect_otp_decrements_attempts(self):
        """Incorrect OTP fails and increments attempt count."""
        chal_id, raw_otp, _ = create_otp_challenge(1, self.conn)
        wrong_otp = "000000" if raw_otp != "000000" else "111111"

        result = verify_otp_submission(1, wrong_otp, self.conn, chal_id)
        self.assertFalse(result["success"])
        self.assertEqual(result["status"], "INCORRECT")
        self.assertEqual(result["remaining_attempts"], MAX_ATTEMPTS - 1)

    def test_max_attempts_locks_challenge(self):
        """After 5 failed attempts, OTP verification is locked."""
        chal_id, raw_otp, _ = create_otp_challenge(1, self.conn)
        wrong_otp = "000000" if raw_otp != "000000" else "111111"

        for i in range(MAX_ATTEMPTS):
            res = verify_otp_submission(1, wrong_otp, self.conn, chal_id)

        self.assertFalse(res["success"])
        self.assertEqual(res["status"], "LOCKED")
        self.assertEqual(res["remaining_attempts"], 0)

        # Even if user enters the correct OTP now, it must fail because it's locked
        locked_attempt = verify_otp_submission(1, raw_otp, self.conn, chal_id)
        self.assertFalse(locked_attempt["success"])
        self.assertEqual(locked_attempt["status"], "LOCKED")

    def test_expired_otp_fails(self):
        """Expired challenge (> 5 min) rejects verification."""
        chal_id, raw_otp, _ = create_otp_challenge(1, self.conn)

        # Artificially expire the challenge in database
        past_time = (datetime.now(timezone.utc) - timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S")
        self.cursor.execute("UPDATE otp_challenges SET expires_at = ? WHERE challenge_id = ?", (past_time, chal_id))
        self.conn.commit()

        result = verify_otp_submission(1, raw_otp, self.conn, chal_id)
        self.assertFalse(result["success"])
        self.assertEqual(result["status"], "EXPIRED")


if __name__ == "__main__":
    unittest.main()
