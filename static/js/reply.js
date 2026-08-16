/* MailPilot AI - AI Reply Workspace logic */
(function () {
  let currentDraftId = null;

  async function loadOriginal() {
    const box = document.getElementById("original-email");
    try {
      const email = await Api.get(`/api/emails/${EMAIL_ID}`);
      box.innerHTML = `
        <div class="detail-meta">
          <strong>From</strong><span>${escapeHtml(email.sender_name)} &lt;${escapeHtml(email.sender_email)}&gt;</span>
          <strong>Subject</strong><span>${escapeHtml(email.subject)}</span>
        </div>
        <div class="detail-body">${escapeHtml(email.body)}</div>`;
    } catch (e) {
      box.innerHTML = `<div class="empty-state">Failed to load email.</div>`;
    }
  }

  function showDraft(draft) {
    currentDraftId = draft.id;
    document.getElementById("draft-box").classList.remove("hidden");
    document.getElementById("draft-subject").value = draft.subject || "";
    document.getElementById("draft-body").value = draft.body || "";
    document.getElementById("draft-confidence").textContent = draft.confidence ? `${Math.round(draft.confidence * 100)}%` : "-";
    document.getElementById("draft-provider").textContent = draft.provider_used || "-";
  }

  async function generate() {
    const btn = document.getElementById("generate-btn");
    btn.disabled = true; btn.textContent = "Generating...";
    try {
      const result = await Api.post("/api/emails/reply", {
        email_id: EMAIL_ID,
        tone: document.getElementById("tone-select").value,
        length: document.getElementById("length-select").value,
        custom_instructions: document.getElementById("custom-instructions").value,
      });
      showDraft(result.draft);
      Toast.success(`Draft generated via ${result.provider}${result.fallback_used ? " (fallback used)" : ""}.`);
    } catch (e) {
      Toast.error("Failed to generate draft: " + e.message);
    } finally {
      btn.disabled = false; btn.textContent = "✨ Generate Draft";
    }
  }

  async function improve(action) {
    if (!currentDraftId) { Toast.warning("Generate a draft first."); return; }
    try {
      const result = await Api.post(`/api/drafts/${currentDraftId}/improve`, { draft_id: currentDraftId, action });
      showDraft(result.draft);
      Toast.success("Draft updated.");
    } catch (e) {
      Toast.error("Failed to update draft: " + e.message);
    }
  }

  async function review() {
    if (!currentDraftId) { Toast.warning("Generate a draft first."); return; }
    const box = document.getElementById("review-result");
    box.classList.remove("hidden");
    box.innerHTML = `<div class="loading">Reviewing...</div>`;
    try {
      const result = await Api.post("/api/emails/review-reply", { draft_id: currentDraftId });
      const r = result.review;
      box.innerHTML = `
        <div class="kv-list" style="margin-top:10px;">
          <div class="kv-row"><b>Approved</b><span>${r.approved ? "✅ Ready to send" : "⚠ Needs changes"}</span></div>
          <div class="kv-row"><b>Grammar OK</b><span>${r.grammar_ok ? "Yes" : "No"}</span></div>
          <div class="kv-row"><b>Clarity</b><span>${Math.round(r.clarity_score * 100)}%</span></div>
          <div class="kv-row"><b>Professionalism</b><span>${Math.round(r.professionalism_score * 100)}%</span></div>
          <div class="kv-row"><b>Ambiguous Points</b><span>${(r.ambiguous_points || []).join(", ") || "None"}</span></div>
          <div class="kv-row"><b>Missing Info</b><span>${(r.missing_information || []).join(", ") || "None"}</span></div>
          <div class="kv-row"><b>Feedback</b><span>${escapeHtml(r.overall_feedback)}</span></div>
        </div>`;
    } catch (e) {
      box.innerHTML = `<div class="empty-state">Review failed: ${escapeHtml(e.message)}</div>`;
    }
  }

  async function save() {
    if (!currentDraftId) { Toast.warning("Generate a draft first."); return; }
    try {
      await Api.patch(`/api/drafts/${currentDraftId}`, {
        subject: document.getElementById("draft-subject").value,
        body: document.getElementById("draft-body").value,
        status: "approved",
      });
      Toast.success("Draft saved.");
    } catch (e) {
      Toast.error("Failed to save draft: " + e.message);
    }
  }

  function copy() {
    const text = document.getElementById("draft-body").value;
    navigator.clipboard.writeText(text).then(() => Toast.success("Copied to clipboard."));
  }

  async function send() {
    if (!currentDraftId) { Toast.warning("Generate a draft first."); return; }
    const confirmed = window.confirm(
      "MailPilot AI never sends email automatically.\n\nSend this email now? This action cannot be undone."
    );
    if (!confirmed) return;
    try {
      // Persist any edits before sending.
      await Api.patch(`/api/drafts/${currentDraftId}`, {
        subject: document.getElementById("draft-subject").value,
        body: document.getElementById("draft-body").value,
      });
      const result = await Api.post(`/api/drafts/${currentDraftId}/send`, { confirm: true });
      Toast.success(result.result && result.result.note ? result.result.note : "Email sent.");
    } catch (e) {
      Toast.error("Send failed: " + e.message);
    }
  }

  document.getElementById("generate-btn").addEventListener("click", generate);
  document.getElementById("review-btn").addEventListener("click", review);
  document.getElementById("save-btn").addEventListener("click", save);
  document.getElementById("copy-btn").addEventListener("click", copy);
  document.getElementById("send-btn").addEventListener("click", send);
  document.querySelectorAll("[data-action]").forEach((btn) => {
    btn.addEventListener("click", () => improve(btn.dataset.action));
  });

  loadOriginal();
})();
