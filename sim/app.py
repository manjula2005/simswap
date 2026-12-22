"""
SIM SWAP DEFENSE
SIM Swap Attack Detection and Prevention for Banks
Full-Stack Cybersecurity Demonstration Platform
"""

import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any, List
from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, jsonify, g
)
from werkzeug.security import generate_password_hash, check_password_hash

from services.location_service import (
    normalize_location,
    get_location_coordinates,
    get_location_details,
    get_location_timezone,
    get_local_time,
    format_local_timestamp,
    calculate_distance_km,
    compare_locations,
    get_supported_locations,
    get_hierarchy,
    DEFAULT_INDIA_TIMEZONE
)
from services.impossible_travel import evaluate_travel_velocity
from services.risk_engine import calculate_risk
from services.otp_service import (
    create_otp_challenge,
    verify_otp_submission,
    MAX_ATTEMPTS
)

# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------

EMAIL_REGEX = re.compile(r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$')
PHONE_REGEX = re.compile(r'^(\+91|91)?[6-9]\d{9}$')


def validate_email_format(email: str) -> bool:
    """Returns True if the email address format is valid."""
    return bool(EMAIL_REGEX.match(email.strip()))


def validate_and_normalize_phone(phone: str) -> Optional[str]:
    """
    Validates and normalizes an Indian mobile number to +91XXXXXXXXXX.
    Accepts: +919999999999 | 919999999999 | 9999999999.
    Returns the canonical form, or None if the format is invalid.
    """
    phone = phone.strip().replace(" ", "").replace("-", "")
    if not PHONE_REGEX.match(phone):
        return None
    return f"+91{phone[-10:]}"


BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE_DIR = os.path.join(BASE_DIR, "database")
DATABASE_PATH = os.path.join(DATABASE_DIR, "app.db")
SCHEMA_PATH = os.path.join(DATABASE_DIR, "schema.sql")

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "sim-swap-defense-cybersecurity-secret-key-999")
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=4)


@app.template_filter("format_local_time")
def format_local_time_filter(ts, location=None):
    """Jinja2 filter to convert UTC timestamp to location local time (Asia/Kolkata IST)."""
    return format_local_timestamp(ts, location)


# -----------------------------------------------------------------------------
# Database Helpers
# -----------------------------------------------------------------------------

