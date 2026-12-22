/**
 * SIM SWAP DEFENSE - Cascading Location Selector & Timezone Controller
 * Supports all 28 Indian States & 8 Union Territories with dynamic district population,
 * real-time IANA timezone (Asia/Kolkata IST) preview, and quick scenario fillers.
 */

let locationsData = null;
let clockInterval = null;

document.addEventListener("DOMContentLoaded", async () => {
    await initLocationDropdowns();
});

/**
 * Fetches location hierarchy and initializes State / UT selector.
 */
async function initLocationDropdowns() {
    const stateSelect = document.getElementById("stateSelect");
    if (!stateSelect) return;

    try {
        const response = await fetch("/api/locations");
        if (!response.ok) throw new Error("Failed to load locations");
        locationsData = await response.json();

        // Sort state and UT names alphabetically
        const states = Object.keys(locationsData).sort();

        stateSelect.innerHTML = `<option value="">-- Select State / Union Territory --</option>`;
        states.forEach(state => {
            const opt = document.createElement("option");
            opt.value = state;
            opt.textContent = state;
            stateSelect.appendChild(opt);
        });

        // Initialize default preview state
        updateTelemetryPreview("", "");

        // Set default to Karnataka -> Haveri if on register or login
        const defaultState = "Karnataka";
        const defaultDist = "Haveri";
        if (locationsData[defaultState] && locationsData[defaultState].districts[defaultDist]) {
            stateSelect.value = defaultState;
            onStateChanged(defaultState, defaultDist);
        }
    } catch (err) {
        console.error("Error loading location hierarchy:", err);
    }
}

/**
 * Handles State / UT selection change:
 * Clears and repopulates the District dropdown.
 */
function onStateChanged(selectedState, targetDistrict = "") {
    const districtSelect = document.getElementById("districtSelect");
    if (!districtSelect) return;

    if (!selectedState || !locationsData || !locationsData[selectedState]) {
        districtSelect.innerHTML = `<option value="">-- Select District --</option>`;
        districtSelect.disabled = true;
        updateTelemetryPreview("", "");
        return;
    }

    const stateObj = locationsData[selectedState];
    const districts = Object.keys(stateObj.districts || {}).sort();

    districtSelect.innerHTML = `<option value="">-- Select District in ${selectedState} --</option>`;
    districts.forEach(dist => {
        const opt = document.createElement("option");
        opt.value = dist;
        opt.textContent = dist;
        districtSelect.appendChild(opt);
    });

    districtSelect.disabled = false;

    if (targetDistrict && stateObj.districts[targetDistrict]) {
        districtSelect.value = targetDistrict;
        onDistrictChanged(targetDistrict);
    } else {
        districtSelect.value = "";
        updateTelemetryPreview(selectedState, "");
    }
}

/**
 * Handles District selection change:
 * Updates the canonical location input, timezone badge, and live local time.
 */
function onDistrictChanged(selectedDistrict) {
    const stateSelect = document.getElementById("stateSelect");
    if (!stateSelect) return;
    const selectedState = stateSelect.value;

    if (!selectedDistrict || !selectedState) {
        updateTelemetryPreview(selectedState, "");
        return;
    }

    updateTelemetryPreview(selectedState, selectedDistrict);
}

/**
 * Updates the telemetry preview card and hidden canonical location input.
 */
function updateTelemetryPreview(state, district) {
    const canonicalInput = document.getElementById("login_location");
    const canonicalPreview = document.getElementById("canonicalPreview");
    const timezonePreview = document.getElementById("timezonePreview");
    const localTimePreview = document.getElementById("localTimePreview");

    if (!state || !district) {
        if (canonicalInput) canonicalInput.value = "";
        if (canonicalPreview) canonicalPreview.textContent = state ? `Select district in ${state}` : "Select State & District";
        if (timezonePreview) timezonePreview.textContent = "Asia/Kolkata (IST)";
        if (localTimePreview) localTimePreview.textContent = "--:-- -- IST";
        if (clockInterval) clearInterval(clockInterval);
        return;
    }

    const canonicalString = `${district}, ${state}, India`;
    if (canonicalInput) canonicalInput.value = canonicalString;
    if (canonicalPreview) canonicalPreview.textContent = canonicalString;

    const tz = (locationsData && locationsData[state] && locationsData[state].timezone) || "Asia/Kolkata";
    if (timezonePreview) timezonePreview.textContent = `${tz} (IST)`;

    // Start live digital clock for IST
    startLiveClock();
}

