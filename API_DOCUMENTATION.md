# MailPilot AI - API Documentation

Base URL (local): `http://127.0.0.1:8000`. All request/response bodies are JSON unless noted. There is no authentication layer in this portfolio build (see `PROJECT_REVIEW.md` for notes on adding one before any multi-user deployment).

---

## Health & Providers

### `GET /api/health`
**Purpose:** Liveness/readiness check for deployment platforms and manual verification.
**Response 200:**
```json
{
  "status": "ok",
  "application": "MailPilot AI",
  "version": "1.0.0",
  "database": "connected",
  "email_provider": "local",
  "ai_providers": {
    "openai": {"configured": true, "model": "gpt-4o-mini"},
    "anthropic": {"configured": false, "model": "claude-3-5-sonnet-20241022"},
    "gemini": {"configured": false, "model": "gemini-1.5-flash"}
  }
}
```
**Errors:** None expected; `database` reports `"error"` if the DB check fails while the process still responds.

### `GET /api/providers`
**Purpose:** Full provider/routing configuration for the Settings page. Never returns API keys.
**Response 200:** `{ providers, primary, fallback, secondary_fallback, configured, preferred, task_routing }`

### `GET /api/tools`
**Purpose:** Lists every tool available to the agent (name, description, parameters). Powers the About page.
**Response 200:** `{ "tools": [ {"name": "...", "description": "...", "parameters": {...}}, ... ] }`

---

## Emails

### `GET /api/emails`
**Query params:** `query, sender, category, priority, is_read, requires_reply, is_archived, limit`
**Purpose:** Search/list emails.
**Response 200:** `{ "count": 12, "emails": [ {...}, ... ] }`

### `GET /api/emails/{email_id}`
**Purpose:** Fetch a single email.
**Response 200:** full email object. **404** if not found.

### `PATCH /api/emails/{email_id}`
**Body:** any of `{ "is_read": bool, "is_archived": bool, "is_answered": bool }`
**Purpose:** Update read/archive/answered flags.
**Response 200:** updated email object. **404** if not found.

### `GET /api/emails/{email_id}/analyses`
**Purpose:** List all stored AI analyses for an email (most recent first).

### `GET /api/emails/{email_id}/drafts`
**Purpose:** List all draft replies for an email.

### `POST /api/emails/classify`
**Body:** `{ "email_id": "..." }`
**Purpose:** Run AI classification (category/priority/urgency/sentiment/intent) and persist it onto the email.
**Response 200:** `{ email_id, classification, provider, fallback_used }`
**Errors:** **502** with a clean message if every configured AI provider fails or none are configured.

### `POST /api/emails/analyze`
**Body:** `{ "email_id": "..." }`
**Purpose:** Run AI analysis (summary, key points, action items, deadlines, people, companies, questions).
**Response 200:** `{ email_id, analysis, provider, fallback_used }`. **502** on total AI failure.

### `POST /api/emails/extract-actions`
**Body:** `{ "email_id": "..." }`
**Purpose:** Extract tasks/deadlines/meetings/questions/payments as structured lists.
**Response 200:** `{ email_id, actions, provider }`. **502** on total AI failure.

### `POST /api/emails/reply`
**Body:** `{ "email_id": "...", "tone": "professional", "length": "medium", "custom_instructions": "" }`
**Purpose:** Generate a new draft reply (persists a `DraftReply` row, status `draft`).
**Response 200:** `{ draft, provider, fallback_used }`. **502** on total AI failure.

### `POST /api/emails/review-reply`
**Body:** `{ "draft_id": "..." }` **or** `{ "subject": "...", "body": "..." }`
**Purpose:** AI review of a draft's grammar, clarity, tone, professionalism, and completeness.
**Response 200:** `{ review, provider, fallback_used }`. **400** if no content to review. **502** on total AI failure.

---

## Agent

### `POST /api/agent/run`
**Body:** `{ "request": "Help me deal with today's emails", "email_ids": ["..."] , "max_emails": 10 }` (`email_ids` and `max_emails` optional)
**Purpose:** Execute the full agentic workflow (plan -> classify -> analyze -> extract actions -> draft replies -> follow-ups) over a bounded set of emails.
**Response 200:** `{ execution_id, status, plan, progress, emails_processed, urgent_count, unanswered_count, drafts_created, followups_created, fallback_events, summary, duration_ms }`. `status` is `"completed"` or `"failed"`; a failed run still returns partial `progress`.

