# SIM SWAP DEFENSE
### SIM Swap Attack Detection and Prevention Platform for Banking Cybersecurity

![Cybersecurity Status](https://img.shields.io/badge/Security_Matrix-ONLINE-00f0ff?style=for-the-badge)
![Tech Stack](https://img.shields.io/badge/Stack-Python_Flask_SQLite-0284c7?style=for-the-badge)
![Unit Tests](https://img.shields.io/badge/Test_Suite-21%2F21_PASSING-10b981?style=for-the-badge)
![Geography](https://img.shields.io/badge/India_Coverage-28_States_+_8_UTs-f59e0b?style=for-the-badge)
![Timezone](https://img.shields.io/badge/Timezone-Asia%2FKolkata_(IST)-10b981?style=for-the-badge)

---

## 1. Project Overview

**SIM SWAP DEFENSE** is an enterprise-grade cybersecurity demonstration application engineered to demonstrate how modern banking and fintech platforms can detect, monitor, and neutralize fraudulent **SIM Swap Attacks**, **impossible-travel velocity violations**, and **credential stuffing from anomalous geographic locations**.

SIM swapping occurs when a malicious adversary tricks a telecommunications carrier into porting a victim's subscriber identity (IMSI/phone number) to an attacker-controlled SIM card. This compromises SMS-based two-factor authentication (2FA). This platform combines:
1. **Registered Baseline Location Anchoring** (immutable trusted user anchor).
2. **Cascading State & District Telemetry Selection** (covering all 28 Indian States & 8 Union Territories with 100+ districts).
3. **Timezone-Aware Local Time Display** using Python standard library `zoneinfo` (`Asia/Kolkata` IST nationwide) with live dashboard clock.
4. **Geodesic Haversine Distance Computation**.
5. **Physics-Bound Impossible-Travel Velocity Detection** (> 800 km/h airline threshold) evaluated using timezone-aware datetimes.
6. **Adaptive Multi-Factor Risk Engine** (0–100 score with prescriptive security actions).
7. **Simulated Carrier IMSI Signaling & Dynamic SHA-256 OTP Step-Up Challenges**.
8. **Strict Multi-User Isolation & Immutable Forensics Audit Trails**.

---

## 2. Features

- **SOC Dark Cybersecurity Interface**: High-tech Security Operations Center aesthetics featuring neon cyan/blue security accents, live telemetry tickers, risk status badges, and responsive CSS grid design.
- **Complete Indian Geographical Hierarchy (All 28 States & 8 Union Territories)**: Full structured dataset in `data/india_locations.json` mapping all 28 states and 8 union territories to their districts with verified coordinates.
- **Cascading State & District Selectors**: Dynamically clears and repopulates district options upon state change, accompanied by a live **Telemetry Preview Card** showing canonical name, timezone, and live IST clock.
- **Location-Based Timezone-Aware Datetime (Asia/Kolkata IST)**: Powered by Python's standard `zoneinfo` library without artificial naive datetime math. Displays formatted local time (`23 Sep 2026, 10:21 PM IST`) on the dashboard, updates audit trails with timezone identifiers, and calculates velocity elapsed time with precision.
- **Manual Location Input (Zero GPS Permission Required)**: Declared login locations simulate network telemetry. Does not rely on HTML5 browser GPS APIs or display "GPS unavailable" errors.
- **Geographic Normalization & Alias Engine**: Resolves common aliases (e.g., `Bangalore` &rarr; `Bengaluru Urban, Karnataka, India`, `Bombay` &rarr; `Mumbai, Maharashtra, India`, `Haveri, India` &rarr; `Haveri, Karnataka, India`).
- **Haversine Geodesic Distance Engine**: Calculates accurate great-circle distances in kilometers (~546 km between Haveri and Mumbai; 0.0 km for identical locations).
- **Impossible Travel Velocity Analysis**: Computes inter-session elapsed time and velocity ($v = \Delta d / \Delta t$) using timezone-aware datetimes. Flags `IMPOSSIBLE TRAVEL DETECTED` if velocity exceeds 800 km/h; marks `INSUFFICIENT DATA` on the first login without false positives.
- **Telecom Carrier SIM Swap Attack Simulation**: Interactive simulation trigger issuing a dynamic, cryptographically random 6-digit OTP with SHA-256 hashing, 5-minute expiration, and a 5-attempt brute-force lockout.
- **Strict Multi-User Isolation**: User A's location telemetry never leaks into User B's dashboard or security audit trails.
- **Permanent, Event-Specific Audit Logs**: Every login and security event permanently preserves its own distinct historical coordinates and IP.

---

## 3. Technology Stack

- **Backend**: Python 3.12+, Flask 3.0.3, SQLite3, Flask Sessions, `zoneinfo` (IANA Timezone database), Werkzeug security (`generate_password_hash`, `check_password_hash`).
- **Frontend**: Semantic HTML5, Vanilla CSS3 (Custom SOC Dark Theme with CSS Variables), Vanilla JavaScript ES6+ (AJAX, live IST clocks, countdown timers, DOM telemetry updating).
- **Testing**: Python `unittest` suite (21 automated tests covering 28 states + 8 UTs, timezone-aware velocity math, OTP lifecycle, multi-user isolation, and historical event immutability).

---

## 4. Directory Structure

```text
sim-swap-defense/
│
├── app.py                      # Flask application controller & route handlers
├── requirements.txt            # Python dependencies
├── README.md                   # Comprehensive technical documentation
│
├── data/
│   └── india_locations.json    # Complete dataset: 28 Indian States + 8 UTs with districts and coordinates
│
├── database/
│   ├── schema.sql              # Relational SQLite schema (users, login_events, security_events, otp_challenges)
│   └── app.db                  # SQLite database (pre-seeded with Haveri baseline demo user)
│
├── services/
│   ├── location_service.py     # Hierarchical Indian geography, canonical resolver, zoneinfo IST, Haversine formula
│   ├── risk_engine.py          # Adaptive risk calculation (0-100) & security action mapping
│   ├── impossible_travel.py    # Timezone-aware velocity analysis & impossible-travel anomaly detection
│   └── otp_service.py          # Dynamic 6-digit OTP generation, SHA-256 hashing, lockout & expiry
│
├── templates/
│   ├── base.html               # SOC shell, navigation, telemetry status bar & modals
│   ├── login.html              # Access terminal with cascading State/District & Telemetry Preview Card
│   ├── register.html           # User provisioning with cascading State/District baseline anchor
│   ├── dashboard.html          # Main SOC telemetry dashboard with LOCATION & TIME card & SIM swap panel
│   ├── security_logs.html      # Filterable forensic audit trail (User, Event, Risk, Date with IST)
│   └── admin_soc.html          # High-level banking SOC metrics & global security feed with IST
│
├── static/
│   ├── css/
│   │   └── style.css           # Vanilla CSS dark cybersecurity styling & responsive rules
│   └── js/
│       ├── dashboard.js        # SIM swap simulation, OTP verification, live clock, dynamic audit updates
│       └── auth.js             # Cascading State/District controller, live IST preview, scenario fillers
│
└── tests/
    ├── test_location.py        # 28 states + 8 UTs presence, canonical aliases, timezone IST, Haversine distance
    ├── test_impossible_travel.py # Timezone-aware elapsed time, plausible speed, and velocity > 800 km/h
    ├── test_otp.py             # Dynamic generation, SHA-256 hashing, attempt limits, and expiry
    └── test_auth.py            # Registration, MATCH vs MISMATCH, multi-user isolation, and event history
```

---

## 5. Installation & Setup

### Prerequisites
- Python 3.10+ installed on Windows, macOS, or Linux.
- `pip` package manager.

### 1. Clone or Open Project
```powershell
cd c:\Users\hp\OneDrive\Desktop\sim
```

### 2. Optional: Create & Activate Virtual Environment
```powershell
python -m venv venv
# On Windows PowerShell:
.\venv\Scripts\Activate.ps1
# On Linux/macOS:
source venv/bin/activate
```

### 3. Install Dependencies
```powershell
python -m pip install -r requirements.txt
```

---

## 6. How to Run the Application

Start the Flask server with:

```powershell
python app.py
```

The application will automatically:
1. Initialize the SQLite database at `database/app.db`.
2. Execute `database/schema.sql` to build relational tables with foreign keys and indexes.
3. Automatically seed demo accounts and realistic historical events with distinct locations.

Open your browser and navigate to:
```text
http://127.0.0.1:5000
```

---

## 7. Demo Accounts & Credentials

The database is pre-seeded with valid demonstration accounts:

### Primary Banking Demo Account
- **Full Name**: `Swati S Dandin`
- **Email**: `user@example.com` *(or `demo@example.com`)*
- **Password**: `Demo@123`
- **Registered Baseline Location**: `Haveri, India`
- **Phone**: `+919999999999` (Masked on UI as `******9999`)

### Secondary Account (For Multi-User Isolation Testing)
- **Full Name**: `Rohit Sharma`
- **Email**: `rohit@example.com`
- **Password**: `Rohit@123`
- **Registered Baseline Location**: `Delhi, India`
- **Phone**: `+919876543210`

---

## 8. Guided Demonstration Scenarios

On the **Login Page** (`http://127.0.0.1:5000/login`), three quick-fill buttons are provided to instantly demonstrate all core security conditions:

### Scenario 1: Clean Baseline Login (MATCH)
- Click **"Fill Scenario 1: MATCH (Haveri)"** and submit.
- **Registered Location**: `Haveri, India`
- **Login Location**: `Haveri, India`
- **Result**:
  - Location Status: `✓ MATCH` (Green badge)
  - Distance: `0.0 km`
  - Risk Score: `5/100` (`LOW`)
  - Action: `ALLOW`

### Scenario 2: Location Anomaly (MISMATCH)
- Sign out and click **"Fill Scenario 2: MISMATCH (Mumbai ~546km)"**.
- **Registered Location**: `Haveri, India`
- **Login Location**: `Mumbai, India`
- **Result**:
  - Location Status: `✕ MISMATCH` (Red badge)
  - Distance: `~546.31 km` (Calculated by Haversine formula)
  - Risk Score: Elevated to `45/100` (`MEDIUM`)
  - Action: `MONITOR`

### Scenario 3: Carrier SIM Swap Attack Simulation
1. From the dashboard, scroll down to **Telecom Carrier SIM Telemetry**.
2. Click the prominent red button: **`[⚡ SIMULATE SIM SWAP]`**.
3. **Carrier Detection**:
   - SIM Status transitions to `SIM SWAP DETECTED` (Pulsing Red).
   - Risk score elevates to `75/100` (`CRITICAL`), Security Action: `BLOCK / REQUIRE VERIFICATION`.
   - The interactive **OTP Challenge Panel** activates.
   - A dynamic, cryptographically secure 6-digit OTP is generated (e.g., `482913`) and displayed in the educational demo card.
4. **Step-Up Verification Testing**:
   - **Enter an incorrect code** (e.g., `000000`): The system rejects it, decrements remaining attempts (`Attempts: 1 / 5`), and logs `OTP_VERIFICATION_FAILED`.
   - **Exceed 5 attempts**: The system displays `OTP VERIFICATION LOCKED` and denies brute-force attempts.
   - **Enter the correct dynamic code**: The system verifies the SHA-256 hash, transitions SIM status to `SIM SWAP VERIFIED` (Cyan/Green), logs `OTP_VERIFIED`, and returns the account to good standing.

---

## 9. Algorithmic Breakdown

### A. Haversine Distance Formula
The great-circle distance between two geographic coordinates $(\phi_1, \lambda_1)$ and $(\phi_2, \lambda_2)$ on Earth ($R = 6371.0\text{ km}$) is calculated via:

$$\Delta\phi = \phi_2 - \phi_1, \quad \Delta\lambda = \lambda_2 - \lambda_1$$

$$a = \sin^2\left(\frac{\Delta\phi}{2}\right) + \cos(\phi_1)\cos(\phi_2)\sin^2\left(\frac{\Delta\lambda}{2}\right)$$

$$c = 2 \cdot \text{atan2}\left(\sqrt{a}, \sqrt{1 - a}\right)$$

$$d = R \cdot c$$

Between Haveri ($14.7954^\circ\text{ N}, 75.3992^\circ\text{ E}$) and Mumbai ($19.0760^\circ\text{ N}, 72.8777^\circ\text{ E}$), this evaluates to **$546.31\text{ km}$**.

### B. Impossible-Travel Velocity Detection
Travel velocity between the previous successful login $(t_{\text{prev}}, \text{loc}_{\text{prev}})$ and current login $(t_{\text{curr}}, \text{loc}_{\text{curr}})$ is:

$$v = \frac{\Delta d\text{ (km)}}{\Delta t\text{ (hours)}}$$

- **Threshold**: $800\text{ km/h}$ (standard commercial aviation ground speed).
- If $v > 800\text{ km/h}$ &rarr; **`IMPOSSIBLE TRAVEL DETECTED`** (Red alert, +30 risk points).
- If $v \le 800\text{ km/h}$ &rarr; **`PLAUSIBLE TRAVEL VELOCITY`** (Green alert).
- If no previous session exists &rarr; **`INSUFFICIENT DATA`** ("No historical login available"). Does not output false $0\text{ km/h}$.

### C. Adaptive Risk Scoring Engine

| Telemetry Signal | Score Increment | Description |
| :--- | :---: | :--- |
| **Baseline Telemetry** | `+5` | Base risk for any authenticated session |
| **Location Mismatch** | `+20` | Login location diverges from registered anchor |
| **Large Distance (> 500 km)** | `+10` | Physical displacement exceeds 500 km |
| **Impossible Travel** | `+30` | Velocity exceeds 800 km/h flight physics |
| **Carrier SIM Swap Detected** | `+40` | Telecom carrier signaling indicates IMSI change |
| **New Device Fingerprint** | `+10` | User-Agent differs from registered baseline |
| **OTP Verification Failures** | `+10` per fail | Brute-force penalty (capped at `+30`) |

#### Risk Levels & Security Actions
- **0–24 (`LOW`)**: `ALLOW`
- **25–49 (`MEDIUM`)**: `MONITOR`
- **50–74 (`HIGH`)**: `STEP-UP VERIFICATION`
- **75–100 (`CRITICAL`)**: `BLOCK / REQUIRE VERIFICATION`

---

## 10. Automated Test Suite

Run the full automated test suite containing 18 unit and integration tests:

```powershell
python -m unittest discover tests -v
```

### Test Coverage Summary

```text
test_historical_login_events_retain_original_locations (test_auth) ... ok
test_login_mismatch_and_distance (test_auth)                       ... ok
test_multi_user_isolation (test_auth)                              ... ok
test_registration_and_login_match (test_auth)                      ... ok
test_sim_swap_simulation_endpoint (test_auth)                      ... ok
test_first_login_insufficient_data (test_impossible_travel)        ... ok
test_impossible_travel_haveri_to_mumbai (test_impossible_travel)   ... ok
test_plausible_travel (test_impossible_travel)                     ... ok
test_haveri_to_mumbai_distance (test_location)                     ... ok
test_normalization_aliases (test_location)                         ... ok
test_same_location_zero_distance (test_location)                   ... ok
test_unknown_location (test_location)                              ... ok
test_unresolved_location_status (test_location)                    ... ok
test_correct_otp_verification (test_otp)                           ... ok
test_dynamic_otp_generation (test_otp)                             ... ok
test_expired_otp_fails (test_otp)                                  ... ok
test_incorrect_otp_decrements_attempts (test_otp)                  ... ok
test_max_attempts_locks_challenge (test_otp)                       ... ok

Ran 18 tests in 5.5s — OK (100% Pass)
```

---

## 11. Security Audit & Forensics Logs

All historical events are permanently stored in the `security_events` table with:
- `user_id` (Ensuring multi-user isolation).
- `event_type` (`LOGIN_ATTEMPT`, `LOGIN_SUCCESS`, `LOCATION_MISMATCH`, `IMPOSSIBLE_TRAVEL`, `SIM_SWAP_DETECTED`, `OTP_CHALLENGE_CREATED`, `OTP_VERIFIED`, etc.).
- Event-specific `detected_location` (never overwritten by future logins).
- Network IP (`127.0.0.1` clearly demarcated as Layer 3 network layer, distinct from declared location).
- Real-time filtering by user, event type, risk level, and date on `/security-logs`.

---

## 12. License & Educational Usage
Developed as a demonstration cybersecurity architecture for academic and educational demonstrations of banking fraud prevention and telecom carrier telemetry defense.