def get_db() -> sqlite3.Connection:
    """Provides a thread-local SQLite database connection."""
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    """Closes database connection at the end of the request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(force: bool = False):
    """Initializes SQLite database schema and seed data if not already present."""
    os.makedirs(DATABASE_DIR, exist_ok=True)
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row

    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
    table_exists = cursor.fetchone() is not None

    if force or not table_exists:
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            conn.executescript(f.read())
        seed_demo_data(conn)
    else:
        # Migration: add UNIQUE index on phone for existing databases
        cursor.execute("""
            SELECT name FROM sqlite_master
            WHERE type='index' AND name='idx_users_phone_unique'
        """)
        if not cursor.fetchone():
            try:
                conn.execute(
                    "CREATE UNIQUE INDEX idx_users_phone_unique ON users(phone)"
                )
                conn.commit()
            except Exception:
                pass  # Silently skip if duplicates already exist in legacy data

    conn.close()


def seed_demo_data(conn: sqlite3.Connection):
    """Populates realistic demo user, baseline location, and historical login telemetry."""
    cursor = conn.cursor()

    demo_email = "user@example.com"
    demo_pass = generate_password_hash("Demo@123")
    demo_location = "Haveri, India"
    demo_phone = "+919999999999"
    demo_name = "Swati S Dandin"
    demo_device = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) CyberSOC/2.4"

    cursor.execute("""
        INSERT INTO users (full_name, email, phone, password_hash, registered_location, registered_device, sim_status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'ORIGINAL_SIM_ACTIVE', datetime('now', '-3 days'))
    """, (demo_name, demo_email, demo_phone, demo_pass, demo_location, demo_device))
    user_id = cursor.lastrowid

    # Also seed demo@example.com alias per section 32 specification
    cursor.execute("""
        INSERT INTO users (full_name, email, phone, password_hash, registered_location, registered_device, sim_status, created_at)
        VALUES (?, 'demo@example.com', '+919999999998', ?, ?, ?, 'ORIGINAL_SIM_ACTIVE', datetime('now', '-3 days'))
    """, (demo_name, demo_pass, demo_location, demo_device))

    # Secondary account for multi-user isolation verification
    cursor.execute("""
        INSERT INTO users (full_name, email, phone, password_hash, registered_location, registered_device, sim_status, created_at)
        VALUES ('Rohit Sharma', 'rohit@example.com', '+919876543210', ?, 'Delhi, India', 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)', 'ORIGINAL_SIM_ACTIVE', datetime('now', '-2 days'))
    """, (generate_password_hash("Rohit@123"),))
    user_id_2 = cursor.lastrowid

    # Seed Historical Events for Swati (User 1) - Preserving each distinct event's location
    # Event 1: Login from Haveri (Matching registered location)
    loc1, lat1, lon1 = get_location_coordinates("Haveri, India")
    cursor.execute("""
        INSERT INTO login_events (
            user_id, session_id, timestamp, ip_address, user_agent,
            login_location, latitude, longitude, registered_location,
            location_match, distance_km, risk_score, risk_level, action, success
        ) VALUES (?, 'sess-seed-01', datetime('now', '-5 hours'), '127.0.0.1', ?, ?, ?, ?, ?, 'MATCH', 0.0, 5, 'LOW', 'ALLOW', 1)
    """, (user_id, demo_device, loc1, lat1, lon1, demo_location))

    cursor.execute("""
        INSERT INTO security_events (
            user_id, event_type, timestamp, ip_address, device_fingerprint,
            detected_location, latitude, longitude, risk_score, risk_level, action, details
        ) VALUES (?, 'LOGIN_SUCCESS', datetime('now', '-5 hours'), '127.0.0.1', ?, ?, ?, ?, 5, 'LOW', 'ALLOW', 'Baseline authentication matched registered location.')
    """, (user_id, demo_device, loc1, lat1, lon1))

    # Event 2: Login from Bengaluru (Distance ~334 km, Plausible travel after 3 hours)
    loc2, lat2, lon2 = get_location_coordinates("Bengaluru, India")
    cursor.execute("""
        INSERT INTO login_events (
            user_id, session_id, timestamp, ip_address, user_agent,
            login_location, latitude, longitude, registered_location,
            location_match, distance_km, risk_score, risk_level, action, success
        ) VALUES (?, 'sess-seed-02', datetime('now', '-2 hours'), '127.0.0.1', ?, ?, ?, ?, ?, 'MISMATCH', 334.2, 25, 'MEDIUM', 'MONITOR', 1)
    """, (user_id, demo_device, loc2, lat2, lon2, demo_location))

    cursor.execute("""
        INSERT INTO security_events (
            user_id, event_type, timestamp, ip_address, device_fingerprint,
            detected_location, latitude, longitude, risk_score, risk_level, action, details
        ) VALUES (?, 'LOCATION_MISMATCH', datetime('now', '-2 hours'), '127.0.0.1', ?, ?, ?, ?, 25, 'MEDIUM', 'MONITOR', 'Login location diverged from baseline (Haveri -> Bengaluru, 334.2 km).')
    """, (user_id, demo_device, loc2, lat2, lon2))

    # Seed an event for User 2 (Rohit in Delhi) to prove isolation
    loc_rohit, lat_rohit, lon_rohit = get_location_coordinates("Delhi, India")
    cursor.execute("""
        INSERT INTO login_events (
            user_id, session_id, timestamp, ip_address, user_agent,
            login_location, latitude, longitude, registered_location,
            location_match, distance_km, risk_score, risk_level, action, success
        ) VALUES (?, 'sess-rohit-01', datetime('now', '-1 hour'), '127.0.0.1', 'Mozilla/5.0 (Macintosh)', ?, ?, ?, 'Delhi, India', 'MATCH', 0.0, 5, 'LOW', 'ALLOW', 1)
    """, (user_id_2, loc_rohit, lat_rohit, lon_rohit))

    conn.commit()


def log_security_event(
    conn: sqlite3.Connection,
    user_id: int,
    event_type: str,
    ip_address: str,
    device_fingerprint: str,
    detected_location: str,
    latitude: Optional[float],
    longitude: Optional[float],
    risk_score: int,
    risk_level: str,
    action: str,
    details: str
):
    """Logs an immutable security audit event retaining its specific event location."""
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO security_events (
            user_id, event_type, timestamp, ip_address, device_fingerprint,
            detected_location, latitude, longitude, risk_score, risk_level, action, details
        ) VALUES (?, ?, datetime('now'), ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (user_id, event_type, ip_address, device_fingerprint, detected_location, latitude, longitude, risk_score, risk_level, action, details))
    conn.commit()


# -----------------------------------------------------------------------------
# Authentication & Access Control Decorators
# -----------------------------------------------------------------------------

def get_current_user() -> Optional[sqlite3.Row]:
    """Retrieves current user strictly isolated by session user_id."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    db = get_db()
    cursor = db.cursor()
    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    return cursor.fetchone()


