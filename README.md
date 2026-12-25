# MailPilot AI

> **Live demo:** [mailpilot-ai-xsk4.onrender.com](https://mailpilot-ai-xsk4.onrender.com) · **Repository:** [OlehDatsyk/mailpilot-ai](https://github.com/OlehDatsyk/mailpilot-ai)
>
> Hosted on Render's free plan, so the first visit after a quiet spell can take up to a minute while the service wakes up.

**An autonomous AI email agent - not just an email writer.**

MailPilot AI plans, classifies, prioritizes, analyzes, and drafts replies to email using a real multi-step agent workflow backed by three interchangeable AI providers (OpenAI, Anthropic Claude, and Google Gemini) with automatic fallback. It ships with a local demo inbox so it runs immediately with zero credentials, and is architected so a real Gmail account can be connected later via OAuth2.

This is a portfolio project built to demonstrate AI agent engineering: provider abstraction, tool calling, structured output, bounded agent loops, human-in-the-loop safety, and a clean full-stack implementation - not a wrapper around a single chat completion call.

---

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [AI Provider Architecture](#ai-provider-architecture)
- [Agent Architecture](#agent-architecture)
- [Gmail Integration](#gmail-integration)
- [Local Demo Mode](#local-demo-mode)
- [Tool Calling](#tool-calling)
- [Structured Output](#structured-output)
- [Memory](#memory)
- [Security](#security)
- [Installation](#installation)
- [Environment Setup](#environment-setup)
- [Running Locally](#running-locally)
- [Testing](#testing)
- [GitHub](#github)
- [Deploying to Render](#deploying-to-render)
- [Deploying to Railway](#deploying-to-railway)
- [Troubleshooting](#troubleshooting)
- [Future Improvements](#future-improvements)
- [License](#license)

---

## Overview

MailPilot AI is a FastAPI backend with a lightweight vanilla HTML/CSS/JS frontend. It is built around a **provider-agnostic AI layer**, a **tool-using agent**, and a **SQLite/PostgreSQL-ready database**. Every AI operation (classification, summarization, reply drafting, review) produces validated, structured JSON - never freeform, unstructured text.

Nothing is sent, deleted, or modified externally without explicit human confirmation. Draft replies are always drafts until you click **Send** and confirm.

## Features

- Multi-step agentic workflow: understand -> plan -> classify -> analyze -> select tools -> execute tools -> generate -> review -> return result
- Three AI providers (OpenAI, Anthropic, Gemini) with automatic, configurable fallback
- Per-task model routing (e.g. Gemini for classification, Claude for analysis, OpenAI for drafting)
- Real tool calling: `search_emails`, `get_email`, `classify_email`, `summarize_email`, `generate_reply`, `create_followup`, `search_contacts`, `get_current_date`, `calculate`, `save_email_analysis`, `export_report`, `extract_actions`
- Structured output validated with Pydantic for every AI response
- Email classification (category, priority, urgency, sentiment, intent, requires-reply)
- Summarization (short summary, detailed summary, key points, action items, deadlines, questions)
- Smart reply generation with 8 tones, 3 lengths, and custom instructions
- Reply review (grammar, clarity, tone, professionalism, ambiguity, missing info)
- Follow-up task management
- Human-in-the-loop send confirmation - nothing is ever auto-sent
- Local demo inbox (12 realistic fictional emails) - works with zero configuration
- Gmail OAuth2 integration architecture (opt-in, never required)
- Dashboard, Inbox, Email Detail, AI Reply Workspace, Tasks, Drafts, Settings, Activity, About pages
- Dark/light mode with persisted preference
- Export reports as Markdown, HTML, TXT, or JSON
- Agent execution log and AI usage tracking (no API keys or chain-of-thought ever stored)
- Ready for Render and Railway deployment out of the box

## Architecture

See [`ARCHITECTURE.md`](ARCHITECTURE.md) for the full technical breakdown. High level:

```
Frontend (HTML/CSS/vanilla JS)
        │  fetch() -> REST JSON
        ▼
FastAPI app (app.py)
        │
        ├── EmailAgent (email_agent.py) - orchestrates the agent loop
        │      ├── Planner (planner.py) - produces a structured plan
        │      └── Tools (tools.py / email_tools.py) - search, classify, draft, etc.
        │
        ├── ProviderRouter (provider_router.py) - routing + fallback
        │      ├── OpenAIProvider
        │      ├── AnthropicProvider
        │      └── GeminiProvider
        │
        ├── EmailProvider (email_provider.py)
        │      ├── LocalEmailProvider - demo data, zero config
        │      └── GmailProvider - OAuth2, opt-in
        │
        └── SQLAlchemy models (models.py) -> SQLite (dev) / PostgreSQL (prod)
```

## AI Provider Architecture

Every provider implements the same abstract interface (`AIProvider` in `ai_provider.py`):

```
AIProvider
    |
    +-- OpenAIProvider (openai_provider.py)
    +-- AnthropicProvider (anthropic_provider.py)
    +-- GeminiProvider (gemini_provider.py)
```

Adding a fourth provider (Mistral, Groq, DeepSeek, OpenRouter, ...) means writing one new class and registering it in `provider_router.py` - nothing else in the application changes.

### Fallback

`PRIMARY_AI_PROVIDER`, `FALLBACK_AI_PROVIDER`, and `SECONDARY_FALLBACK_AI_PROVIDER` define the default chain. If a provider fails with a retryable error (rate limit, timeout, API error, unavailable model), `ProviderRouter.run_json_task()` automatically tries the next provider in the chain and records a `fallback_used` flag. If every provider fails, the caller receives one clean, user-facing error message - never a raw stack trace or provider error string.

### Per-task routing

Each task type can be pinned to a specific provider via `TASK_PROVIDER_*` environment variables, and the user can additionally set a personal preferred provider in **Settings**, which takes priority over everything else.

## Agent Architecture

See [`ARCHITECTURE.md`](ARCHITECTURE.md) for full details. The agent (`email_agent.py`) maintains explicit state (`AgentState`) across a bounded loop:

```
UNDERSTAND REQUEST -> PLAN -> CLASSIFY -> ANALYZE -> SELECT TOOLS ->
EXECUTE TOOLS -> GENERATE RESPONSE -> REVIEW RESPONSE -> RETURN RESULT
```

Every run is bounded by `MAX_AGENT_ITERATIONS`, `MAX_TOOL_CALLS`, `MAX_EMAILS_PER_RUN`, and `AGENT_TIMEOUT_SECONDS` to prevent runaway loops. Progress is recorded as short, user-safe labels ("Classifying emails", "Tool: generate_reply") - the agent never exposes hidden chain-of-thought.

## Gmail Integration

MailPilot AI runs with **zero credentials** by default via `LocalEmailProvider`. Gmail integration (`gmail_provider.py`) is fully built out and uses OAuth2 (never a password), but is only activated when you explicitly configure it:

1. Set `EMAIL_PROVIDER=gmail` and `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` in `.env`.
2. Go to **Settings -> Gmail Integration** and click **Connect Gmail**.
3. Approve the OAuth2 consent screen. A local `token.json` (gitignored) caches your session token - MailPilot AI never sees or stores your Gmail password.

Full step-by-step instructions are in [`INSTRUCTION.md`](INSTRUCTION.md).

## Local Demo Mode

By default (`EMAIL_PROVIDER=local`), MailPilot AI seeds a small set of realistic **but entirely fictional** demo emails on first startup (work requests, meeting invites, support tickets, invoices, a job application, a newsletter, and more) so every feature - classification, analysis, reply drafting, the agent - can be exercised immediately.

## Tool Calling

The agent has a fixed, auditable toolset (see `GET /api/tools` or the **About** page):
`search_emails`, `get_email`, `classify_email`, `summarize_email`, `generate_reply`, `create_followup`, `search_contacts`, `get_current_date`, `calculate`, `save_email_analysis`, `export_report`, `extract_actions`.

The agent calls these tools rather than pretending to have taken an action - every "the agent did X" claim in a response corresponds to a real tool execution logged in the agent's execution record.

## Structured Output

Every AI response is parsed as JSON and validated against a Pydantic schema (`schemas.py`) - `EmailClassification`, `EmailAnalysisResult`, `ReplyDraft`, `ReplyReview`, `ExtractedActions`, `AgentPlan`. If a model returns malformed JSON, the router treats it as a failure and (where configured) falls back to the next provider rather than silently returning garbage.

## Memory

Lightweight preferences (preferred tone, preferred reply length, preferred AI provider, signature, working hours) are stored in a simple key/value table (`memory.py` / `UserPreference` model). Preferences can be cleared entirely from **Settings**. No sensitive data is stored beyond what you explicitly type into Settings.

## Security

- All secrets loaded from environment variables via `config.py`; nothing hard-coded
- `.env` is git-ignored; only `.env.example` (placeholders) is committed
- API keys are never logged, never returned by any API endpoint, and never sent to the frontend
- Global exception handler returns a generic message to clients; full detail is logged server-side only
- Gmail uses OAuth2 exclusively - no passwords are ever requested or stored
- **Sending an email requires an explicit `confirm: true`** on `POST /api/drafts/{id}/send` - this is the only code path in the entire application that can send mail
- Deleting/archiving/moving actions are all explicit, user-initiated API calls - nothing happens automatically in the background

## Installation

See [`INSTRUCTION.md`](INSTRUCTION.md) for a full beginner-friendly walkthrough. Quick version:

```bash
git clone https://github.com/<your-username>/mailpilot-ai.git
cd mailpilot-ai
python3 -m venv venv
source venv/bin/activate # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env # then add your API keys
uvicorn app:app --host 127.0.0.1 --port 8000 --reload
```

Or simply double-click **`Start App.bat`** (Windows) or run **`Start App (Mac).command`** (macOS) - both handle all of the above automatically.

## Environment Setup

Copy `.env.example` to `.env` and fill in at least one AI provider key:

```
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...
GEMINI_API_KEY=...
```

The app **starts and works without any keys** (local demo inbox, browsing, tasks, drafts UI all function) but AI operations (classify, analyze, draft, review, plan) will return a clean "no provider configured" error until at least one key is set.

## Running Locally

```bash
uvicorn app:app --host 127.0.0.1 --port 8000 --reload
```

Then open **http://127.0.0.1:8000**.

## Testing

```bash
pytest tests/ -v
```

Tests cover provider fallback logic, structured JSON extraction, tool behavior, agent execution (with and without AI keys configured), and core API endpoints.

The 23 tests use fakes for the AI and email providers and need no network access, so they run offline with no API keys or Gmail credentials. GitHub Actions runs them on every push to `main` and every pull request.

## GitHub

```bash
git init
git add .
git commit -m "Initial commit: MailPilot AI"
git branch -M main
git remote add origin https://github.com/<your-username>/mailpilot-ai.git
git push -u origin main
```

`.env`, `venv/`, `__pycache__/`, and the local SQLite database are all excluded via `.gitignore`.

## Deploying to Render

1. Push this repository to GitHub.
2. In Render, choose **New -> Blueprint** and point it at your repo (`render.yaml` is auto-detected), or create a **Web Service** manually with:
   - Build command: `pip install -r requirements.txt`
   - Start command: `uvicorn app:app --host 0.0.0.0 --port $PORT`
3. Add your API keys (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`) under **Environment** in the Render dashboard - never commit them.
4. Deploy. Render's health check hits `/api/health`.

## Deploying to Railway

1. Push this repository to GitHub.
2. In Railway, choose **New Project -> Deploy from GitHub repo**. `railway.json` provides the start command and health check automatically.
3. Add the same environment variables as above in the Railway **Variables** tab.
4. Railway assigns `$PORT` automatically - the app already respects it.

## Troubleshooting

See the **Troubleshooting** section of [`INSTRUCTION.md`](INSTRUCTION.md) for common issues (Python not found, port already in use, missing API keys, provider fallback behavior, Gmail OAuth errors, and more).

## Future Improvements

See [`PROJECT_REVIEW.md`](PROJECT_REVIEW.md) for a full self-review including known limitations and recommended next steps (e.g. native provider function-calling instead of prompted JSON, background job queue for large mailboxes, multi-user auth, PostgreSQL full-text search).

## License

MIT - see [`LICENSE`](LICENSE). Built by Oleh Datsyk.
