# Publishing the A-Level Maths Dashboard

This repository is pre-configured for both **Streamlit Community Cloud** (fastest & free) and **Render / Google Cloud Run** (always-on + custom domain via `Dockerfile`).

---

## Option A: Streamlit Community Cloud (Free & Fastest — ~5 Minutes)

1. **Push this repository to GitHub**
   Create an empty repository on [github.com/new](https://github.com/new), then run:
   ```powershell
   git remote add origin https://github.com/<your-username>/<your-repo>.git
   git branch -M main
   git push -u origin main
   ```

2. **Create a free PostgreSQL database**
   - Sign up at [Supabase](https://supabase.com) or [Neon](https://neon.tech) and create a free project.
   - Copy the PostgreSQL connection string (`postgresql://...` or `postgres://...`). The app automatically normalizes it for SQLAlchemy + `psycopg2`.

3. **Deploy on Streamlit Community Cloud**
   - Go to [share.streamlit.io](https://share.streamlit.io) → **Create app** → select your GitHub repo and main file `app.py`.
   - Open **Advanced settings → Secrets** and paste the template below with your values:

```toml
# Required for persistent cloud student accounts & progress
DATABASE_URL = "postgresql://USER:PASSWORD@HOST:5432/DBNAME?sslmode=require"

# Optional: enables conversational Gemini AI Tutor (offline SymPy/SciPy solver works even if blank)
GEMINI_API_KEY = ""
GEMINI_MODEL = "gemini-2.5-flash"
TUTOR_DAILY_LIMIT = "40"

# Production security settings
ALLOW_DEMO_LOGIN = "false"
TEACHER_INVITE_CODE = "CHANGE-ME-TEACHER-CODE"

# Set to your live Streamlit app URL after first deploy so email links point here
APP_BASE_URL = "https://your-app-name.streamlit.app"

# Optional: SMTP credentials for sending real sign-up verification emails
SMTP_HOST = ""
SMTP_PORT = "587"
SMTP_USER = ""
SMTP_PASSWORD = ""
SMTP_FROM = ""
```

4. Click **Deploy** — your dashboard will be live at `https://<your-app-name>.streamlit.app`.

---

## Option B: Render or Google Cloud Run (Always-On / Custom Domain)

This repository includes a production-ready `Dockerfile` that automatically binds to `${PORT:-8501}`.

- **Render:** Create a new **Web Service** from your GitHub repo, choose **Docker**, add the same environment variables above, and deploy.
- **Google Cloud Run:** Connect your GitHub repo in Cloud Run (continuous deployment with `Dockerfile`), add the same environment variables above, and allow unauthenticated public access.