def mask_phone_number(phone: str) -> str:
    """Masks phone number showing only the last 4 digits (e.g., '******8661')."""
    if not phone or len(phone) < 4:
        return "******0000"
    last_four = phone[-4:]
    return f"******{last_four}"


# -----------------------------------------------------------------------------
# Routes
# -----------------------------------------------------------------------------

@app.route("/")
def index():
    """Root route: redirects authenticated sessions to dashboard, otherwise login."""
    if session.get("user_id"):
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/api/locations")
def api_locations():
    """
    Returns complete hierarchical location dataset (all 28 states & 8 UTs) for cascading dropdowns.
    - If ?state=<state_name> is passed, returns { "state": <state>, "districts": [list_of_districts] }
    - If ?format=list is requested, returns flat list of canonical locations.
    - Default: returns dictionary of all 28 states + 8 UTs mapping to their districts and coordinates.
    """
    fmt = request.args.get("format")
    state_param = request.args.get("state")
    hierarchy = get_hierarchy()
    combined = {}
    if "states" in hierarchy:
        combined.update(hierarchy["states"])
    if "union_territories" in hierarchy:
        combined.update(hierarchy["union_territories"])

    if state_param:
        for st_name, st_info in combined.items():
            if st_name.lower() == state_param.strip().lower():
                districts_list = sorted(list(st_info.get("districts", {}).keys()))
                return jsonify({
                    "state": st_name,
                    "districts": districts_list,
                    "count": len(districts_list)
                })
        return jsonify({"error": f"State '{state_param}' not found", "districts": []}), 404

    if fmt == "list":
        return jsonify(get_supported_locations())

    return jsonify(combined)


@app.route("/api/location-time")
def api_location_time():
    """Returns real-time timezone-aware local time and IANA timezone for a given location."""
    loc = request.args.get("location", "Haveri, Karnataka, India")
    info = get_local_time(loc)
    return jsonify({
        "location": loc,
        "timezone": info.get("timezone", DEFAULT_INDIA_TIMEZONE),
        "local_time": info.get("time"),
        "current_time_formatted": info.get("formatted"),
        "date": info.get("date"),
        "tz_abbr": info.get("tz_abbr"),
        "iso": info.get("iso")
    })


@app.route("/register", methods=["GET", "POST"])
def register():
    """User Registration: Stores full name, email, phone, password hash, and baseline location."""
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        raw_location = request.form.get("registered_location", "").strip()
        state = request.form.get("state", "").strip()
        district = request.form.get("district", "").strip()

        if not raw_location and district and state:
            raw_location = f"{district}, {state}, India"

        # Validation: required fields
        if not full_name or not email or not phone or not password or not raw_location:
            flash("All fields are mandatory for identity registration.", "danger")
            return render_template("register.html", supported_locations=get_supported_locations(), hierarchy=get_hierarchy())

        # Validation: email format
        if not validate_email_format(email):
            flash("Please enter a valid email ID.", "danger")
            return render_template("register.html", supported_locations=get_supported_locations(), hierarchy=get_hierarchy())

        # Validation: Indian mobile number format + normalization to +91XXXXXXXXXX
        normalized_phone = validate_and_normalize_phone(phone)
        if not normalized_phone:
            flash("Please enter a valid mobile number (e.g. +919999999999).", "danger")
            return render_template("register.html", supported_locations=get_supported_locations(), hierarchy=get_hierarchy())
        phone = normalized_phone

        canonical_loc, lat, lon = get_location_coordinates(raw_location)
        if not canonical_loc:
            flash(f"Location '{raw_location}' is not currently in the telemetry database. Please select a supported Indian state and district.", "danger")
            return render_template("register.html", supported_locations=get_supported_locations(), hierarchy=get_hierarchy())

        db = get_db()
        cursor = db.cursor()

        # Check existing email
        cursor.execute("SELECT id FROM users WHERE email = ?", (email,))
        if cursor.fetchone():
            flash("This email ID is already registered. Please use another email ID.", "warning")
            return render_template("register.html", supported_locations=get_supported_locations(), hierarchy=get_hierarchy())

        # Check existing phone
        cursor.execute("SELECT id FROM users WHERE phone = ?", (phone,))
        if cursor.fetchone():
            flash("This mobile number is already registered. Please use another mobile number.", "warning")
            return render_template("register.html", supported_locations=get_supported_locations(), hierarchy=get_hierarchy())

        user_agent = request.headers.get("User-Agent", "Unknown Device")
        password_hash = generate_password_hash(password)

        cursor.execute("""
            INSERT INTO users (full_name, email, phone, password_hash, registered_location, registered_device, sim_status)
            VALUES (?, ?, ?, ?, ?, ?, 'ORIGINAL_SIM_ACTIVE')
        """, (full_name, email, phone, password_hash, canonical_loc, user_agent))
        user_id = cursor.lastrowid
        db.commit()

        # Log Registration Audit Event
        client_ip = request.remote_addr or "127.0.0.1"
        log_security_event(
            db, user_id, "USER_REGISTERED", client_ip, user_agent,
            canonical_loc, lat, lon, 5, "LOW", "ALLOW",
            f"User account registered with baseline location {canonical_loc}."
        )

        flash("Registration successful! You may now authenticate with your cybersecurity credentials.", "success")
        return redirect(url_for("login"))

    return render_template("register.html", supported_locations=get_supported_locations(), hierarchy=get_hierarchy())


