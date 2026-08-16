# MailPilot AI - Complete Setup Guide (Beginner Friendly)

This guide assumes no prior experience. Follow it top to bottom the first time.

## 1. Installing Python

MailPilot AI requires **Python 3.10 or newer**.

- **Windows**: Go to https://www.python.org/downloads/ and download the latest Python 3 installer. Run it, and on the very first screen **check the box "Add python.exe to PATH"** before clicking Install. This step is easy to miss and causes most setup problems.
- **macOS**: macOS often ships an old Python 2. Install Python 3 via https://www.python.org/downloads/ (download the macOS installer) or, if you use Homebrew, run `brew install python3` in Terminal.

To verify, open a terminal (Command Prompt/PowerShell on Windows, Terminal on Mac) and run:
```
python --version
```
or on Mac:
```
python3 --version
```
You should see something like `Python 3.11.5`.

## 2. Installing Git

- **Windows**: Download and install from https://git-scm.com/download/win. Accept the default options.
- **macOS**: Run `git --version` in Terminal - macOS will offer to install the Xcode Command Line Tools, which includes Git. Accept the prompt, or install via Homebrew with `brew install git`.

## 3. Installing Visual Studio Code

Download and install from https://code.visualstudio.com/. During Windows setup, it's convenient to check "Add to PATH" and "Open with Code" in the installer options.

## 4. Opening the Project

1. Extract/clone the `mailpilot-ai` project folder somewhere convenient (e.g. `Documents/mailpilot-ai`).
2. Open VS Code.
3. Go to **File -> Open Folder...** and select the `mailpilot-ai` folder.
4. Open a terminal inside VS Code: **Terminal -> New Terminal**. All commands below are run in this terminal, from the project's root folder.

## 5. Creating a Virtual Environment

A virtual environment keeps this project's Python packages separate from everything else on your computer.

```
python -m venv venv
```
On macOS, use `python3` instead of `python` if needed.

This creates a `venv/` folder (already excluded from Git via `.gitignore`).

## 6. Activating the Virtual Environment

**Windows (Command Prompt or PowerShell):**
```
venv\Scripts\activate
```
**macOS/Linux:**
```
source venv/bin/activate
```
You'll know it worked when your terminal prompt shows `(venv)` at the start of the line. You must re-activate this every time you open a new terminal window (the `Start App` scripts do this automatically).

## 7. Installing Requirements

With the virtual environment active:
```
pip install -r requirements.txt
```
This installs FastAPI, SQLAlchemy, the OpenAI/Anthropic/Gemini SDKs, and everything else the project needs. The first run can take 1-3 minutes.

## 8. Creating `.env`

Copy the example environment file:
```
# Windows
copy .env.example .env

# macOS/Linux
cp .env.example .env
```
Open the new `.env` file in VS Code. This is where all configuration and API keys live. **This file is never committed to Git.**

## 9. Adding Your OpenAI API Key

1. Go to https://platform.openai.com/api-keys and sign in (or create an account).
2. Click **Create new secret key**, copy it (it starts with `sk-`).
3. In `.env`, set:
   ```
   OPENAI_API_KEY=sk-your-real-key-here
   ```

## 10. Adding Your Anthropic API Key

1. Go to https://console.anthropic.com/settings/keys and sign in.
2. Create a new API key (starts with `sk-ant-`).
3. In `.env`, set:
   ```
   ANTHROPIC_API_KEY=sk-ant-your-real-key-here
   ```

## 11. Adding Your Gemini API Key

1. Go to https://aistudio.google.com/app/apikey and sign in with a Google account.
2. Click **Create API key**.
3. In `.env`, set:
   ```
   GEMINI_API_KEY=your-real-key-here
   ```

You do **not** need all three - MailPilot AI works with just one configured provider. More providers means more fallback resilience.

## 12. Configuring Provider Routing

