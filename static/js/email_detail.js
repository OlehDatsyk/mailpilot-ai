/* MailPilot AI - Email detail page logic */
(function () {
  const panel = document.getElementById("email-panel");
  const analysisPanel = document.getElementById("analysis-panel");

  function renderEmail(email) {
    panel.innerHTML = `
      <div class="detail-meta">
        <strong>From</strong><span>${escapeHtml(email.sender_name)} &lt;${escapeHtml(email.sender_email)}&gt;</span>
        <strong>To</strong><span>${escapeHtml(email.recipient_email)}</span>
        <strong>Subject</strong><span>${escapeHtml(email.subject)}</span>
        <strong>Date</strong><span>${escapeHtml(email.received_at)}</span>
        <strong>Category</strong><span>${categoryTag(email.category)} ${priorityTag(email.priority)} ${urgencyTag(email.urgency)}</span>
        <strong>Intent</strong><span>${escapeHtml(email.intent)}</span>
        <strong>AI Provider</strong><span>${escapeHtml(email.ai_provider_used || "not processed yet")}</span>
      </div>
      <div class="detail-body">${escapeHtml(email.body)}</div>
    `;
    // Mark as read
    if (!email.is_read) {
      Api.patch(`/api/emails/${email.id}`, { is_read: true }).catch(() => {});
    }
  }

  function renderAnalysis(a) {
    analysisPanel.innerHTML = `
      <div class="kv-list">
        <div class="kv-row"><b>Summary</b><span>${escapeHtml(a.summary)}</span></div>
        <div class="kv-row"><b>Detailed Summary</b><span>${escapeHtml(a.detailed_summary)}</span></div>
        <div class="kv-row"><b>Key Points</b><span class="chip-list">${(a.key_points || []).map((k) => `<span class="chip">${escapeHtml(k)}</span>`).join("") || "-"}</span></div>
        <div class="kv-row"><b>Action Items</b><span class="chip-list">${(a.action_items || []).map((k) => `<span class="chip">${escapeHtml(k)}</span>`).join("") || "-"}</span></div>
        <div class="kv-row"><b>Deadlines</b><span class="chip-list">${(a.deadlines || []).map((k) => `<span class="chip">${escapeHtml(k)}</span>`).join("") || "-"}</span></div>
        <div class="kv-row"><b>Questions</b><span class="chip-list">${(a.questions || []).map((k) => `<span class="chip">${escapeHtml(k)}</span>`).join("") || "-"}</span></div>
        <div class="kv-row"><b>Suggested Next Step</b><span>${escapeHtml(a.suggested_next_step) || "-"}</span></div>
        <div class="kv-row"><b>Confidence</b><span>${(a.confidence * 100).toFixed(0)}% (via ${escapeHtml(a.provider_used)})</span></div>
      </div>`;
  }

  async function loadEmail() {
    try {
      const email = await Api.get(`/api/emails/${EMAIL_ID}`);
      renderEmail(email);
    } catch (e) {
      panel.innerHTML = `<div class="empty-state">Failed to load email: ${escapeHtml(e.message)}</div>`;
    }
  }

  async function loadLatestAnalysis() {
    try {
      const data = await Api.get(`/api/emails/${EMAIL_ID}/analyses`);
      if (data.analyses && data.analyses.length) renderAnalysis(data.analyses[0]);
    } catch (e) { /* ignore, no analysis yet */ }
  }

  document.getElementById("classify-btn").addEventListener("click", async () => {
    try {
      await Api.post("/api/emails/classify", { email_id: EMAIL_ID });
      Toast.success("Email classified.");
      loadEmail();
    } catch (e) {
      Toast.error("Classification failed: " + e.message);
    }
  });

  document.getElementById("analyze-btn").addEventListener("click", async () => {
    analysisPanel.innerHTML = `<div class="loading">Analyzing...</div>`;
    try {
      const result = await Api.post("/api/emails/analyze", { email_id: EMAIL_ID });
      renderAnalysis(result.analysis);
      Toast.success(`Analysis complete via ${result.provider}${result.fallback_used ? " (fallback used)" : ""}.`);
    } catch (e) {
      analysisPanel.innerHTML = `<div class="empty-state">Analysis failed: ${escapeHtml(e.message)}</div>`;
      Toast.error("Analysis failed: " + e.message);
    }
  });

  loadEmail();
  loadLatestAnalysis();
})();
