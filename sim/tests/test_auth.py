"""
Automated Integration Tests for Authentication, Multi-User Isolation, and Telemetry Trails:
- User Registration
- Login with MATCH vs MISMATCH
- Multi-User Isolation (User A data never leaks to User B)
- Historical Login Events Immutability (Events retain their individual locations)
- SIM Swap Security Event Generation
"""

import unittest
import os
import sqlite3
from app import app, init_db, DATABASE_PATH, get_location_coordinates


class TestAuthAndTelemetry(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # Configure test environment
        app.config["TESTING"] = True
        app.config["SECRET_KEY"] = "test-secret-sim-defense"

    def setUp(self):
        self.client = app.test_client()
        # Initialize fresh database
        init_db(force=True)

    def test_registration_and_login_match(self):
        """
        1. Register user with baseline location Haveri.
        2. Login with matching location Haveri -> MATCH, 0 km distance.
        """
        # 1. Register
        reg_resp = self.client.post("/register", data={
            "full_name": "Test Candidate",
            "email": "candidate@example.com",
            "phone": "+919888877777",
            "password": "Password@123",
            "registered_location": "Haveri, India"
        }, follow_redirects=True)
        self.assertEqual(reg_resp.status_code, 200)

        # 2. Login with MATCH
        login_resp = self.client.post("/login", data={
            "email": "candidate@example.com",
            "password": "Password@123",
            "login_location": "Haveri, India"
        }, follow_redirects=True)
        self.assertEqual(login_resp.status_code, 200)
        self.assertIn(b"MATCH", login_resp.data)
        self.assertIn(b"0.0 km", login_resp.data)

    def test_login_mismatch_and_distance(self):
        """
        Login with registered Haveri, declared Mumbai -> MISMATCH, ~546 km.
        """
        login_resp = self.client.post("/login", data={
            "email": "user@example.com",  # Seeded user (Registered: Haveri)
            "password": "Demo@123",
            "login_location": "Mumbai, India"
        }, follow_redirects=True)
        self.assertEqual(login_resp.status_code, 200)
        self.assertIn(b"MISMATCH", login_resp.data)
        self.assertIn(b"546", login_resp.data)  # Distance is ~546 km

    def test_multi_user_isolation(self):
        """
        Rule 28: Multi-user isolation.
        User A: Swati (Registered Haveri, Login Mumbai)
        User B: Rohit (Registered Delhi, Login Bengaluru)
        Dashboard A must show User A data and NEVER User B data (Rohit, Delhi).
        Dashboard B must show User B data and NEVER User A data (Swati, Haveri).
        """
        # User A logs in from Mumbai
        with self.client:
            resp_a = self.client.post("/login", data={
                "email": "user@example.com",
                "password": "Demo@123",
                "login_location": "Mumbai, India"
            }, follow_redirects=True)
            self.assertEqual(resp_a.status_code, 200)
            self.assertIn(b"Swati S Dandin", resp_a.data)
            self.assertTrue(b"Mumbai, Maharashtra, India" in resp_a.data or b"Mumbai" in resp_a.data)
            self.assertNotIn(b"Rohit Sharma", resp_a.data)
            self.assertNotIn(b"Delhi", resp_a.data)

        # User B logs in from Bengaluru
        with self.client:
            resp_b = self.client.post("/login", data={
                "email": "rohit@example.com",
                "password": "Rohit@123",
                "login_location": "Bengaluru, India"
            }, follow_redirects=True)
            self.assertEqual(resp_b.status_code, 200)
            self.assertIn(b"Rohit Sharma", resp_b.data)
            self.assertTrue(b"Bengaluru Urban, Karnataka, India" in resp_b.data or b"Bengaluru" in resp_b.data)
            self.assertNotIn(b"Swati S Dandin", resp_b.data)
            self.assertNotIn(b"Haveri", resp_b.data)

    def test_historical_login_events_retain_original_locations(self):
        """
        Rule 7: Every login event must retain its own location permanently.
        Event 1: Haveri
        Event 2: Bengaluru
        Event 3: Mumbai
        Historical events must continue showing Haveri, Bengaluru, Mumbai respectively.
        """
        with self.client:
            # First login
            self.client.post("/login", data={
                "email": "user@example.com",
                "password": "Demo@123",
                "login_location": "Haveri, India"
            })

            # Second login
            self.client.post("/login", data={
                "email": "user@example.com",
                "password": "Demo@123",
                "login_location": "Bengaluru, India"
            })

            # Third login
            self.client.post("/login", data={
                "email": "user@example.com",
                "password": "Demo@123",
                "login_location": "Mumbai, India"
            })

        # Query database directly to inspect historical rows
        conn = sqlite3.connect(DATABASE_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM users WHERE email = 'user@example.com'")
        user_id = cursor.fetchone()["id"]

        cursor.execute("""
            SELECT login_location FROM login_events
            WHERE user_id = ?
            ORDER BY id DESC LIMIT 3
        """, (user_id,))
        rows = [r["login_location"] for r in cursor.fetchall()]
        conn.close()

        # The last three events must reflect Mumbai, Bengaluru, Haveri in reverse chronological order
        self.assertEqual(rows[0], "Mumbai, Maharashtra, India")
        self.assertEqual(rows[1], "Bengaluru Urban, Karnataka, India")
        self.assertEqual(rows[2], "Haveri, Karnataka, India")

    def test_sim_swap_simulation_endpoint(self):
        """
        SIM swap simulation triggers SIM_SWAP_DETECTED event and creates an OTP challenge.
        """
        with self.client:
            self.client.post("/login", data={
                "email": "user@example.com",
                "password": "Demo@123",
                "login_location": "Haveri, India"
            })

            swap_resp = self.client.post("/simulate-sim-swap")
            self.assertEqual(swap_resp.status_code, 200)
            data = swap_resp.get_json()
            self.assertTrue(data["success"])
            self.assertEqual(data["sim_status"], "SIM_SWAP_DETECTED")
            self.assertIn("demo_otp", data)
            self.assertEqual(len(data["demo_otp"]), 6)

            # Verify security event was logged
            conn = sqlite3.connect(DATABASE_PATH)
            cursor = conn.cursor()
            cursor.execute("SELECT event_type FROM security_events WHERE event_type = 'SIM_SWAP_DETECTED'")
            self.assertIsNotNone(cursor.fetchone())
            conn.close()


if __name__ == "__main__":
    unittest.main()