In `.env`, these control which provider is tried first, second, and third overall:
```
PRIMARY_AI_PROVIDER=openai
FALLBACK_AI_PROVIDER=anthropic
SECONDARY_FALLBACK_AI_PROVIDER=gemini
```
And these optionally pin specific tasks to specific providers (leave blank to use the primary chain above):
```
TASK_PROVIDER_CLASSIFICATION=gemini
TASK_PROVIDER_ANALYSIS=anthropic
TASK_PROVIDER_REPLY_GENERATION=openai
TASK_PROVIDER_REPLY_REVIEW=anthropic
TASK_PROVIDER_PLANNING=openai
```
You can also set a personal preferred provider later from the **Settings** page in the app itself - it overrides everything above for your session.

## 13. Starting the Application

With the virtual environment active and `.env` configured:
```
uvicorn app:app --host 127.0.0.1 --port 8000 --reload
```
Or just double-click **`Start App.bat`** (Windows) or run **`Start App (Mac).command`** (macOS) - see sections 20/21 for details; these scripts do steps 5-13 automatically every time.

## 14. Opening the Browser

Go to **http://127.0.0.1:8000** in your browser. You should see the MailPilot AI landing page. Click **Launch Dashboard**.

## 15. Using Demo Emails

By default `EMAIL_PROVIDER=local`, so the app seeds 12 fictional demo emails into the local database automatically the first time it starts. Go to **Inbox** to see them. No setup required.

## 16. Testing Email Analysis

1. Open **Inbox**, click any email.
2. Click **🧾 Analyze**. This calls your configured AI provider and shows a structured summary, key points, action items, and deadlines.
3. Click **🏷 Classify** to see category/priority/urgency/intent.

If you see an error like "No AI provider is configured," double-check step 9-11 and make sure you restarted the server after editing `.env`.

## 17. Testing Reply Generation

