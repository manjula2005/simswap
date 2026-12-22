/**
 * SIM SWAP DEFENSE - SOC Dashboard Controller
 * Asynchronous SIM swap simulation, dynamic OTP challenge display,
 * countdown timers, brute-force attempt limits, and real-time audit event ingestion.
 */

let countdownInterval = null;

/**
 * Triggers simulated telecom carrier SIM swap event.
 */
async function triggerSimSwap() {
    const btn = document.getElementById("btnSimulateSwap");
    const originalText = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = `<span>DETECTING IMSI SIGNALING...</span>`;

    try {
        const response = await fetch("/simulate-sim-swap", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-Requested-With": "XMLHttpRequest"
            }
        });

        const data = await response.json();

        if (response.ok && data.success) {
            // 1. Update Carrier SIM Badge
            const simBadge = document.getElementById("currentSimBadge");
            if (simBadge) {
                simBadge.className = "badge-sim badge-sim-swap-active";
                simBadge.textContent = "SIM SWAP DETECTED";
            }

            // 2. Activate OTP Panel
            const otpPanel = document.getElementById("otpChallengePanel");
            if (otpPanel) {
                otpPanel.className = "otp-panel active-challenge";
            }

            // 3. Populate Educational Demo OTP (Dynamically Generated!)
            const demoOtpCode = document.getElementById("demoOtpCode");
            if (demoOtpCode) {
                demoOtpCode.textContent = data.demo_otp;
                demoOtpCode.style.animation = "pulseGlow 1s 2";
            }

            // 4. Update Masked Phone & Challenge ID
            const phoneDisplay = document.getElementById("otpPhoneDisplay");
            if (phoneDisplay && data.masked_phone) {
                phoneDisplay.textContent = data.masked_phone;
            }

            const challengeIdInput = document.getElementById("challengeIdInput");
            if (challengeIdInput && data.challenge_id) {
                challengeIdInput.value = data.challenge_id;
            }

            // 5. Reset Form State & Start Timer
            const otpInput = document.getElementById("otpCodeInput");
            const verifyBtn = document.getElementById("btnVerifyOtp");
            const feedback = document.getElementById("otpFeedback");

            if (otpInput) {
                otpInput.disabled = false;
                otpInput.value = "";
                otpInput.focus();
            }
            if (verifyBtn) verifyBtn.disabled = false;
            if (feedback) {
                feedback.className = "otp-feedback-msg text-orange";
                feedback.textContent = "SIM swap condition active. Enter the dynamic 6-digit challenge code.";
            }

            const attemptLimit = document.getElementById("attemptLimitDisplay");
            if (attemptLimit) attemptLimit.textContent = "Attempts: 0 / 5";

            startOtpCountdown(5 * 60);

            // 6. Ingest Audit Row dynamically
            prependAuditRow(
                "SIM_SWAP_DETECTED",
                "CRITICAL",
                "BLOCK / REQUIRE VERIFICATION",
                75,
                `Simulated IMSI replacement detected by telecom carrier signaling. Challenge ${data.challenge_id} generated.`
            );
        } else {
            alert(data.message || "Failed to initiate SIM swap simulation.");
        }
    } catch (err) {
        console.error("SIM swap error:", err);
        alert("Network or server error communicating with telemetry gateway.");
    } finally {
        btn.disabled = false;
        btn.innerHTML = originalText;
    }
}

/**
 * Handles OTP challenge verification submission.
 */
async function submitOtpVerification(e) {
    e.preventDefault();
    const otpInput = document.getElementById("otpCodeInput");
    const challengeIdInput = document.getElementById("challengeIdInput");
    const feedback = document.getElementById("otpFeedback");
    const verifyBtn = document.getElementById("btnVerifyOtp");
    const attemptDisplay = document.getElementById("attemptLimitDisplay");

    const code = otpInput.value.trim();
    const challengeId = challengeIdInput.value.trim();

    if (!code || code.length !== 6) {
        feedback.className = "otp-feedback-msg text-red";
        feedback.textContent = "Please enter all 6 numeric digits of the OTP.";
        return;
    }

    verifyBtn.disabled = true;
    verifyBtn.textContent = "VERIFYING...";

    try {
        const response = await fetch("/verify-otp", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-Requested-With": "XMLHttpRequest"
            },
            body: JSON.stringify({
                otp: code,
                challenge_id: challengeId
            })
        });

        const data = await response.json();

        if (response.ok && data.success) {
            // Success
            feedback.className = "otp-feedback-msg text-green";
            feedback.textContent = data.message;

            otpInput.disabled = true;
            verifyBtn.disabled = true;
            verifyBtn.textContent = "VERIFIED";

            // Update SIM Status Badge
            const simBadge = document.getElementById("currentSimBadge");
            if (simBadge) {
                simBadge.className = "badge-sim badge-sim-verified";
                simBadge.textContent = "SIM SWAP VERIFIED";
            }

            if (countdownInterval) clearInterval(countdownInterval);

            // Ingest verified audit event
            prependAuditRow(
                "OTP_VERIFIED",
                "LOW",
                "ALLOW",
                10,
                "SIM swap identity challenge verified successfully. Telecom line integrity confirmed."
            );
        } else {
            // Failure (incorrect, locked, or expired)
            feedback.className = "otp-feedback-msg text-red";
            feedback.textContent = data.message;

            if (data.status === "LOCKED") {
                otpInput.disabled = true;
                verifyBtn.disabled = true;
                verifyBtn.textContent = "LOCKED";
                if (attemptDisplay) attemptDisplay.textContent = "Attempts: 5 / 5 (LOCKED)";
            } else if (data.status === "EXPIRED") {
                otpInput.disabled = true;
                verifyBtn.disabled = true;
                verifyBtn.textContent = "EXPIRED";
            } else {
                verifyBtn.disabled = false;
                verifyBtn.textContent = "VERIFY OTP";
                if (data.remaining_attempts !== undefined && attemptDisplay) {
                    const used = 5 - data.remaining_attempts;
                    attemptDisplay.textContent = `Attempts: ${used} / 5 (${data.remaining_attempts} left)`;
                }
            }

            // Ingest failed audit event
            prependAuditRow(
                "OTP_VERIFICATION_FAILED",
                "CRITICAL",
                "BLOCK / REQUIRE VERIFICATION",
                85,
                `OTP verification failure. Status: ${data.status}. ${data.message}`
            );
        }
    } catch (err) {
        console.error("Verification error:", err);
        feedback.className = "otp-feedback-msg text-red";
        feedback.textContent = "Verification request failed. Check server connection.";
        verifyBtn.disabled = false;
        verifyBtn.textContent = "VERIFY OTP";
    }
}

