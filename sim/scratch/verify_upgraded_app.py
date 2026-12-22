"""
Live E2E Verification Script for Upgraded SIM SWAP DEFENSE
Tests:
- API /api/locations (all 28 states + 8 UTs)
- API /api/locations?state=...
- API /api/location-time
- Cascading login authentication flow
- Local time and timezone presentation on dashboard
- Impossible travel with timezone awareness
- SIM Swap attack simulation and OTP step-up verification
- Admin SOC and Security Logs IST display
"""

import sys
import json
import urllib.request
import urllib.parse
from http.cookiejar import CookieJar

if sys.stdout.encoding.lower() != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

BASE_URL = "http://127.0.0.1:5000"

def run_tests():
    print("[1] Testing /api/locations ...")
    req = urllib.request.Request(f"{BASE_URL}/api/locations")
    with urllib.request.urlopen(req) as resp:
        assert resp.status == 200
        data = json.loads(resp.read().decode())
        states = list(data.keys())
        print(f"    States + UTs count: {len(states)}")
        assert len(states) == 36, f"Expected 36 states + UTs, got {len(states)}"
        assert "Karnataka" in states
        assert "Maharashtra" in states
        assert "Delhi" in states
        assert "Jammu and Kashmir" in states
        assert "Ladakh" in states
        print("    States/UTs test PASSED.")

    print("\n[2] Testing /api/locations?state=Karnataka ...")
    req = urllib.request.Request(f"{BASE_URL}/api/locations?state=Karnataka")
    with urllib.request.urlopen(req) as resp:
        assert resp.status == 200
        data = json.loads(resp.read().decode())
        districts = data.get("districts", [])
        print(f"    Karnataka districts count: {len(districts)}")
        assert "Haveri" in districts
        assert "Bengaluru Urban" in districts
        print("    Karnataka districts test PASSED.")

    print("\n[3] Testing /api/location-time ...")
    loc_param = urllib.parse.quote("Haveri, Karnataka, India")
    req = urllib.request.Request(f"{BASE_URL}/api/location-time?location={loc_param}")
    with urllib.request.urlopen(req) as resp:
        assert resp.status == 200
        data = json.loads(resp.read().decode())
        print(f"    Timezone: {data.get('timezone')}")
        print(f"    Formatted Time: {data.get('current_time_formatted')}")
        assert data.get("timezone") == "Asia/Kolkata"
        assert "IST" in data.get("current_time_formatted", "")
        print("    Location-time test PASSED.")

    print("\n[4] Testing Login Flow with Cascading Location (Maharashtra / Mumbai) ...")
    cj = CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

    login_data = urllib.parse.urlencode({
        "email": "user@example.com",
        "password": "Demo@123",
        "state": "Maharashtra",
        "district": "Mumbai",
        "login_location": "Mumbai, Maharashtra, India"
    }).encode()

    req = urllib.request.Request(f"{BASE_URL}/login", data=login_data)
    with opener.open(req) as resp:
        html = resp.read().decode()
        assert resp.status == 200
        print("    Login response received. Checking dashboard telemetry...")
        assert "LOCATION SECURITY TELEMETRY" in html
        assert "LOCAL TIME" in html
        assert "Asia/Kolkata" in html
        assert "IST" in html
        assert "Maharashtra" in html
        assert "Mumbai" in html
        assert "MISMATCH" in html
        assert "546" in html
        assert "IMPOSSIBLE TRAVEL VELOCITY ANALYSIS" in html
        print("    Dashboard telemetry checks PASSED.")

    print("\n[5] Testing SIM Swap Simulation on active session ...")
    req = urllib.request.Request(f"{BASE_URL}/simulate-sim-swap", data=b"", headers={"Content-Type": "application/json"})
    with opener.open(req) as resp:
        assert resp.status == 200
        swap_res = json.loads(resp.read().decode())
        print(f"    SIM Swap Response: {swap_res}")
        assert swap_res.get("success") is True
        assert swap_res.get("sim_status") == "SIM_SWAP_DETECTED"
        demo_otp = swap_res.get("demo_otp")
        challenge_id = swap_res.get("challenge_id")
        assert len(demo_otp) == 6
        print(f"    Generated Demo OTP: {demo_otp}, Challenge ID: {challenge_id}")

    print("\n[6] Testing OTP Verification ...")
    verify_payload = json.dumps({"otp": demo_otp, "challenge_id": challenge_id}).encode()
    req = urllib.request.Request(f"{BASE_URL}/verify-otp", data=verify_payload, headers={"Content-Type": "application/json"})
    with opener.open(req) as resp:
        assert resp.status == 200
        ver_res = json.loads(resp.read().decode())
        print(f"    OTP Verification Response: {ver_res}")
        assert ver_res.get("success") is True
        assert ver_res.get("sim_status") == "SIM_SWAP_VERIFIED"
        print("    OTP verification PASSED.")

    print("\n[7] Testing Admin SOC page IST timestamps ...")
    req = urllib.request.Request(f"{BASE_URL}/admin-soc")
    with opener.open(req) as resp:
        assert resp.status == 200
        admin_html = resp.read().decode()
        assert "TIMESTAMP (IST)" in admin_html
        assert "IST" in admin_html
        print("    Admin SOC IST timestamps PASSED.")

    print("\n[8] Testing Security Logs page IST timestamps ...")
    req = urllib.request.Request(f"{BASE_URL}/security-logs")
    with opener.open(req) as resp:
        assert resp.status == 200
        logs_html = resp.read().decode()
        assert "TIMESTAMP (IST)" in logs_html
        assert "IST" in logs_html
        print("    Security Logs IST timestamps PASSED.")

    print("\n========================================================")
    print("ALL 8 LIVE E2E HTTP VERIFICATION CHECKS PASSED!")
    print("========================================================")

if __name__ == "__main__":
    run_tests()