1. From an email's detail page, click **✎ Draft Reply**.
2. Choose a tone and length, optionally add custom instructions (e.g. "confirm I can attend Friday").
3. Click **✨ Generate Draft**. Try **Improve**, **Shorten**, **Expand**, **More Professional**, and **Friendlier** to see the draft change.
4. Click **🔍 Review** to get AI feedback on the draft before sending.
5. Click **💾 Save Draft** to persist your edits, or **📤 Send...** to (after confirming) actually send it - see section 20/21 about what "send" means before Gmail is connected (it's simulated).

## 18. Testing Provider Fallback

To see the fallback system in action without waiting for a real outage, temporarily set an intentionally invalid key for your primary provider (e.g. `OPENAI_API_KEY=sk-invalid`) while leaving a second provider correctly configured, restart the server, and run **Analyze** or the **Run Agent** button on the Dashboard. Check the **Activity** page - you'll see a failed `AIUsage` entry for the broken provider immediately followed by a successful one for the fallback provider, and the API response will include `"fallback_used": true`.

## 19. Configuring Gmail OAuth2

Gmail is entirely optional. To enable it:

1. Go to https://console.cloud.google.com/ and create (or select) a project.
2. Navigate to **APIs & Services -> Library**, search for "Gmail API", and click **Enable**.
3. Navigate to **APIs & Services -> Credentials -> Create Credentials -> OAuth client ID**.
   - Application type: **Web application**.
   - Authorized redirect URI: `http://127.0.0.1:8000/api/gmail/oauth2callback`
4. Copy the generated **Client ID** and **Client Secret**.
5. In `.env`, set:
   ```
   EMAIL_PROVIDER=gmail
   GOOGLE_CLIENT_ID=your-client-id
   GOOGLE_CLIENT_SECRET=your-client-secret
   GOOGLE_REDIRECT_URI=http://127.0.0.1:8000/api/gmail/oauth2callback
   ```
6. If your Google account is not a published/verified OAuth app owner, add your own email as a **Test User** under **OAuth consent screen** in Google Cloud Console, or the consent screen will refuse to authorize you.

## 20. Running with Gmail

1. Restart the app after saving `.env`.
2. Go to **Settings -> Gmail Integration** and click **Connect Gmail**.
3. Approve the consent screen in the new tab. You'll be redirected back and a `token.json` file will be created in the project folder (this file is git-ignored and never committed).
4. The Inbox will now be able to sync from your real Gmail account instead of the local demo data, and the **Send** button in the AI Reply workspace will send a real email after your confirmation.

To disconnect, delete `token.json` and set `EMAIL_PROVIDER=local` again.

## 21. GitHub Setup

```
git init
git add .
git commit -m "Initial commit: MailPilot AI"
git branch -M main
git remote add origin https://github.com/<your-username>/mailpilot-ai.git
git push -u origin main
```
Double-check `git status` before your first commit - `.env` and `venv/` should **not** appear in the list of files to be committed (they're excluded by `.gitignore`).

## 22. Render Deployment

1. Push your repo to GitHub (see above).
2. Sign in to https://render.com and choose **New -> Blueprint**, pointing at your GitHub repo. Render will detect `render.yaml` automatically.
   - Alternatively, choose **New -> Web Service**, connect the repo, and set Build Command to `pip install -r requirements.txt` and Start Command to `uvicorn app:app --host 0.0.0.0 --port $PORT`.
3. Proceed to section 23 to add environment variables, then click **Deploy**.

## 23. Render Environment Variables

In the Render dashboard, under your service's **Environment** tab, add:
```
OPENAI_API_KEY=...
ANTHROPIC_API_KEY=...
GEMINI_API_KEY=...
```
(`render.yaml` already defines the non-secret configuration like `PRIMARY_AI_PROVIDER`, `MAX_AGENT_ITERATIONS`, etc. - you only need to add the actual secret keys here.) Render's health check is configured to hit `/api/health`.

## 24. Railway Deployment

1. Push your repo to GitHub.
2. Sign in to https://railway.app, choose **New Project -> Deploy from GitHub repo**, and select `mailpilot-ai`. Railway auto-detects `railway.json` (Nixpacks build, correct start command, health check on `/api/health`).

## 25. Railway Environment Variables

In your Railway project's **Variables** tab, add the same keys as Render:
```
OPENAI_API_KEY=...
ANTHROPIC_API_KEY=...
GEMINI_API_KEY=...
PRIMARY_AI_PROVIDER=openai
FALLBACK_AI_PROVIDER=anthropic
SECONDARY_FALLBACK_AI_PROVIDER=gemini
```
Railway sets `$PORT` automatically - you do not need to set it yourself.

## 26. Troubleshooting

**"python is not recognized as an internal or external command" (Windows)**
Python wasn't added to PATH during installation. Reinstall Python and check "Add python.exe to PATH", or search "Environment Variables" in the Start menu and add the Python install folder to PATH manually.

**"Permission denied" running `Start App (Mac).command`**
Run `chmod +x "Start App (Mac).command"` once in Terminal, then double-click it again. macOS may also show a Gatekeeper warning the first time - right-click the file, choose **Open**, and confirm.

**Port 8000 already in use**
Another process is using port 8000. Either stop that process, or start uvicorn on a different port: `uvicorn app:app --host 127.0.0.1 --port 8001`.

**"No AI provider is configured" errors**
Check that `.env` (not `.env.example`) has a real key set for at least one provider, and that you restarted the server after editing it (environment variables are only read on startup).

**Gmail "redirect_uri_mismatch" error**
The redirect URI in Google Cloud Console must exactly match `GOOGLE_REDIRECT_URI` in `.env`, including the trailing path and using `http://127.0.0.1:8000` (not `localhost`) if that's what you configured.

**Database errors after pulling new code**
Delete `data/mailpilot.db` and restart the app - it will recreate all tables and reseed demo data (local mode only; this deletes any locally-stored analyses/drafts/tasks).

**Dependency installation fails**
Make sure your virtual environment is activated (you should see `(venv)` in your prompt) and that you have a working internet connection. Try `pip install --upgrade pip` first, then `pip install -r requirements.txt` again.

**Tests fail with "no such table"**
Make sure you're running `pytest` from the project root (not from inside `tests/`), so `tests/conftest.py` is picked up correctly.
