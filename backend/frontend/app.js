document.addEventListener("DOMContentLoaded", () => {

    const btn = document.getElementById("load-btn");
    const errorDiv = document.getElementById("error-message");
    const activityBody = document.getElementById("activity-body");

    const elements = {
        ai: document.getElementById("val-ai"),
        drafts: document.getElementById("val-drafts"),
        safety: document.getElementById("val-safety"),
        rateHits: document.getElementById("val-rate-hits"),
        rateLimit: document.getElementById("val-rate-limit"),
        profilesCount: document.getElementById("val-profiles-count"),
        avgFormality: document.getElementById("val-avg-formality"),
        avgDirectness: document.getElementById("val-avg-directness")
    };

    // Automatically load metrics when page opens
    fetchMetrics();

    // Refresh button
    btn.addEventListener("click", () => {
        fetchMetrics();
    });

    async function fetchMetrics() {

        hideError();
        setLoading();

        try {

            const response = await fetch("http://localhost:8000/metrics/dashboard");

            if (!response.ok) {
                throw new Error("Failed to load metrics.");
            }

            const json = await response.json();
            const data = json.data;

            // Usage Stats
            elements.ai.textContent = data.ai_generations_total;
            elements.drafts.textContent = data.drafts_created_total;

            // Safety & Limits
            elements.safety.textContent = data.safety_flags_total;
            elements.rateHits.textContent = data.rate_limit_hits_total;
            elements.rateLimit.textContent = data.rate_limit_per_hour + " / hr";

            // Style Profiles
            elements.profilesCount.textContent = data.total_profiles_configured;
            elements.avgFormality.textContent = data.average_formality !== null ? `${data.average_formality}/5` : "--";
            elements.avgDirectness.textContent = data.average_directness !== null ? `${data.average_directness}/5` : "--";

            // Recent Activity Log
            renderActivityLog(data.recent_events);

        }
        catch (err) {

            showError(err.message);
            resetValues();

        }

    }

    function renderActivityLog(events) {
        if (!events || events.length === 0) {
            activityBody.innerHTML = `
                <tr>
                    <td colspan="4" class="empty-state">No recent activity events recorded.</td>
                </tr>
            `;
            return;
        }

        activityBody.innerHTML = events.map(event => {
            const timeStr = event.timestamp ? new Date(event.timestamp).toLocaleString() : "--";
            const userStr = event.user_id ? event.user_id.substring(0, 8) + "..." : "System";
            
            // Badge style mapping
            let badgeClass = "badge";
            if (event.event_type === "ai_generation") badgeClass += " badge-ai";
            else if (event.event_type === "safety_flag") badgeClass += " badge-safety";
            else if (event.event_type === "draft_created") badgeClass += " badge-draft";
            else if (event.event_type === "style_profile_updated") badgeClass += " badge-style";
            else if (event.event_type === "rate_limit_hit") badgeClass += " badge-rate";

            const eventTypeLabel = event.event_type ? event.event_type.replace(/_/g, " ") : "--";

            // Metadata rendering
            let metadataStr = "--";
            if (event.metadata) {
                if (typeof event.metadata === "object") {
                    metadataStr = JSON.stringify(event.metadata);
                } else {
                    metadataStr = String(event.metadata);
                }
            }

            return `
                <tr>
                    <td class="timestamp">${timeStr}</td>
                    <td><span class="${badgeClass}">${eventTypeLabel}</span></td>
                    <td class="font-mono">${userStr}</td>
                    <td class="font-mono">${escapeHtml(metadataStr)}</td>
                </tr>
            `;
        }).join("");
    }

    function escapeHtml(str) {
        return str
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }

    function showError(message) {
        errorDiv.textContent = message;
        errorDiv.classList.remove("hidden");
    }

    function hideError() {
        errorDiv.classList.add("hidden");
    }

    function setLoading() {
        Object.values(elements).forEach(el => {
            if (el) el.textContent = "...";
        });
        activityBody.innerHTML = `
            <tr>
                <td colspan="4" class="empty-state">Loading events...</td>
            </tr>
        `;
    }

    function resetValues() {
        Object.values(elements).forEach(el => {
            if (el) el.textContent = "--";
        });
        activityBody.innerHTML = `
            <tr>
                <td colspan="4" class="empty-state">Failed to load events.</td>
            </tr>
        `;
    }

});