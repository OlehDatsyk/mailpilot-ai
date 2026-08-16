# MailPilot AI - Architecture

This document explains how MailPilot AI is put together: the frontend, the FastAPI layer, the agent and planner, the AI provider abstraction and fallback system, the email provider abstraction (local vs Gmail), the tool layer, the database, memory, human-approval safeguards, and deployment.

## 1. High-Level Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│  Frontend  (templates/*.html + static/css + static/js, vanilla JS)  │
│  Dashboard · Inbox · Email Detail · AI Reply · Tasks · Drafts ·     │
│  Settings · Activity · About                                        │
└───────────────────────────────┬───────────────────────────────────┘
                                 │ fetch() -> JSON over REST
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│  FastAPI app (app.py)                                                │
│  - Route handlers, request/response validation (schemas.py)          │
│  - Global exception handler (never leaks internals)                  │
│  - Structured request logging middleware                             │
└───────┬───────────────┬───────────────┬───────────────┬─────────────┘
        │               │               │               │
        ▼               ▼               ▼               ▼
┌───────────────┐ ┌─────────────┐ ┌─────────────┐ ┌──────────────────┐
│ EmailAgent     │ │ email_tools │ │ memory.py   │ │ GmailProvider /   │
│ (email_agent   │ │ (tool impls)│ │ (prefs)     │ │ LocalEmailProvider│
│  .py)          │ │             │ │             │ │ (email_provider.py)│
└───────┬────────┘ └──────┬──────┘ └─────────────┘ └──────────────────┘
        │                 │
        ▼                 ▼
┌────────────────────────────────────┐
│ ProviderRouter (provider_router.py) │
│  fallback chain + per-task routing  │
└───────┬───────────┬───────────┬────┘
        ▼           ▼           ▼
   OpenAIProvider AnthropicProvider GeminiProvider
        │           │           │
        └───────────┴───────────┘
                    │
                    ▼
        External AI provider APIs

                    │
                    ▼
┌─────────────────────────────────────────┐
│ SQLAlchemy models (models.py)             │
│ Email · EmailAnalysis · DraftReply · Task │
│ UserPreference · AgentExecution · AIUsage │
└───────────────┬───────────────────────────┘
                ▼
        SQLite (dev) / PostgreSQL (prod)