/**
 * 5-Minute OTP Expiration Countdown
 */
function startOtpCountdown(durationSeconds) {
    if (countdownInterval) clearInterval(countdownInterval);
    let remaining = durationSeconds;
    const timerDisplay = document.getElementById("otpTimerDisplay");

    function update() {
        const mins = Math.floor(remaining / 60);
        const secs = remaining % 60;
        const fmt = `${mins}:${secs < 10 ? '0' : ''}${secs}`;
        if (timerDisplay) {
            timerDisplay.textContent = `Expires in: ${fmt}`;
        }
        if (remaining <= 0) {
            clearInterval(countdownInterval);
            const feedback = document.getElementById("otpFeedback");
            const otpInput = document.getElementById("otpCodeInput");
            const verifyBtn = document.getElementById("btnVerifyOtp");
            if (feedback) {
                feedback.className = "otp-feedback-msg text-red";
                feedback.textContent = "OTP EXPIRED: The 5-minute security verification window has lapsed.";
            }
            if (otpInput) otpInput.disabled = true;
            if (verifyBtn) verifyBtn.disabled = true;
        }
        remaining--;
    }

    update();
    countdownInterval = setInterval(update, 1000);
}

/**
 * Real-time dashboard live clock for selected location (Asia/Kolkata IST)
 */
function startDashboardLiveClock() {
    const clockEl = document.getElementById("dashboardLiveClock");
    if (!clockEl) return;

    function renderClock() {
        try {
            const now = new Date();
            const dateStr = now.toLocaleDateString("en-GB", {
                timeZone: "Asia/Kolkata",
                day: "numeric",
                month: "short",
                year: "numeric"
            });
            const timeStr = now.toLocaleTimeString("en-US", {
                timeZone: "Asia/Kolkata",
                hour: "2-digit",
                minute: "2-digit",
                second: "2-digit",
                hour12: true
            });
            clockEl.textContent = `${dateStr}, ${timeStr} IST`;
        } catch (e) {
            // Keep existing static render
        }
    }

    renderClock();
    setInterval(renderClock, 1000);
}

document.addEventListener("DOMContentLoaded", () => {
    startDashboardLiveClock();
});

/**
 * Dynamically prepends a security audit row into the user audit table.
 */
function prependAuditRow(eventType, riskLevel, action, score, details) {
    const tbody = document.getElementById("userAuditTableBody");
    if (!tbody) return;

    const row = document.createElement("tr");
    const now = new Date();
    const dateStr = now.toLocaleDateString("en-GB", {
        timeZone: "Asia/Kolkata",
        day: "numeric",
        month: "short",
        year: "numeric"
    });
    const timeStr = now.toLocaleTimeString("en-US", {
        timeZone: "Asia/Kolkata",
        hour: "2-digit",
        minute: "2-digit",
        hour12: true
    });
    const formatted = `${dateStr}, ${timeStr} IST`;

    const scoreClass = score >= 75 ? "text-red" : (score >= 50 ? "text-orange" : (score >= 25 ? "text-yellow" : "text-green"));
    const actionClass = action.toLowerCase().replace(/ /g, "-").replace(/\//g, "-");

    row.innerHTML = `
        <td class="font-mono text-dim">${formatted}</td>
        <td><span class="event-tag tag-${eventType.toLowerCase()}">${eventType}</span></td>
        <td class="font-mono"><span class="table-loc-pill">Current Session</span></td>
        <td class="font-mono text-dim">127.0.0.1</td>
        <td><span class="font-mono font-bold ${scoreClass}">${score}/100</span></td>
        <td><span class="badge badge-action-${actionClass}">${action}</span></td>
        <td class="event-details-col">${details}</td>
    `;

    tbody.insertBefore(row, tbody.firstChild);
}