@app.route("/login", methods=["GET", "POST"])
def login():
    """
    Login endpoint:
    Requires Email, Password, and MANUALLY ENTERED or SELECTED Login Location.
    Does NOT use browser GPS or geolocation permissions.
    Performs location normalization, Haversine comparison, impossible travel velocity check,
    and adaptive risk calculation.
    """
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        raw_login_location = request.form.get("login_location", "").strip()
        state = request.form.get("state", "").strip()
        district = request.form.get("district", "").strip()

        if not raw_login_location and district and state:
            raw_login_location = f"{district}, {state}, India"

        client_ip = request.remote_addr or "127.0.0.1"
        user_agent = request.headers.get("User-Agent", "Unknown Device")

        # Location validation
        if not raw_login_location:
            flash("Login location is required. Please manually select or enter your declared location.", "danger")
            return render_template("login.html", supported_locations=get_supported_locations(), hierarchy=get_hierarchy())

        login_canonical, login_lat, login_lon = get_location_coordinates(raw_login_location)
        if not login_canonical:
            flash(f"Location '{raw_login_location}' is not recognized. Please enter a valid supported location.", "danger")
            return render_template("login.html", supported_locations=get_supported_locations(), hierarchy=get_hierarchy())

        db = get_db()
        cursor = db.cursor()
        cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
        user = cursor.fetchone()

        # Failed user or password
        if not user or not check_password_hash(user["password_hash"], password):
            if user:
                log_security_event(
                    db, user["id"], "LOGIN_FAILED", client_ip, user_agent,
                    login_canonical, login_lat, login_lon, 35, "MEDIUM", "MONITOR",
                    "Invalid password attempt."
                )
            flash("Invalid email ID or password.", "danger")
            return render_template("login.html", supported_locations=get_supported_locations(), hierarchy=get_hierarchy())

        user_id = user["id"]
        reg_location = user["registered_location"]

        # 1. Compare registered baseline vs login location
        loc_match_status, distance_km, _, _ = compare_locations(reg_location, login_canonical)

        # 2. Check Device Fingerprint
        reg_device = user["registered_device"] or ""
        is_new_device = bool(reg_device and reg_device.strip() != user_agent.strip())

        # 3. Retrieve Previous Successful Login for THAT User (Strict Multi-User Isolation)
        cursor.execute("""
            SELECT login_location, latitude, longitude, timestamp
            FROM login_events
            WHERE user_id = ? AND success = 1
            ORDER BY id DESC LIMIT 1
        """, (user_id,))
        prev_login_row = cursor.fetchone()

        prev_event_dict = None
        if prev_login_row:
            prev_event_dict = {
                "login_location": prev_login_row["login_location"],
                "latitude": prev_login_row["latitude"],
                "longitude": prev_login_row["longitude"],
                "timestamp": prev_login_row["timestamp"]
            }

        # 4. Evaluate Impossible Travel Velocity
        current_time = datetime.now(timezone.utc)
        travel_result = evaluate_travel_velocity(prev_event_dict, login_canonical, current_time)

        # 5. Check SIM Swap State
        is_sim_swap = (user["sim_status"] == "SIM_SWAP_DETECTED")

        # 6. Calculate Composite Risk Score & Prescriptive Action
        risk_result = calculate_risk(
            location_match=loc_match_status,
            distance_km=distance_km or 0.0,
            is_impossible_travel=travel_result["is_impossible"],
            is_sim_swap=is_sim_swap,
            is_new_device=is_new_device,
            otp_failures=0
        )

        risk_score = risk_result["score"]
        risk_level = risk_result["level"]
        action = risk_result["action"]

        # 7. Record Login Event (Event retains its own unique location permanently)
        session_id = f"sess-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{user_id}"
        cursor.execute("""
            INSERT INTO login_events (
                user_id, session_id, timestamp, ip_address, user_agent,
                login_location, latitude, longitude, registered_location,
                location_match, distance_km, risk_score, risk_level, action, success
            ) VALUES (?, ?, datetime('now'), ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
        """, (
            user_id, session_id, client_ip, user_agent,
            login_canonical, login_lat, login_lon, reg_location,
            loc_match_status, distance_km, risk_score, risk_level, action
        ))
        login_event_id = cursor.lastrowid

        # 8. Log Telemetry Audit Trail Events
        log_security_event(
            db, user_id, "LOGIN_ATTEMPT", client_ip, user_agent,
            login_canonical, login_lat, login_lon, risk_score, risk_level, action,
            f"Authentication initiated from declared location {login_canonical}."
        )

        log_security_event(
            db, user_id, "LOGIN_SUCCESS", client_ip, user_agent,
            login_canonical, login_lat, login_lon, risk_score, risk_level, action,
            f"User authenticated. Location Status: {loc_match_status}. Separation: {distance_km if distance_km is not None else 'N/A'} km."
        )

        if loc_match_status == "MISMATCH":
            log_security_event(
                db, user_id, "LOCATION_MISMATCH", client_ip, user_agent,
                login_canonical, login_lat, login_lon, risk_score, risk_level, action,
                f"Location mismatch detected: Registered '{reg_location}' vs Declared '{login_canonical}' ({distance_km} km distance)."
            )

        if travel_result["is_impossible"]:
            log_security_event(
                db, user_id, "IMPOSSIBLE_TRAVEL", client_ip, user_agent,
                login_canonical, login_lat, login_lon, risk_score, risk_level, action,
                travel_result["message"]
            )

        db.commit()

        # Set User Session
        session.clear()
        session["user_id"] = user_id
        session["user_name"] = user["full_name"]
        session["user_email"] = user["email"]
        session["login_event_id"] = login_event_id

        flash(f"Welcome back, {user['full_name']}. Telemetry analysis complete.", "info")
        return redirect(url_for("dashboard"))

    return render_template("login.html", supported_locations=get_supported_locations(), hierarchy=get_hierarchy())