```

## 2. Frontend

Plain HTML + CSS + vanilla JavaScript, intentionally free of any frontend framework or build step. `templates/base.html` defines the shared app shell (sidebar nav, topbar, toast container); every interior page extends it with Jinja2 `{% block %}`s. `templates/landing.html` is a standalone marketing page that does not use the app shell.

- `static/css/styles.css` - a small design-token-based system (CSS custom properties for color/spacing) supporting dark and light themes via `[data-theme]` on `<html>`.
- `static/js/api.js` - a ~30-line `fetch` wrapper (`Api.get/post/patch/del`) that normalizes error handling.
- `static/js/ui.js` - theme persistence (`localStorage`), sidebar nav highlighting, toast notifications, and the live AI-provider status badge.
- `static/js/helpers.js` - shared rendering helpers (date formatting, HTML escaping, email card rendering) reused by `dashboard.js` and `inbox.js`.
- One JS file per page (`dashboard.js`, `inbox.js`, `email_detail.js`, `reply.js`, `tasks.js`, `drafts.js`, `settings.js`, `activity.js`, `about.js`) - each talks only to the REST API, never touches the database directly.

## 3. FastAPI Layer (`app.py`)

- Mounts `/static` and renders Jinja2 templates for page routes (`/`, `/dashboard`, `/inbox`, `/email/{id}`, `/reply/{id}`, `/tasks`, `/drafts`, `/settings`, `/activity`, `/about`).
- All data endpoints live under `/api/*` (see `API_DOCUMENTATION.md` for the full reference).
- `request_logging_middleware` logs method, path, status, and duration for every request (never headers/body, to avoid accidentally logging sensitive content).
- A single `@app.exception_handler(Exception)` ensures unhandled errors always return a generic `500` with no stack trace or internal detail to the client, while the full exception is logged server-side.
- `on_startup` calls `init_db()` (create tables) and, when `EMAIL_PROVIDER=local`, seeds the demo inbox exactly once (idempotent - checks row count first).

## 4. Agent (`email_agent.py`) & Planner (`planner.py`)

The `EmailAgent.run()` method is the "PLAN + TOOLS" agent driving `/api/agent/run`. It executes, in order:

1. **Understand request** - the raw natural-language request is passed straight into the planner (no separate NLU step; the planner's system prompt handles intent extraction).
2. **Plan** - `planner.generate_plan()` calls the AI provider router (`task="planning"`) with `prompts.agent_planning_prompt()`, and validates the result against `schemas.AgentPlan`. If AI planning is unavailable (no provider configured, or all providers fail), a **deterministic fallback plan skeleton** is used instead so the agent can still execute using tools alone - this fallback is a fixed workflow shape, not fabricated AI content about the user's emails.
3. **Select emails** - either the caller-provided `email_ids`, or the most recent non-archived emails up to `MAX_EMAILS_PER_RUN`.
4. **Classify** - calls the `classify_email` tool for any email not yet AI-processed.
5. **Analyze** - calls `summarize_email` for every selected email.
6. **Identify urgent / unanswered** - pure SQL filtering over the now-updated `Email` rows (no AI call).
7. **Extract actions / create follow-ups** - calls `extract_actions`, then `create_followup` for any deadlines found.
8. **Draft replies** - calls `generate_reply` for up to 5 unanswered emails requiring a reply (bounded to control cost/time).
9. **Review / return result** - a plain-language summary string is built from the actual counts collected above; the full run is persisted to `AgentExecution` and returned to the caller.

### Safety bounds

`AgentState` tracks `iterations` and `tool_calls`; `_check_limits()` is called before every tool invocation and raises `AgentTimeoutError` / `AgentLimitError` if `AGENT_TIMEOUT_SECONDS`, `MAX_AGENT_ITERATIONS`, or `MAX_TOOL_CALLS` is exceeded. A caught limit/timeout error still writes a `failed` `AgentExecution` record with whatever progress had been made, rather than losing all context.

### Progress transparency without chain-of-thought

`AgentState.progress` only ever receives short, human-readable labels ("Classifying emails", "Tool: generate_reply") - never the model's internal reasoning. This list is what the frontend renders as the step-by-step progress indicator and what gets persisted to `AgentExecution.steps`.

## 5. AI Provider Abstraction (`ai_provider.py` + provider modules)

`AIProvider` is an ABC with one abstract method, `_call()`, that each concrete provider implements using its official SDK:

- `openai_provider.py` - `openai.OpenAI().chat.completions.create(..., response_format={"type": "json_object"})`
- `anthropic_provider.py` - `anthropic.Anthropic().messages.create(...)`, using an assistant-turn prefill of `"{"` to bias Claude toward strict JSON
- `gemini_provider.py` - `google.generativeai.GenerativeModel(..., generation_config={"response_mime_type": "application/json"})`

All three translate SDK-specific exceptions into the shared `ProviderError` hierarchy (`ProviderRateLimitError`, `ProviderTimeoutError`, `ProviderAPIError`, `ProviderNotConfiguredError`) so the router never needs to know which SDK is underneath.

`AIProvider.complete_json()` calls `_call()` and then runs `ai_provider.extract_json()` on the raw text - a defensive parser that strips Markdown code fences and falls back to locating the first `{...}` block, since even JSON-mode models occasionally wrap output in prose.

## 6. Provider Router (`provider_router.py`)

`ProviderRouter.fallback_chain(task)` builds an ordered, de-duplicated provider list from (in priority order): the user's `Settings`-selected preferred provider, the task-specific `TASK_PROVIDER_*` override, then `PRIMARY_AI_PROVIDER` -> `FALLBACK_AI_PROVIDER` -> `SECONDARY_FALLBACK_AI_PROVIDER`.

`run_json_task()` walks that chain, calling each provider's `complete_json()`. On any `ProviderError`, it logs an `AIUsage` row (`success=False`, `error_type`), marks `fallback_used=True` for genuinely-failed (not merely unconfigured) providers, and tries the next entry. The first success is logged (`success=True`) and returned as a uniform `AIResult`. If the chain is exhausted, a single clean error string is returned - the caller never sees provider-specific exception text.

## 7. Email Provider Abstraction (`email_provider.py`)

`EmailProvider` is an ABC with `fetch_messages()` and `send_message()`. The rest of the app (search, classify, draft) always operates on the `Email` table in the database - providers are only responsible for *syncing* messages in and *sending* an approved reply out.

- `LocalEmailProvider` (`local_email_provider.py`) ships 12 fictional demo emails and "sends" by simulating success - nothing leaves the machine. Zero configuration required.
- `GmailProvider` (`gmail_provider.py`) implements the real OAuth2 flow (`google-auth-oauthlib`) and the Gmail API (`google-api-python-client`) for both reading and sending. It is inert (`is_configured() == False`) until `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET` are set and the user completes the consent flow from Settings; the resulting token is cached in a gitignored `token.json` and refreshed automatically.

## 8. Tools (`tools.py` + `email_tools.py`)

`tools.py` declares a provider-agnostic schema for every tool (mirroring the OpenAI/Anthropic function-calling shape) and a `dispatch()` function the agent uses to call them by name. `email_tools.py` contains the actual implementations, each operating on the SQLAlchemy session passed in - no tool talks to an AI provider directly except `classify_email`, `summarize_email`, `generate_reply`, and `extract_actions`, which call `provider_router.run_json_task()`.

`calculate()` deliberately does **not** use Python's `eval()` - it walks a restricted `ast` tree supporting only arithmetic operators, so it cannot execute arbitrary code even if a prompt injection attempted to smuggle one through.

## 9. Database (`database.py` + `models.py`)

SQLAlchemy 2.0 declarative models, SQLite by default (`sqlite:///./data/mailpilot.db`) and PostgreSQL-ready by changing `DATABASE_URL` - no model code changes required. Tables: `emails`, `email_analyses`, `draft_replies`, `tasks`, `user_preferences`, `agent_executions`, `ai_usage`. `AgentExecution` and `AIUsage` intentionally store only high-level, non-sensitive fields (no chain-of-thought, no API keys, no full email bodies beyond what's already in `emails`).

## 10. Memory (`memory.py`)

A minimal key/value preference store layered over `UserPreference`. Defaults (`DEFAULT_PREFERENCES`) are merged with any saved overrides so the Settings page always has sensible values even on a fresh database. `clear_all()` wipes every stored preference on request.

## 11. Human Approval / Safety

- `POST /api/drafts/{id}/send` is the **only** endpoint capable of sending mail, and it hard-fails with `400` unless the request body includes `"confirm": true`. The frontend additionally shows a native `confirm()` dialog before ever calling this endpoint.
- Archiving, marking read/unread, and deleting drafts/tasks are all explicit `PATCH`/`DELETE` calls initiated by a user action in the UI - nothing happens automatically in the background.
- The agent never calls the send endpoint; drafting and sending are fully separate code paths.

## 12. Deployment

- **Local**: `uvicorn app:app --host 127.0.0.1 --port 8000` (or the provided launcher scripts).
- **Docker**: `Dockerfile` installs dependencies and runs `uvicorn app:app --host 0.0.0.0 --port ${PORT:-8000}`.
- **Render**: `render.yaml` blueprint - health check on `/api/health`, secrets entered in the dashboard.
- **Railway**: `railway.json` - Nixpacks build, `$PORT`-aware start command, health check on `/api/health`.

Both cloud targets bind `0.0.0.0` and read `$PORT` from the environment, per platform convention; local development explicitly binds `127.0.0.1` for safety.
