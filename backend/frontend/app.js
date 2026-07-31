document.addEventListener("DOMContentLoaded", () => {

    const btn = document.getElementById("load-btn");
    const errorDiv = document.getElementById("error-message");

    const elements = {
        ai: document.getElementById("val-ai"),
        safety: document.getElementById("val-safety"),
        drafts: document.getElementById("val-drafts"),
        style: document.getElementById("val-style")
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

            const response = await fetch("/metrics/dashboard");

            if (!response.ok) {
                throw new Error("Failed to load metrics.");
            }

            const json = await response.json();
            const data = json.data;

            elements.ai.textContent = data.ai_generations_total;
            elements.safety.textContent = data.safety_flags_total;
            elements.drafts.textContent = data.drafts_created_total;
            elements.style.textContent = data.style_profiles_updated_total;

        }
        catch (err) {

            showError(err.message);
            resetValues();

        }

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
            el.textContent = "...";
        });
    }

    function resetValues() {
        Object.values(elements).forEach(el => {
            el.textContent = "--";
        });
    }

});