/**
 * Updates the live local time clock (IST / Asia/Kolkata).
 */
function startLiveClock() {
    if (clockInterval) clearInterval(clockInterval);
    const localTimePreview = document.getElementById("localTimePreview");

    function renderTime() {
        if (!localTimePreview) return;
        try {
            const now = new Date();
            // Format in Asia/Kolkata timezone
            const timeStr = now.toLocaleTimeString("en-US", {
                timeZone: "Asia/Kolkata",
                hour: "2-digit",
                minute: "2-digit",
                second: "2-digit",
                hour12: true
            });
            localTimePreview.textContent = `${timeStr} IST`;
        } catch (e) {
            localTimePreview.textContent = "IST Active";
        }
    }

    renderTime();
    clockInterval = setInterval(renderTime, 1000);
}

/**
 * Quick scenario filler helper for demo testing.
 */
function fillDemo(email, password, state, district) {
    const emailField = document.getElementById("email");
    const passwordField = document.getElementById("password");
    const stateSelect = document.getElementById("stateSelect");

    if (emailField) emailField.value = email;
    if (passwordField) passwordField.value = password;

    if (stateSelect && locationsData && locationsData[state]) {
        stateSelect.value = state;
        onStateChanged(state, district);
    }

    // Visual pulse effect on filled inputs
    [emailField, passwordField, stateSelect].forEach(el => {
        if (el) {
            el.style.borderColor = "var(--accent-cyan)";
            setTimeout(() => {
                el.style.borderColor = "";
            }, 600);
        }
    });
}

// ---------------------------------------------------------------------------
// Registration form – client-side validation
// ---------------------------------------------------------------------------

const EMAIL_RE = /^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$/;
// Indian mobile: optional +91 or 91 prefix, then 10 digits starting with 6-9
const PHONE_RE = /^(\+91|91)?[6-9]\d{9}$/;

document.addEventListener("DOMContentLoaded", () => {
    const registerForm = document.getElementById("registerForm");
    if (!registerForm) return;

    registerForm.addEventListener("submit", function (e) {
        let valid = true;

        // Clear previous inline errors
        ["email", "phone"].forEach(id => clearFieldError(id));

        // Email format check
        const emailEl = document.getElementById("email");
        if (emailEl) {
            const val = emailEl.value.trim();
            if (!val) {
                showFieldError("email", "Email ID is required.");
                valid = false;
            } else if (!EMAIL_RE.test(val)) {
                showFieldError("email", "Please enter a valid email ID.");
                valid = false;
            }
        }

        // Indian mobile number check
        const phoneEl = document.getElementById("phone");
        if (phoneEl) {
            const val = phoneEl.value.trim().replace(/[\s\-]/g, "");
            if (!val) {
                showFieldError("phone", "Mobile number is required.");
                valid = false;
            } else if (!PHONE_RE.test(val)) {
                showFieldError("phone", "Please enter a valid Indian mobile number (e.g. +919999999999).");
                valid = false;
            }
        }

        if (!valid) e.preventDefault();
    });
});

/**
 * Displays an inline error message below the specified field.
 */
function showFieldError(fieldId, message) {
    const field = document.getElementById(fieldId);
    if (!field) return;
    const group = field.closest(".form-group");
    if (group) {
        let errEl = group.querySelector(".field-validation-error");
        if (!errEl) {
            errEl = document.createElement("small");
            errEl.className = "field-validation-error form-hint";
            errEl.style.cssText = "color:var(--danger,#ff4757);margin-top:4px;display:block;";
            group.appendChild(errEl);
        }
        errEl.textContent = message;
    }
    field.style.borderColor = "var(--danger, #ff4757)";
}

/**
 * Clears the inline error state for the specified field.
 */
function clearFieldError(fieldId) {
    const field = document.getElementById(fieldId);
    if (!field) return;
    const group = field.closest(".form-group");
    if (group) {
        const errEl = group.querySelector(".field-validation-error");
        if (errEl) errEl.remove();
    }
    field.style.borderColor = "";
}
