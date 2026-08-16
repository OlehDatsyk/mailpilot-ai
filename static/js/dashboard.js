/* MailPilot AI - Dashboard page logic */
(async function () {
  async function loadStats() {
    try {
      const stats = await Api.get("/api/dashboard/stats");
      document.getElementById("stat-total").textContent = stats.total_emails;
      document.getElementById("stat-unread").textContent = stats.unread;
      document.getElementById("stat-important").textContent = stats.important;
      document.getElementById("stat-urgent").textContent = stats.urgent;
      document.getElementById("stat-reply").textContent = stats.requires_reply;
      document.getElementById("stat-followups").textContent = stats.open_followups;
      document.getElementById("stat-processed").textContent = stats.ai_processed;
      const providers = Object.keys(stats.provider_usage || {});
      document.getElementById("stat-provider").textContent = providers.length ? providers.join(", ") : "-";
    } catch (e) {
      Toast.error("Failed to load dashboard stats: " + e.message);
    }
  }

  async function loadRecentEmails() {
    const container = document.getElementById("recent-emails");
    try {
      const data = await Api.get("/api/emails?limit=6");
      renderEmailList(container, data.emails);
    } catch (e) {
      container.innerHTML = `<div class="empty-state">Failed to load emails.</div>`;
    }
  }

  function renderProgress(steps) {
    const box = document.getElementById("agent-progress");
    box.classList.remove("hidden");
    box.innerHTML = steps.map((s) => `<div class="step done">${escapeHtml(s.step)}</div>`).join("");
  }

  async function runAgent() {
    const request = document.getElementById("agent-request").value.trim();
    if (!request) { Toast.warning("Please describe what you want the agent to do."); return; }
    const btn = document.getElementById("run-agent-btn");
    btn.disabled = true;
    btn.textContent = "Running...";
    document.getElementById("agent-result").classList.add("hidden");
    document.getElementById("agent-progress").classList.add("hidden");
    try {
      const result = await Api.post("/api/agent/run", { request });
      renderProgress(result.progress || []);
      const resultBox = document.getElementById("agent-result");
      resultBox.classList.remove("hidden");
      if (result.status === "completed") {
        resultBox.innerHTML = `<strong>✓ ${escapeHtml(result.summary)}</strong>` +
          (result.fallback_events && result.fallback_events.length
            ? `<div class="muted" style="margin-top:8px;">Fallback events: ${result.fallback_events.length}</div>` : "");
        Toast.success("Agent run completed.");
      } else {
        resultBox.innerHTML = `<strong>⚠ ${escapeHtml(result.error || "Agent run failed.")}</strong>`;
        Toast.error(result.error || "Agent run failed.");
      }
      loadStats();
      loadRecentEmails();
    } catch (e) {
      Toast.error("Agent run failed: " + e.message);
    } finally {
      btn.disabled = false;
      btn.textContent = "▶ Run Agent";
    }
  }

  document.getElementById("run-agent-btn").addEventListener("click", runAgent);
  loadStats();
  loadRecentEmails();
})();
