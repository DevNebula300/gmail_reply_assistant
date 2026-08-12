document.addEventListener("DOMContentLoaded", () => {

    const btn = document.getElementById("load-btn");
    const errorDiv = document.getElementById("error-message");
    const activityBody = document.getElementById("activity-body");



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



            // Overview Stats
            document.getElementById("stat-generated").textContent = data.ai_generations_total || 0;
            document.getElementById("stat-rewritten").textContent = data.drafts_rewritten_total || 0;
            document.getElementById("stat-saved").textContent = data.drafts_created_total || 0;

            // Recent Activity Log
            renderActivityLog(data.recent_events);

        }
        catch (err) {

            showError(err.message);
            resetValues();

        }

    }

    function renderActivityLog(events) {
        const importantEvents = events || [];

        if (importantEvents.length === 0) {
            activityBody.innerHTML = `
                <tr>
                    <td colspan="4" class="empty-state">No activity events recorded.</td>
                </tr>
            `;
            return;
        }

        activityBody.innerHTML = importantEvents.map(event => {
            const timeStr = event.timestamp ? new Date(event.timestamp).toLocaleString() : "--";
            const userStr = event.user_id ? event.user_id.substring(0, 8) + "..." : "System";
            
            // Badge style mapping
            let badgeClass = "badge";
            if (event.event_type === "ai_generation") badgeClass += " badge-ai";
            else if (event.event_type === "safety_flag") badgeClass += " badge-safety";
            else if (event.event_type === "draft_created") badgeClass += " badge-draft";
            else if (event.event_type === "draft_rewritten") badgeClass += " badge-draft";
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

        activityBody.innerHTML = `
            <tr>
                <td colspan="4" class="empty-state">Loading events...</td>
            </tr>
        `;
    }

    function resetValues() {

        activityBody.innerHTML = `
            <tr>
                <td colspan="4" class="empty-state">Failed to load events.</td>
            </tr>
        `;
    }

});