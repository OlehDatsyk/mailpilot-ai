/* MailPilot AI - shared rendering helpers used across pages. */
function fmtDate(iso) {
  if (!iso) return "";
  const d = new Date(iso);
  if (isNaN(d)) return iso;
  const now = new Date();
  const sameDay = d.toDateString() === now.toDateString();
  if (sameDay) return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  return d.toLocaleDateString([], { month: "short", day: "numeric" });
}

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function priorityTag(priority) {
  return `<span class="tag tag-${priority}">${escapeHtml(priority)}</span>`;
}

function categoryTag(category) {
  return `<span class="tag">${escapeHtml(category)}</span>`;
}

function urgencyTag(urgency) {
  if (urgency === "urgent") return `<span class="tag tag-urgent">urgent</span>`;
  return "";
}

function emailCardHtml(email) {
  const unreadClass = email.is_read ? "" : "unread";
  return `
    <div class="email-card ${unreadClass}" data-id="${email.id}">
      <div class="email-card-top">
        <span class="email-sender">${escapeHtml(email.sender_name || email.sender_email)}</span>
        <span class="email-date">${fmtDate(email.received_at)}</span>
      </div>
      <div class="email-subject">${escapeHtml(email.subject)}</div>
      <div class="email-snippet">${escapeHtml(email.snippet)}</div>
      <div class="email-tags">
        ${priorityTag(email.priority)}
        ${urgencyTag(email.urgency)}
        ${categoryTag(email.category)}
        ${email.requires_reply && !email.is_answered ? '<span class="tag">needs reply</span>' : ""}
      </div>
    </div>`;
}

function renderEmailList(container, emails, opts) {
  opts = opts || {};
  if (!emails || emails.length === 0) {
    container.innerHTML = `<div class="empty-state">No emails found.</div>`;
    return;
  }
  container.innerHTML = emails.map(emailCardHtml).join("");
  container.querySelectorAll(".email-card").forEach((card) => {
    card.addEventListener("click", () => {
      window.location.href = `/email/${card.dataset.id}`;
    });
  });
}
