"""
Automated Unit Tests for Impossible Travel Velocity Analysis:
- First login gives INSUFFICIENT DATA (does not report 0 km/h or impossible travel)
- Plausible travel velocity (< 800 km/h)
- Impossible travel velocity (> 800 km/h, e.g. Haveri to Mumbai in 20 minutes)
- Timezone-aware elapsed time verification (IST timestamps mathematically evaluated)
"""

import unittest
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from services.impossible_travel import evaluate_travel_velocity

IST = ZoneInfo("Asia/Kolkata")


class TestImpossibleTravel(unittest.TestCase):

    def test_first_login_insufficient_data(self):
        """
        Rule 11: If there is no previous successful login:
        Previous Session: No historical login available
        Impossible Travel: INSUFFICIENT DATA
        Do not incorrectly report 0 km/h or impossible travel.
        """
        result = evaluate_travel_velocity(
            prev_event=None,
            current_location="Mumbai, Maharashtra, India",
            current_time=datetime.now(timezone.utc)
        )
        self.assertEqual(result["status"], "INSUFFICIENT DATA")
        self.assertFalse(result["is_impossible"])
        self.assertIsNone(result["velocity_kmh"])
        self.assertEqual(result["prev_location"], "No historical login available")

    def test_plausible_travel(self):
        """
        Tests plausible ground/air travel:
        Haveri to Bengaluru (~334 km) in 4 hours = ~83.5 km/h (< 800 km/h threshold).
        """
        prev_time = datetime(2026, 9, 23, 10, 0, 0, tzinfo=timezone.utc)
        curr_time = datetime(2026, 9, 23, 14, 0, 0, tzinfo=timezone.utc)  # 4 hours later

        prev_event = {
            "login_location": "Haveri, Karnataka, India",
            "timestamp": prev_time
        }

        result = evaluate_travel_velocity(
            prev_event=prev_event,
            current_location="Bengaluru Urban, Karnataka, India",
            current_time=curr_time,
            threshold_kmh=800.0
        )

        self.assertEqual(result["status"], "PLAUSIBLE TRAVEL VELOCITY")
        self.assertFalse(result["is_impossible"])
        self.assertIsNotNone(result["velocity_kmh"])
        self.assertLess(result["velocity_kmh"], 800.0)
        self.assertGreater(result["velocity_kmh"], 50.0)

    def test_impossible_travel_haveri_to_mumbai(self):
        """
        Previous Login: Haveri, Karnataka (~546 km to Mumbai)
        Current Login: Mumbai, Maharashtra
        Elapsed: 20 minutes (0.333 hours)
        Required velocity: ~1638 km/h (> 800 km/h threshold)
        Travel Status: IMPOSSIBLE TRAVEL DETECTED
        """
        prev_time = datetime(2026, 9, 23, 12, 0, 0, tzinfo=timezone.utc)
        curr_time = datetime(2026, 9, 23, 12, 20, 0, tzinfo=timezone.utc)  # 20 minutes later

        prev_event = {
            "login_location": "Haveri, Karnataka, India",
            "timestamp": prev_time
        }

        result = evaluate_travel_velocity(
            prev_event=prev_event,
            current_location="Mumbai, Maharashtra, India",
            current_time=curr_time,
            threshold_kmh=800.0
        )

        self.assertEqual(result["status"], "IMPOSSIBLE TRAVEL DETECTED")
        self.assertTrue(result["is_impossible"])
        self.assertGreater(result["velocity_kmh"], 1500.0)
        self.assertLess(result["velocity_kmh"], 1700.0)

    def test_timezone_aware_elapsed_time_ist(self):
        """
        Section 7 requirement:
        Previous login: Haveri at 06:00 PM IST
        Current login: Bengaluru at 09:00 PM IST
        Elapsed time should be calculated as exactly 3.0 hours using timezone-aware datetimes.
        """
        prev_time = datetime(2026, 9, 23, 18, 0, 0, tzinfo=IST)
        curr_time = datetime(2026, 9, 23, 21, 0, 0, tzinfo=IST)

        prev_event = {
            "login_location": "Haveri, Karnataka, India",
            "timestamp": prev_time
        }

        result = evaluate_travel_velocity(
            prev_event=prev_event,
            current_location="Bengaluru Urban, Karnataka, India",
            current_time=curr_time
        )

        self.assertEqual(result["elapsed_hours"], 3.0)
        self.assertEqual(result["elapsed_minutes"], 180.0)
        self.assertEqual(result["status"], "PLAUSIBLE TRAVEL VELOCITY")
        self.assertIn("IST", result["prev_time_formatted"])
        self.assertIn("IST", result["current_time_formatted"])


if __name__ == "__main__":
    unittest.main()