@app.route("/dashboard")
def dashboard():
    """
    Main Cybersecurity SOC Dashboard.
    Presents user identity, location security telemetry, Haversine displacement,
    impossible travel velocity analysis, carrier SIM state, and recent audit logs.
    Strictly queries using session['user_id'].
    """
    user = get_current_user()
    if not user:
        flash("Authentication required to access SOC dashboard.", "warning")
        return redirect(url_for("login"))

    user_id = user["id"]
    db = get_db()
    cursor = db.cursor()

    # Fetch latest login event for THIS user
    cursor.execute("""
        SELECT * FROM login_events
        WHERE user_id = ?
        ORDER BY id DESC LIMIT 1
    """, (user_id,))
    latest_login = cursor.fetchone()

    # Fetch previous successful login prior to this current session
    prev_login = None
    if latest_login:
        cursor.execute("""
            SELECT * FROM login_events
            WHERE user_id = ? AND success = 1 AND id < ?
            ORDER BY id DESC LIMIT 1
        """, (user_id, latest_login["id"]))
        prev_login = cursor.fetchone()

    # Impossible Travel Analysis between previous and latest login
    if latest_login and prev_login:
        prev_dict = {
            "login_location": prev_login["login_location"],
            "latitude": prev_login["latitude"],
            "longitude": prev_login["longitude"],
            "timestamp": prev_login["timestamp"]
        }
        travel_analysis = evaluate_travel_velocity(
            prev_dict,
            latest_login["login_location"],
            latest_login["timestamp"]
        )
    elif latest_login:
        # First login or no prior historical login
        travel_analysis = evaluate_travel_velocity(
            None,
            latest_login["login_location"],
            latest_login["timestamp"]
        )
    else:
        travel_analysis = {
            "status": "INSUFFICIENT DATA",
            "is_impossible": False,
            "distance_km": None,
            "elapsed_minutes": None,
            "elapsed_hours": None,
            "velocity_kmh": None,
            "threshold_kmh": 800.0,
            "prev_location": "No historical login available",
            "current_location": user["registered_location"],
            "message": "No login telemetry recorded yet."
        }

    # Fetch recent security events for THIS user only
    cursor.execute("""
        SELECT * FROM security_events
        WHERE user_id = ?
        ORDER BY id DESC LIMIT 10
    """, (user_id,))
    recent_events = cursor.fetchall()

    # Active OTP Challenge (if any)
    cursor.execute("""
        SELECT * FROM otp_challenges
        WHERE user_id = ? AND status = 'ACTIVE'
        ORDER BY id DESC LIMIT 1
    """, (user_id,))
    active_challenge = cursor.fetchone()

    # Device comparison
    current_ua = request.headers.get("User-Agent", "Unknown Device")
    reg_ua = user["registered_device"] or ""
    device_status = "DEVICE MATCHED" if (reg_ua and reg_ua.strip() == current_ua.strip()) else "NEW DEVICE"

    masked_phone = mask_phone_number(user["phone"])

    # Location & Local Time Telemetry
    active_loc_raw = latest_login["login_location"] if latest_login else user["registered_location"]
    act_canon, act_dist, act_state, act_lat, act_lon, act_tz = get_location_details(active_loc_raw)
    local_time_data = get_local_time(active_loc_raw)

    reg_canon, reg_dist, reg_state, reg_lat, reg_lon, reg_tz = get_location_details(user["registered_location"])
    reg_time_data = get_local_time(user["registered_location"])

    location_telemetry = {
        "canonical": act_canon or active_loc_raw,
        "district": act_dist or active_loc_raw.split(",")[0].strip(),
        "state": act_state or "India",
        "timezone": act_tz or "Asia/Kolkata",
        "latitude": act_lat,
        "longitude": act_lon
    }

    reg_location_telemetry = {
        "canonical": reg_canon or user["registered_location"],
        "district": reg_dist or user["registered_location"].split(",")[0].strip(),
        "state": reg_state or "India",
        "timezone": reg_tz or "Asia/Kolkata",
        "latitude": reg_lat,
        "longitude": reg_lon
    }

    return render_template(
        "dashboard.html",
        user=user,
        latest_login=latest_login,
        prev_login=prev_login,
        travel_analysis=travel_analysis,
        recent_events=recent_events,
        active_challenge=active_challenge,
        device_status=device_status,
        current_ua=current_ua,
        masked_phone=masked_phone,
        location_telemetry=location_telemetry,
        local_time_data=local_time_data,
        reg_location_telemetry=reg_location_telemetry,
        reg_time_data=reg_time_data,
        client_ip=request.remote_addr or "127.0.0.1"
    )


