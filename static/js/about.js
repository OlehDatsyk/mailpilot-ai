/* MailPilot AI - About page logic */
(function () {
  async function loadTools() {
    const box = document.getElementById("tools-list");
    try {
      const data = await Api.get("/api/tools");
      box.innerHTML = `<div class="kv-list">` + data.tools.map((t) => `
        <div class="kv-row"><b>${escapeHtml(t.name)}</b><span>${escapeHtml(t.description)}</span></div>
      `).join("") + `</div>`;
    } catch (e) {
      box.innerHTML = `<div class="empty-state">Failed to load tools.</div>`;
    }
  }
  loadTools();
})();
