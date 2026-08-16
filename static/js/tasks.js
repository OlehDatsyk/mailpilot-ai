/* MailPilot AI - Tasks page logic */
(function () {
  const listEl = document.getElementById("task-list");
  const statusFilter = document.getElementById("task-status-filter");

  function taskRowHtml(task) {
    return `
      <div class="task-row" data-id="${task.id}">
        <div class="task-row-main">
          <strong>${escapeHtml(task.title)}</strong>
          <span class="muted">${escapeHtml(task.description || "")}</span>
          <span class="email-tags">${priorityTag(task.priority)}<span class="tag">${escapeHtml(task.status)}</span>${task.due_date ? `<span class="tag">due ${escapeHtml(task.due_date)}</span>` : ""}</span>
        </div>
        <div class="task-row-actions">
          <select class="status-select">
            <option value="open" ${task.status === "open" ? "selected" : ""}>Open</option>
            <option value="in_progress" ${task.status === "in_progress" ? "selected" : ""}>In Progress</option>
            <option value="done" ${task.status === "done" ? "selected" : ""}>Done</option>
            <option value="cancelled" ${task.status === "cancelled" ? "selected" : ""}>Cancelled</option>
          </select>
          <button class="btn btn-ghost delete-btn">🗑</button>
        </div>
      </div>`;
  }

  async function load() {
    listEl.innerHTML = `<div class="loading">Loading tasks...</div>`;
    try {
      const status = statusFilter.value;
      const data = await Api.get(`/api/tasks${status ? "?status=" + status : ""}`);
      if (!data.tasks.length) {
        listEl.innerHTML = `<div class="empty-state">No tasks yet.</div>`;
        return;
      }
      listEl.innerHTML = data.tasks.map(taskRowHtml).join("");
      listEl.querySelectorAll(".task-row").forEach((row) => {
        const id = row.dataset.id;
        row.querySelector(".status-select").addEventListener("change", async (e) => {
          try {
            await Api.patch(`/api/tasks/${id}`, { status: e.target.value });
            Toast.success("Task updated.");
          } catch (err) { Toast.error(err.message); }
        });
        row.querySelector(".delete-btn").addEventListener("click", async () => {
          try {
            await Api.del(`/api/tasks/${id}`);
            row.remove();
            Toast.success("Task deleted.");
          } catch (err) { Toast.error(err.message); }
        });
      });
    } catch (e) {
      listEl.innerHTML = `<div class="empty-state">Failed to load tasks: ${escapeHtml(e.message)}</div>`;
    }
  }

  document.getElementById("add-task-btn").addEventListener("click", async () => {
    const title = document.getElementById("task-title").value.trim();
    if (!title) { Toast.warning("Enter a task title."); return; }
    try {
      await Api.post("/api/tasks", {
        title,
        due_date: document.getElementById("task-due").value,
        priority: document.getElementById("task-priority").value,
      });
      document.getElementById("task-title").value = "";
      document.getElementById("task-due").value = "";
      Toast.success("Task created.");
      load();
    } catch (e) {
      Toast.error("Failed to create task: " + e.message);
    }
  });

  statusFilter.addEventListener("change", load);
  load();
})();
