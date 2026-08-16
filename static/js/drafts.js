/* MailPilot AI - Drafts page logic */
(function () {
  const listEl = document.getElementById("draft-list");
  const statusFilter = document.getElementById("draft-status-filter");

  function draftRowHtml(draft) {
    return `
      <div class="draft-row" data-id="${draft.id}">
        <div class="draft-row-main">
          <strong>${escapeHtml(draft.subject)}</strong>
          <span class="muted">${escapeHtml((draft.body || "").slice(0, 140))}${draft.body && draft.body.length > 140 ? "..." : ""}</span>
          <span class="email-tags"><span class="tag">${escapeHtml(draft.status)}</span><span class="tag">${escapeHtml(draft.tone)}</span></span>
        </div>
        <div class="draft-row-actions">
          <a class="btn btn-secondary" href="/reply/${draft.email_id}">Open</a>
          <button class="btn btn-ghost delete-btn">🗑</button>
        </div>
      </div>`;
  }

  async function load() {
    listEl.innerHTML = `<div class="loading">Loading drafts...</div>`;
    try {
      const status = statusFilter.value;
      const data = await Api.get(`/api/drafts${status ? "?status=" + status : ""}`);
      if (!data.drafts.length) {
        listEl.innerHTML = `<div class="empty-state">No drafts yet. Generate one from an email's reply workspace.</div>`;
        return;
      }
      listEl.innerHTML = data.drafts.map(draftRowHtml).join("");
      listEl.querySelectorAll(".delete-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const row = btn.closest(".draft-row");
          try {
            await Api.del(`/api/drafts/${row.dataset.id}`);
            row.remove();
            Toast.success("Draft deleted.");
          } catch (e) { Toast.error(e.message); }
        });
      });
    } catch (e) {
      listEl.innerHTML = `<div class="empty-state">Failed to load drafts: ${escapeHtml(e.message)}</div>`;
    }
  }

  statusFilter.addEventListener("change", load);
  load();
})();