@app.route("/simulate-sim-swap", methods=["POST"])
def simulate_sim_swap():
    """
    Simulation Action:
    1. Creates SIM_SWAP_DETECTED security event.
    2. Sets user's simulated SIM state to 'SIM_SWAP_DETECTED'.
    3. Increases risk score.
    4. Generates dynamic 6-digit OTP challenge.
    5. Returns JSON with challenge parameters and demo OTP.
    """
    user = get_current_user()
    if not user:
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    user_id = user["id"]
    db = get_db()
    cursor = db.cursor()

    # Update SIM status in user table
    cursor.execute("""
        UPDATE users
        SET sim_status = 'SIM_SWAP_DETECTED'
        WHERE id = ?
    """, (user_id,))

    # Create OTP challenge
    challenge_id, raw_otp, expires_at = create_otp_challenge(user_id, db)

    # Determine location context from latest login or baseline
    cursor.execute("""
        SELECT login_location, latitude, longitude
        FROM login_events
        WHERE user_id = ?
        ORDER BY id DESC LIMIT 1
    """, (user_id,))
    latest_log = cursor.fetchone()

    detected_loc = latest_log["login_location"] if latest_log else user["registered_location"]
    lat = latest_log["latitude"] if latest_log else None
    lon = latest_log["longitude"] if latest_log else None

    client_ip = request.remote_addr or "127.0.0.1"
    user_agent = request.headers.get("User-Agent", "Unknown Device")

    # High risk action due to SIM swap (+40 points)
    risk_score = 75
    risk_level = "CRITICAL"
    action = "BLOCK / REQUIRE VERIFICATION"

    # Log SIM_SWAP_DETECTED
    log_security_event(
        db, user_id, "SIM_SWAP_DETECTED", client_ip, user_agent,
        detected_loc, lat, lon, risk_score, risk_level, action,
        f"Simulated IMSI replacement detected by telecom carrier signaling. Challenge {challenge_id} generated."
    )

    # Log OTP_CHALLENGE_CREATED
    log_security_event(
        db, user_id, "OTP_CHALLENGE_CREATED", client_ip, user_agent,
        detected_loc, lat, lon, risk_score, risk_level, action,
        f"Dynamic OTP challenge issued to registered phone {mask_phone_number(user['phone'])}. Expires in 5 minutes."
    )

    db.commit()

    return jsonify({
        "success": True,
        "sim_status": "SIM_SWAP_DETECTED",
        "challenge_id": challenge_id,
        "demo_otp": raw_otp,
        "masked_phone": mask_phone_number(user["phone"]),
        "expires_at": expires_at.strftime("%Y-%m-%d %H:%M:%S"),
        "message": "SIM swap condition detected. Additional verification challenge initiated."
    })


