-- SIM SWAP DEFENSE Database Schema
-- SQLite3 relational schema for user authentication, location telemetry,
-- impossible-travel analytics, OTP challenges, and immutable security audit logs.

DROP TABLE IF EXISTS otp_challenges;
DROP TABLE IF EXISTS security_events;
DROP TABLE IF EXISTS login_events;
DROP TABLE IF EXISTS users;

CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    phone TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    registered_location TEXT NOT NULL,
    registered_device TEXT,
    sim_status TEXT DEFAULT 'ORIGINAL_SIM_ACTIVE',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE login_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    session_id TEXT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ip_address TEXT NOT NULL,
    user_agent TEXT,
    login_location TEXT NOT NULL,
    latitude REAL,
    longitude REAL,
    registered_location TEXT NOT NULL,
    location_match TEXT NOT NULL, -- 'MATCH', 'MISMATCH', 'LOCATION UNRESOLVED'
    distance_km REAL,
    risk_score INTEGER NOT NULL,
    risk_level TEXT NOT NULL,      -- 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL'
    action TEXT NOT NULL,          -- 'ALLOW', 'MONITOR', 'STEP-UP VERIFICATION', 'BLOCK / REQUIRE VERIFICATION'
    success INTEGER DEFAULT 1,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE security_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    event_type TEXT NOT NULL,      -- LOGIN_ATTEMPT, LOGIN_SUCCESS, LOGIN_FAILED, LOCATION_MISMATCH, IMPOSSIBLE_TRAVEL, SIM_SWAP_DETECTED, OTP_CHALLENGE_CREATED, OTP_VERIFICATION_FAILED, OTP_VERIFIED
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ip_address TEXT NOT NULL,
    device_fingerprint TEXT,
    detected_location TEXT NOT NULL,
    latitude REAL,
    longitude REAL,
    risk_score INTEGER NOT NULL,
    risk_level TEXT NOT NULL,
    action TEXT NOT NULL,
    details TEXT,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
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
    status TEXT DEFAULT 'ACTIVE',  -- 'ACTIVE', 'VERIFIED', 'FAILED', 'EXPIRED', 'LOCKED'
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX idx_login_events_user ON login_events(user_id);
CREATE INDEX idx_security_events_user ON security_events(user_id);
CREATE INDEX idx_security_events_type ON security_events(event_type);
CREATE INDEX idx_otp_challenges_user ON otp_challenges(user_id);
CREATE UNIQUE INDEX idx_users_phone_unique ON users(phone);