### `GET /api/agent/executions?limit=20`
**Purpose:** List recent agent runs (Activity page).

### `GET /api/agent/executions/{execution_id}`
**Purpose:** Fetch one execution record in full. **404** if not found.

---

## Drafts

### `GET /api/drafts?status=draft`
**Purpose:** List draft replies, optionally filtered by status (`draft|approved|sent|discarded`).

### `POST /api/drafts`
**Body:** `{ "email_id": "...", "subject": "", "body": "", "tone": "professional", "length": "medium" }`
**Purpose:** Manually create a draft (e.g. from a blank reply). **404** if `email_id` doesn't exist.

### `GET /api/drafts/{draft_id}`
**Purpose:** Fetch one draft. **404** if not found.

### `PATCH /api/drafts/{draft_id}`
**Body:** any of `{ "subject", "body", "status" }`
**Purpose:** Edit a draft or change its status.

### `DELETE /api/drafts/{draft_id}`
**Purpose:** Delete a draft. **404** if not found.

### `POST /api/drafts/{draft_id}/improve`
**Body:** `{ "draft_id": "...", "action": "improve|regenerate|shorten|expand|more_professional|friendlier", "custom_instructions": "" }`
**Purpose:** Rewrite an existing draft in place using AI. **502** on total AI failure.

### `POST /api/drafts/{draft_id}/send`
**Body:** `{ "confirm": true }`
**Purpose:** **The only endpoint that can send an email.** Requires `confirm: true` - the human-in-the-loop gate.
**Response 200:** `{ sent: true, result: {...}, draft: {...} }`
**Errors:** **400** if `confirm` is not `true`. **404** if the draft/email doesn't exist. **409** if the active email provider isn't configured to actually send (e.g. `EMAIL_PROVIDER=gmail` but OAuth2 hasn't been completed). **502** if the provider's send call fails.

---

## Tasks

### `GET /api/tasks?status=open`
**Purpose:** List follow-up tasks, optionally filtered by status.

### `POST /api/tasks`
**Body:** `{ "title": "...", "description": "", "due_date": "", "priority": "medium", "email_id": null }`
**Purpose:** Create a follow-up task.

### `PATCH /api/tasks/{task_id}`
**Body:** any of `{ "title", "description", "due_date", "status", "priority" }`
**Purpose:** Update a task. **404** if not found.

### `DELETE /api/tasks/{task_id}`
**Purpose:** Delete a task. **404** if not found.

---

## Settings

### `GET /api/settings`
**Purpose:** Fetch stored user preferences and provider configuration status.

### `POST /api/settings`
**Body:** any of `{ "preferred_provider", "preferred_tone", "preferred_length", "signature", "working_hours" }`
**Purpose:** Save preferences. Setting `preferred_provider` also updates the live in-memory router for the current process.

### `POST /api/settings/clear`
**Purpose:** Delete all stored preferences and revert to defaults.

---

## Dashboard & Activity

### `GET /api/dashboard/stats`
**Purpose:** Aggregate counts for the dashboard (total, unread, important, urgent, requires-reply, open follow-ups, AI-processed, provider usage breakdown).

### `GET /api/activity?limit=30`
**Purpose:** Recent agent executions and AI usage records for the Activity page.

---

## Export

### `POST /api/export`
**Body:** `{ "format": "markdown|html|txt|json", "email_ids": ["..."] }` (`email_ids` optional - omit for all emails)
**Purpose:** Generate a report file under `data/exports/` and return its content inline.
**Response 200:** `{ format, path, email_count, content }`

---

## Gmail OAuth2

### `GET /api/gmail/status`
**Purpose:** Whether Gmail is connected, whether OAuth2 client credentials are configured, and setup instructions if not.

### `GET /api/gmail/connect`
**Purpose:** Returns the Google OAuth2 consent URL to open in a new tab. **409** if `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET` aren't set.

### `GET /api/gmail/oauth2callback?code=...`
**Purpose:** OAuth2 redirect target; exchanges the authorization code for tokens and caches them locally. **502** if the exchange fails.

---

## Error Format

All error responses share the shape `{ "detail": "human-readable message" }`. Internal exceptions are always caught and converted to a generic `500` - raw stack traces, provider error text, and secrets are never returned to the client (see `ARCHITECTURE.md` §11 and `README.md` §Security).
