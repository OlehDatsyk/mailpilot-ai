/* MailPilot AI - Settings page logic */
(function () {
  async function loadProviders() {
    const box = document.getElementById("provider-status");
    try {
      const data = await Api.get("/api/providers");
      const providers = data.providers;
      box.innerHTML = Object.entries(providers).map(([name, info]) => `
        <div class="provider-card">
          <div><span class="status-dot ${info.configured ? "status-on" : "status-off"}"></span><strong>${escapeHtml(name)}</strong></div>
          <span class="muted">${info.configured ? "Configured" : "Not Configured"}</span>
          <span class="muted">Model: ${escapeHtml(info.model)}</span>
        </div>`).join("");
    } catch (e) {
      box.innerHTML = `<div class="empty-state">Failed to load provider status.</div>`;
    }
  }

  async function loadPreferences() {
    try {
      const data = await Api.get("/api/settings");
      const p = data.preferences;
      document.getElementById("pref-provider").value = p.preferred_provider || "";
      document.getElementById("pref-tone").value = p.preferred_tone || "professional";
      document.getElementById("pref-length").value = p.preferred_length || "medium";
      document.getElementById("pref-signature").value = p.signature || "";
      document.getElementById("pref-hours").value = p.working_hours || "";
    } catch (e) {
      Toast.error("Failed to load preferences: " + e.message);
    }
  }

  document.getElementById("save-prefs-btn").addEventListener("click", async () => {
    try {
      await Api.post("/api/settings", {
        preferred_provider: document.getElementById("pref-provider").value,
        preferred_tone: document.getElementById("pref-tone").value,
        preferred_length: document.getElementById("pref-length").value,
        signature: document.getElementById("pref-signature").value,
        working_hours: document.getElementById("pref-hours").value,
      });
      Toast.success("Preferences saved.");
    } catch (e) {
      Toast.error("Failed to save preferences: " + e.message);
    }
  });

  document.getElementById("clear-prefs-btn").addEventListener("click", async () => {
    if (!window.confirm("Clear all saved preferences?")) return;
    try {
      await Api.post("/api/settings/clear", {});
      Toast.success("Preferences cleared.");
      loadPreferences();
    } catch (e) {
      Toast.error("Failed to clear preferences: " + e.message);
    }
  });

  async function loadGmailStatus() {
    const status = document.getElementById("gmail-status");
    try {
      const data = await Api.get("/api/gmail/status");
      status.textContent = data.configured
        ? "Gmail is connected."
        : "Gmail is not connected. " + data.instructions;
    } catch (e) {
      status.textContent = "Unable to check Gmail status.";
    }
  }

  document.getElementById("gmail-connect-btn").addEventListener("click", async () => {
    try {
      const data = await Api.get("/api/gmail/connect");
      window.open(data.authorization_url, "_blank");
    } catch (e) {
      Toast.error("Gmail is not configured: " + e.message);
    }
  });

  document.querySelectorAll("[data-export]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      try {
        const result = await Api.post("/api/export", { format: btn.dataset.export });
        Toast.success(`Exported ${result.email_count} emails to ${result.path}`);
      } catch (e) {
        Toast.error("Export failed: " + e.message);
      }
    });
  });

  loadProviders();
  loadPreferences();
  loadGmailStatus();
})();