@app.route("/verify-otp", methods=["POST"])
def verify_otp():
    """
    Submits and verifies an OTP for SIM swap resolution.
    Validates dynamic hash, checks 5-minute expiration, and enforces 5-attempt limit.
    """
    user = get_current_user()
    if not user:
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    user_id = user["id"]
    entered_otp = request.form.get("otp", "").strip() or request.json.get("otp", "").strip() if request.is_json else request.form.get("otp", "").strip()
    challenge_id = request.form.get("challenge_id") or (request.json.get("challenge_id") if request.is_json else None)

    db = get_db()
    cursor = db.cursor()

    client_ip = request.remote_addr or "127.0.0.1"
    user_agent = request.headers.get("User-Agent", "Unknown Device")

    # Fetch context location
    cursor.execute("""
        SELECT login_location, latitude, longitude FROM login_events
        WHERE user_id = ? ORDER BY id DESC LIMIT 1
    """, (user_id,))
    latest_log = cursor.fetchone()
    detected_loc = latest_log["login_location"] if latest_log else user["registered_location"]
    lat = latest_log["latitude"] if latest_log else None
    lon = latest_log["longitude"] if latest_log else None

    # Perform verification
    result = verify_otp_submission(user_id, entered_otp, db, challenge_id)

    if result["success"]:
        # Log OTP_VERIFIED
        log_security_event(
            db, user_id, "OTP_VERIFIED", client_ip, user_agent,
            detected_loc, lat, lon, 10, "LOW", "ALLOW",
            "SIM swap identity challenge verified successfully. Telecom line integrity confirmed."
        )
        return jsonify({
            "success": True,
            "status": "VERIFIED",
            "message": result["message"],
            "sim_status": "SIM_SWAP_VERIFIED"
        })
    else:
        # Log OTP_VERIFICATION_FAILED
        log_security_event(
            db, user_id, "OTP_VERIFICATION_FAILED", client_ip, user_agent,
            detected_loc, lat, lon, 85, "CRITICAL", "BLOCK / REQUIRE VERIFICATION",
            f"OTP verification failure. Status: {result['status']}. Details: {result['message']}"
        )
        # Map internal OTP status codes to user-facing messages
        otp_status = result["status"]
        remaining = result.get("remaining_attempts", 0)
        if otp_status == "EXPIRED":
            user_message = "OTP expired. Please request a new OTP."
        elif otp_status == "LOCKED":
            user_message = "Maximum OTP attempts exceeded. Please request a new OTP."
        elif otp_status == "INCORRECT":
            user_message = "Invalid OTP. Please try again."
            if remaining > 0:
                user_message += f" {remaining} attempt(s) remaining."
        elif otp_status == "NO_ACTIVE_CHALLENGE":
            user_message = "No active OTP challenge found. Please trigger a SIM swap simulation first."
        else:
            user_message = result["message"]
        return jsonify({
            "success": False,
            "status": otp_status,
            "message": user_message,
            "remaining_attempts": remaining
        }), 400


