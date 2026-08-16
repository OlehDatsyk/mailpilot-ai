/* MailPilot AI - Inbox page logic */
(function () {
  const listEl = document.getElementById("email-list");
  const searchInput = document.getElementById("search-input");
  const viewFilter = document.getElementById("filter-view");
  const categoryFilter = document.getElementById("filter-category");

  function buildQuery() {
    const params = new URLSearchParams();
    const q = searchInput.value.trim();
    if (q) params.set("query", q);
    const category = categoryFilter.value;
    if (category) params.set("category", category);

    const view = viewFilter.value;
    if (view === "important") params.set("category", "important");
    if (view === "urgent") params.set("priority", "critical");
    if (view === "needs-reply") { params.set("requires_reply", "true"); }
    if (view === "archived") { params.set("is_archived", "true"); }
    else if (view !== "archived") { params.set("is_archived", "false"); }

    params.set("limit", "100");
    return params.toString();
  }

  async function load() {
    listEl.innerHTML = `<div class="loading">Loading emails...</div>`;
    try {
      const data = await Api.get(`/api/emails?${buildQuery()}`);
      let emails = data.emails;
      if (viewFilter.value === "urgent") {
        emails = emails.filter((e) => e.urgency === "urgent" || e.priority === "critical" || e.priority === "high");
      }
      if (viewFilter.value === "followup") {
        emails = emails.filter((e) => e.requires_reply);
      }
      renderEmailList(listEl, emails);
    } catch (e) {
      listEl.innerHTML = `<div class="empty-state">Failed to load emails: ${escapeHtml(e.message)}</div>`;
    }
  }

  let debounceTimer;
  searchInput.addEventListener("input", () => {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(load, 300);
  });
  viewFilter.addEventListener("change", load);
  categoryFilter.addEventListener("change", load);
  document.getElementById("refresh-btn").addEventListener("click", load);

  load();
})();
