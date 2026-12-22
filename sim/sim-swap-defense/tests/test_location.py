"""
Automated Unit Tests for Location Service:
- Verification of all 28 Indian States & 8 Union Territories
- District hierarchy and coordinate lookup
- Canonical normalization (e.g. Bangalore -> Bengaluru Urban, Haveri, India -> Haveri, Karnataka, India)
- Haversine distance calculation (Haveri to Mumbai ~546 km, identical = 0.0 km)
- Backward compatibility: Registered 'Haveri, India' matches 'Haveri, Karnataka, India'
- IANA Timezone resolution (Asia/Kolkata / IST) and localized formatting
- State isolation (changing state changes district candidates)
"""

import unittest
from services.location_service import (
    normalize_location,
    calculate_distance_km,
    compare_locations,
    get_location_coordinates,
    get_location_details,
    get_location_timezone,
    get_local_time,
    get_hierarchy
)

ALL_28_STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh",
    "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand",
    "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur",
    "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab",
    "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
    "Uttar Pradesh", "Uttarakhand", "West Bengal"
]

ALL_8_UTS = [
    "Andaman and Nicobar Islands", "Chandigarh",
    "Dadra and Nagar Haveli and Daman and Diu", "Delhi",
    "Jammu and Kashmir", "Ladakh", "Lakshadweep", "Puducherry"
]


class TestLocationService(unittest.TestCase):

    def test_all_28_states_and_8_uts_present(self):
        """Verifies that all 28 Indian States and 8 Union Territories exist in the dataset."""
        hierarchy = get_hierarchy()
        states = hierarchy.get("states", {})
        uts = hierarchy.get("union_territories", {})

        for state in ALL_28_STATES:
            self.assertIn(state, states, f"State '{state}' must exist in location hierarchy")
            self.assertGreater(len(states[state]["districts"]), 0, f"State '{state}' must have districts")
            self.assertEqual(states[state]["timezone"], "Asia/Kolkata")

        for ut in ALL_8_UTS:
            self.assertIn(ut, uts, f"Union Territory '{ut}' must exist in location hierarchy")
            self.assertGreater(len(uts[ut]["districts"]), 0, f"Union Territory '{ut}' must have districts")
            self.assertEqual(uts[ut]["timezone"], "Asia/Kolkata")

    def test_normalization_and_aliases(self):
        """Tests that aliases, legacy inputs, and casing resolve to canonical 3-tier locations."""
        self.assertEqual(normalize_location("haveri"), "Haveri, Karnataka, India")
        self.assertEqual(normalize_location("Haveri"), "Haveri, Karnataka, India")
        self.assertEqual(normalize_location("Haveri, India"), "Haveri, Karnataka, India")
        self.assertEqual(normalize_location("Haveri, Karnataka, India"), "Haveri, Karnataka, India")

        # Bengaluru / Bangalore
        self.assertEqual(normalize_location("Bangalore"), "Bengaluru Urban, Karnataka, India")
        self.assertEqual(normalize_location("bangalore, india"), "Bengaluru Urban, Karnataka, India")
        self.assertEqual(normalize_location("Bengaluru"), "Bengaluru Urban, Karnataka, India")
        self.assertEqual(normalize_location("Bengaluru, India"), "Bengaluru Urban, Karnataka, India")

        # Delhi / New Delhi
        self.assertEqual(normalize_location("Delhi"), "New Delhi, Delhi, India")
        self.assertEqual(normalize_location("New Delhi"), "New Delhi, Delhi, India")

        # Mumbai / Bombay
        self.assertEqual(normalize_location("Mumbai"), "Mumbai, Maharashtra, India")
        self.assertEqual(normalize_location("bombay"), "Mumbai, Maharashtra, India")

        # Others
        self.assertEqual(normalize_location("Pune"), "Pune, Maharashtra, India")
        self.assertEqual(normalize_location("Chennai"), "Chennai, Tamil Nadu, India")
        self.assertEqual(normalize_location("Kolkata"), "Kolkata, West Bengal, India")

    def test_unknown_location(self):
        """Unknown or unmapped locations return None."""
        self.assertIsNone(normalize_location("Atlantis"))
        self.assertIsNone(normalize_location(""))
        self.assertIsNone(normalize_location(None))

    def test_backward_compatibility_match(self):
        """
        Crucial requirement:
        User registered as 'Haveri, India' logging in as 'Haveri, Karnataka, India'
        must yield MATCH and exactly 0.0 km distance.
        """
        status, dist, reg_canon, login_canon = compare_locations("Haveri, India", "Haveri, Karnataka, India")
        self.assertEqual(status, "MATCH")
        self.assertEqual(dist, 0.0)
        self.assertEqual(reg_canon, login_canon)

        # Same location with different casing
        status2, dist2, _, _ = compare_locations("Haveri, India", "haveri")
        self.assertEqual(status2, "MATCH")
        self.assertEqual(dist2, 0.0)

    def test_haveri_to_mumbai_distance(self):
        """
        Tests that Haveri to Mumbai calculates approximately 540-550 km (~546 km).
        """
        _, h_lat, h_lon = get_location_coordinates("Haveri, Karnataka, India")
        _, m_lat, m_lon = get_location_coordinates("Mumbai, Maharashtra, India")

        dist = calculate_distance_km(h_lat, h_lon, m_lat, m_lon)
        self.assertGreater(dist, 535.0)
        self.assertLess(dist, 555.0)

        status, comp_dist, _, _ = compare_locations("Haveri, Karnataka, India", "Mumbai, Maharashtra, India")
        self.assertEqual(status, "MISMATCH")
        self.assertEqual(comp_dist, dist)

    def test_timezone_and_local_time(self):
        """Tests that location returns Asia/Kolkata timezone and formatted IST string."""
        tz = get_location_timezone("Haveri, Karnataka, India")
        self.assertEqual(tz, "Asia/Kolkata")

        tz_delhi = get_location_timezone("New Delhi, Delhi, India")
        self.assertEqual(tz_delhi, "Asia/Kolkata")

        time_payload = get_local_time("Haveri, Karnataka, India")
        self.assertEqual(time_payload["timezone"], "Asia/Kolkata")
        self.assertEqual(time_payload["tz_abbr"], "IST")
        self.assertIn("IST", time_payload["formatted"])
        self.assertIn("2026", time_payload["formatted"])

    def test_state_isolation(self):
        """Tests that changing state yields distinct district candidates without overlap."""
        hierarchy = get_hierarchy()
        karnataka_districts = set(hierarchy["states"]["Karnataka"]["districts"].keys())
        maharashtra_districts = set(hierarchy["states"]["Maharashtra"]["districts"].keys())

        self.assertIn("Haveri", karnataka_districts)
        self.assertNotIn("Haveri", maharashtra_districts)

        self.assertIn("Mumbai", maharashtra_districts)
        self.assertNotIn("Mumbai", karnataka_districts)


if __name__ == "__main__":
    unittest.main()