@app.route("/security-logs")
def security_logs():
    """
    Dedicated Security Logs Audit Page.
    Allows filtering by User, Event Type, Risk Level, and Date.
    Retains and displays event-specific locations.
    """
    user = get_current_user()
    if not user:
        flash("Authentication required to access security logs.", "warning")
        return redirect(url_for("login"))

    db = get_db()
    cursor = db.cursor()

    # Filter parameters
    filter_user = request.args.get("user_id", "").strip()
    filter_event = request.args.get("event_type", "").strip()
    filter_risk = request.args.get("risk_level", "").strip()
    filter_date = request.args.get("date", "").strip()

    query = """
        SELECT s.*, u.full_name, u.email
        FROM security_events s
        JOIN users u ON s.user_id = u.id
        WHERE 1=1
    """
    params = []

    if filter_user:
        query += " AND s.user_id = ?"
        params.append(filter_user)

    if filter_event:
        query += " AND s.event_type = ?"
        params.append(filter_event)

    if filter_risk:
        query += " AND s.risk_level = ?"
        params.append(filter_risk)

    if filter_date:
        query += " AND date(s.timestamp) = date(?)"
        params.append(filter_date)

    query += " ORDER BY s.id DESC LIMIT 100"

    cursor.execute(query, params)
    events = cursor.fetchall()

    cursor.execute("SELECT id, full_name, email FROM users ORDER BY full_name")
    all_users = cursor.fetchall()

    return render_template(
        "security_logs.html",
        user=user,
        events=events,
        all_users=all_users,
        filter_user=filter_user,
        filter_event=filter_event,
        filter_risk=filter_risk,
        filter_date=filter_date
    )


@app.route("/admin-soc")
def admin_soc():
    """
    Admin SOC (Security Operations Center) Dashboard.
    Provides banking cybersecurity telemetry overview:
      - Total Users
      - Recent Login Attempts
      - High/Critical Risk Events
      - SIM Swap Events
      - Impossible Travel Events
      - OTP Failures
    Full security audit table with event-specific locations.
    """
    user = get_current_user()
    if not user:
        flash("Authentication required to access SOC operations.", "warning")
        return redirect(url_for("login"))

    db = get_db()
    cursor = db.cursor()

    # Aggregate SOC Metrics
    cursor.execute("SELECT COUNT(*) AS count FROM users")
    total_users = cursor.fetchone()["count"]

    cursor.execute("SELECT COUNT(*) AS count FROM login_events WHERE timestamp >= datetime('now', '-24 hours')")
    recent_logins = cursor.fetchone()["count"]

    cursor.execute("SELECT COUNT(*) AS count FROM security_events WHERE risk_level IN ('HIGH', 'CRITICAL')")
    high_risk_events = cursor.fetchone()["count"]

    cursor.execute("SELECT COUNT(*) AS count FROM security_events WHERE event_type = 'SIM_SWAP_DETECTED'")
    sim_swap_events = cursor.fetchone()["count"]

    cursor.execute("SELECT COUNT(*) AS count FROM security_events WHERE event_type = 'IMPOSSIBLE_TRAVEL'")
    impossible_travel_events = cursor.fetchone()["count"]

    cursor.execute("SELECT COUNT(*) AS count FROM security_events WHERE event_type = 'OTP_VERIFICATION_FAILED'")
    otp_failures = cursor.fetchone()["count"]

    # Recent 30 Security Events Across All Accounts
    cursor.execute("""
        SELECT s.*, u.full_name, u.email
        FROM security_events s
        JOIN users u ON s.user_id = u.id
        ORDER BY s.id DESC LIMIT 30
    """)
    recent_soc_events = cursor.fetchall()

    return render_template(
        "admin_soc.html",
        user=user,
        total_users=total_users,
        recent_logins=recent_logins,
        high_risk_events=high_risk_events,
        sim_swap_events=sim_swap_events,
        impossible_travel_events=impossible_travel_events,
        otp_failures=otp_failures,
        recent_soc_events=recent_soc_events
    )


@app.route("/logout", methods=["GET", "POST"])
def logout():
    """Signs out user and terminates session."""
    user = get_current_user()
    if user:
        db = get_db()
        client_ip = request.remote_addr or "127.0.0.1"
        user_agent = request.headers.get("User-Agent", "Unknown Device")
        log_security_event(
            db, user["id"], "USER_LOGOUT", client_ip, user_agent,
            user["registered_location"], None, None, 0, "LOW", "ALLOW",
            "User initiated session termination."
        )
    session.clear()
    flash("You have been signed out successfully.", "info")
    return redirect(url_for("login"))


# -----------------------------------------------------------------------------
# CLI / Entrypoint
# -----------------------------------------------------------------------------

if __name__ == "__main__":
    init_db()
    print("=" * 60)
    print(" SIM SWAP DEFENSE - Cybersecurity SOC Online")
    print(" Running at: http://127.0.0.1:5000")
    print(" Demo Account: user@example.com / Demo@123")
    print("=" * 60)
    app.run(host="127.0.0.1", port=5000, debug=True)
