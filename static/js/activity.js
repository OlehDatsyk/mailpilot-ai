/* MailPilot AI - Activity page logic */
(function () {
  function executionRow(e) {
    return `
      <div class="task-row">
        <div class="task-row-main">
          <strong>${escapeHtml(e.task_description)}</strong>
          <span class="muted">Status: ${escapeHtml(e.status)} · ${e.duration_ms}ms · Iterations: ${e.iterations} · Tools: ${(e.tools_used || []).join(", ") || "none"}</span>
          ${e.fallback_events && e.fallback_events.length ? `<span class="muted">⚠ Fallback events: ${e.fallback_events.length}</span>` : ""}
          <span class="muted">${escapeHtml(e.created_at)}</span>
        </div>
      </div>`;
  }

  function usageRow(u) {
    return `
      <div class="task-row">
        <div class="task-row-main">
          <strong>${escapeHtml(u.provider)} · ${escapeHtml(u.operation)}</strong>
          <span class="muted">${u.success ? "✅ success" : "❌ failed"}${u.fallback_used ? " (fallback)" : ""} · ${u.duration_ms}ms · model: ${escapeHtml(u.model)}</span>
          <span class="muted">${escapeHtml(u.created_at)}</span>
        </div>
      </div>`;
  }

  async function load() {
    try {
      const data = await Api.get("/api/activity");
      const execEl = document.getElementById("executions-list");
      const usageEl = document.getElementById("usage-list");
      execEl.innerHTML = data.executions.length ? data.executions.map(executionRow).join("") : `<div class="empty-state">No agent runs yet.</div>`;
      usageEl.innerHTML = data.ai_usage.length ? data.ai_usage.map(usageRow).join("") : `<div class="empty-state">No AI calls yet.</div>`;
    } catch (e) {
      Toast.error("Failed to load activity: " + e.message);
    }
  }

  load();
})();
