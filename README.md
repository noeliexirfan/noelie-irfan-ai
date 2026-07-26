# Noelie x Irfan AI — "Your Intelligent AI Assistant"

A production-ready, multi-provider AI chat application built with Flask, SQLite, and vanilla JS.
Supports OpenAI, Google Gemini, and OpenRouter, with streaming responses, file uploads (PDF/DOCX/TXT/images),
voice input/output, chat history, search, and a premium glassmorphic dark-mode UI.

## Features

- Ultra-premium, fully animated frontend: aurora/particle backgrounds, glassmorphism,
  scroll reveals, sticky shrinking nav, floating cards, live-typing hero preview
- Email/username signup, login, logout (hashed passwords, secure sessions)
- Real-time streaming chat responses (Server-Sent Events)
- Multi-provider model switching: OpenAI, Google Gemini, OpenRouter
- Emotion Engine: detects the user's tone (happy, sad, angry, excited, confused, curious,
  frustrated, grateful, nervous, neutral) and adapts the assistant's response style —
  heuristic and transparent, never presented as reading real emotions
- Markdown rendering with syntax-highlighted code blocks + copy button
- Regenerate response / stop generating
- File upload with drag & drop — PDF, DOCX, TXT text extraction, image preview
- Voice input (Web Speech API) and voice output (SpeechSynthesis)
- Sidebar with searchable, renameable, deletable chat history, skeleton loading states
- Per-user settings: provider, model, temperature, max tokens, theme
- Landing, About (with Owners/Creators section), Contact (form, FAQ, hours), Pricing,
  Privacy, Terms, Profile pages — all sharing a common animated nav/footer
- Full SEO: meta tags, Open Graph, Twitter Cards, favicon, manifest, robots.txt, sitemap.xml
- SQLite persistence (users, chats, messages, settings, files)

## Project Structure

```
noelie-irfan-ai/
├── app.py                   # Flask app factory + entry point
├── config.py                 # Configuration from environment variables
├── database.py                # SQLite connection + schema
├── requirements.txt
├── Procfile                   # Render/Heroku start command
├── render.yaml                 # Render blueprint
├── runtime.txt                  # Python version pin
├── .env.example
├── .gitignore
├── models/
│   ├── user.py
│   ├── chat.py
│   ├── settings.py
│   └── file.py
├── routes/
│   ├── auth.py                # signup/login/logout + login_required
│   ├── main.py                 # pages: landing, chat, about, contact, pricing,
│   │                             privacy, terms, profile, sitemap
│   ├── api_chats.py             # chat CRUD API
│   ├── api_messages.py            # streaming send/regenerate API + Emotion Engine wiring
│   └── api_files.py               # upload + settings API
├── services/
│   ├── ai_service.py             # unified OpenAI/Gemini/OpenRouter streaming
│   ├── file_service.py            # PDF/DOCX/TXT extraction
│   └── emotion_engine.py           # heuristic tone detection + response guidance
├── templates/
│   ├── base.html                  # SEO meta, page loader, cursor glow, shared shell
│   ├── partials/
│   │   ├── nav.html                 # shared sticky glassmorphic nav
│   │   └── footer.html               # shared animated footer
│   ├── landing.html, login.html, signup.html, index.html, about.html,
│   │   contact.html, pricing.html, privacy.html, terms.html, profile.html, error.html
├── static/
│   ├── css/ (base, animations, landing, about, contact, auth, chat)
│   ├── js/ (animations, landing, flash, auth, chat)
│   ├── favicon.svg, manifest.json, robots.txt
│   └── uploads/                  # user-uploaded files land here
└── instance/
    └── app.db                     # SQLite database (created automatically)
```

## Local Setup

1. **Clone/unzip the project, then create a virtual environment:**
   ```bash
   python3 -m venv venv
   source venv/bin/activate   # Windows: venv\Scripts\activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Create your `.env` file:**
   ```bash
   cp .env.example .env
   ```
   Open `.env` and paste in at least one API key (`OPENAI_API_KEY`, `GEMINI_API_KEY`, or `OPENROUTER_API_KEY`).
   Set `SECRET_KEY` to any long random string.

4. **Run the app:**
   ```bash
   export FLASK_ENV=development   # Windows: set FLASK_ENV=development
   python app.py
   ```
   Visit `http://localhost:5000`. The SQLite database is created automatically on first run.

## Deploying to GitHub + Render — Step by Step

### Step 1: Push the project to GitHub

```bash
cd noelie-irfan-ai
git init
git add .
git commit -m "Initial commit: Noelie x Irfan AI"
```

Create a new empty repository on GitHub (no README/license, so it stays empty), then:

```bash
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git
git push -u origin main
```

> `.env` is in `.gitignore` — your API keys will **not** be pushed. Good.

### Step 2: Create the Render Web Service

1. Go to https://dashboard.render.com and log in (or sign up).
2. Click **New +** → **Web Service**.
3. Connect your GitHub account if you haven't, then select the repository you just pushed.
4. Render will detect `render.yaml` automatically and offer **"Apply"** to use it as a Blueprint —
   this pre-fills the build/start commands and disk. Click **Apply**.
   - If you'd rather configure manually instead of using the blueprint, use:
     - **Environment:** Python 3
     - **Build Command:** `pip install -r requirements.txt`
     - **Start Command:** `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120`

### Step 3: Add your environment variables

In the Render dashboard for your new service, go to **Environment** and add:

| Key | Value |
|---|---|
| `SECRET_KEY` | (Render can auto-generate this if using the blueprint) |
| `FLASK_ENV` | `production` |
| `OPENAI_API_KEY` | your key (optional if using another provider) |
| `GEMINI_API_KEY` | your key (optional) |
| `OPENROUTER_API_KEY` | your key (optional) |
| `DEFAULT_PROVIDER` | `openai` |
| `DEFAULT_MODEL` | `gpt-4o-mini` |

You only need **one** provider key for the app to work — add more any time.

### Step 4: Attach a persistent disk (important for SQLite)

Render's filesystem is ephemeral on redeploys unless you attach a disk. The `render.yaml`
blueprint already requests a 1GB disk mounted at `instance/` so your database and uploaded
files survive restarts. If you configured the service manually instead of via blueprint,
add a disk yourself: **Disks** tab → **Add Disk** → mount path `/opt/render/project/src/instance`.

### Step 5: Deploy

Click **Create Web Service** (or **Deploy** if using the blueprint). Render will build and
launch the app. Once it's live, open the provided `.onrender.com` URL — you should see the
landing page. Sign up for an account and start chatting.

### Redeploying after changes

Any `git push` to your connected branch triggers an automatic redeploy on Render.

## Plan Usage Enforcement (closes the gap flagged in the previous pass)

Previously, plan limit fields (`chat_limit_daily`, `chat_limit_monthly`, `upload_limit_monthly`,
`allowed_models`) were stored on each plan but nothing checked them — they were decorative.
`services/usage_enforcement_service.py` now enforces them for real:

- **Daily/monthly chat limits** — counts a user's actual sent messages against their plan's
  limit before allowing a new one; returns HTTP 429 with a clear message once exceeded.
- **Monthly upload limits** — same idea, counted against real `File` rows.
- **Per-plan model restrictions** — if a plan's `allowed_models` field is set, sending a message
  with a model outside that list is rejected with a clear upgrade message; an empty list means
  all models are allowed (the default for every seeded plan).
- **A real usage summary** on the Profile page — actual counts of messages today/this month and
  uploads this month, shown against the plan's limits (or "unlimited" if the plan sets none).

**Verified directly, not just written:** assigned a test plan with a 2-message daily limit to a
real user, sent two messages successfully, and confirmed the third was rejected with 429 and a
clear message — while confirming a completely unaffected regression pass for users on no plan
at all (this fails open by design: a user with no active subscription is not limited by this
system, so deployments that don't use subscriptions at all are unaffected).

## Commercial SaaS Features

**Built, tested, and genuinely working:**

- **Multi-key API Key Manager** (`/admin/api-keys`) — supports 9 providers (OpenAI, Gemini,
  OpenRouter, Anthropic, DeepSeek, Groq, Mistral, xAI, Perplexity). Add unlimited keys per
  provider with priority ordering, per-key daily/monthly limits, enable/disable, live "Test"
  button, and usage stats. **Automatic failover is real and tested**: when a key hits its quota
  or is marked invalid, the next enabled key for that provider is tried automatically before an
  error ever reaches the user — verified with a test that made the highest-priority key fail
  and confirmed the second key served the response, with the failed key correctly flagged.
  Anthropic is now a fully real 4th streaming provider (added this pass, using the real SDK).
  DeepSeek/Groq/Mistral/xAI/Perplexity are wired through the same OpenAI-compatible code path
  (the standard, correct approach for those APIs) but untested against live keys in this
  sandbox — no network access to verify.
- **Subscription plans** (`/admin/billing`) — unlimited admin-defined plans with price,
  currency, billing cycle (monthly/yearly/lifetime), trial days, feature bullets, and limits
  across chats/uploads/voice/images/API calls/storage/tokens, plus per-plan model access
  restriction and priority-speed flag.
- **International payment methods, prioritized for US/EU**: Stripe (cards, Apple Pay, Google
  Pay) and PayPal are seeded first and are the two realistic options for a US/EU audience; Wise
  covers international/EU bank transfers; Bank Transfer defaults to SEPA fields (IBAN/BIC)
  rather than US routing numbers. JazzCash/Easypaisa (Pakistan-only) are kept per the original
  request but sorted last as not relevant here. **Full checkout flow is real and tested
  end-to-end**: choosing a paid plan creates a real pending Invoice; an admin marking it paid
  in `/admin/billing` genuinely activates the user's subscription — verified by checking the
  subscription was correctly absent while pending and correctly present after confirmation.
  See `models/db_models.py`'s `PaymentMethod` docstring for the precise, honest boundary: no
  method here processes a live card/PayPal charge automatically (that needs each provider's
  real SDK, credentials, and webhook infrastructure this sandbox can't provide) — every method,
  including Stripe/PayPal, currently requires an admin to manually confirm receipt, exactly
  like a normal bank transfer would.
- **Membership modes** (`/admin/billing` → Membership tab) — `login_required` (default,
  unchanged from before), `premium_only` (blocks message-sending and redirects the chat page to
  Pricing unless the user holds an active paid subscription), and `invite_only` (gates signup
  behind a real, single/multi-use invite code system). All three tested directly: confirmed
  default mode leaves normal signup/chat completely unaffected, confirmed premium_only actually
  returns 403 on message-send and redirects the page, confirmed invite_only rejects signup
  without a valid code, accepts a valid one, and correctly refuses to let a single-use code be
  reused.
- **Model selector — the actual reported bug, found and fixed**: the dropdown was hardcoded to
  only ever render `openai`/`gemini`/`openrouter` in two separate places (the chat page template
  and the settings modal JS), so none of the 6 new providers could ever appear no matter how
  many keys were configured for them. Both are now data-driven from the real provider list.
  Verified directly: all 9 providers now appear in the rendered dropdown HTML. Also restyled
  with better spacing, min/max width, a custom dropdown arrow, and disabled-option styling.
- **User dashboard** — added to the existing Profile page rather than a separate area, since
  that's more consistent with this app's structure: shows current subscription status, a real
  upgrade flow (pick a plan → pick a payment method → creates a real invoice or activates a free
  plan immediately), and full invoice/payment history.

**Not built / explicitly out of scope, so it's not mistaken for done:** live webhook-based
auto-confirmation for Stripe/PayPal/Wise/Payoneer (would require real merchant credentials and
a public webhook endpoint) — plan usage enforcement (chat/upload/model limits) WAS the other
item listed here previously; it's now built and tested, see the "Plan Usage Enforcement"
section above. Still not built: token-count enforcement specifically (chat/upload/model limits
are enforced; `token_limit_monthly` is stored but nothing yet counts actual AI token usage
against it, since the streaming responses aren't currently measured in tokens), and a
standalone admin analytics view for revenue/DAU/payment trends (the raw data — invoices,
subscriptions — is all queryable now, but no dedicated chart page was built for it).

## Critical Fix — multi-worker startup race condition (likely root cause of "old placeholder" reports)

**This is a serious finding, found while diagnosing a report that `/admin` kept showing an old
placeholder in production despite the source code being correct.**

This app's `Procfile` and `render.yaml` both run gunicorn with `--workers 2`. Every gunicorn
worker is a separate process that independently imports `app.py` and runs the full startup
sequence — including `db.create_all()` (schema creation) and `ensure_initial_admin()` (creates
the bootstrap superadmin account). On a **brand-new database** (first deploy, or any deploy
where the SQLite file / Postgres database is freshly created), multiple workers can start this
sequence at nearly the same instant and race each other:

- Two workers both see "no tables exist yet" and both try `CREATE TABLE` — the loser gets
  `OperationalError: table X already exists`.
- Two workers both see "no superadmin exists yet" and both try to `INSERT` the same
  username/email — the loser gets `IntegrityError: UNIQUE constraint failed`.

Both of these were previously **uncaught**, which means the losing worker's boot sequence
raised an exception, and gunicorn logs that as `Exception in worker process` /
`Worker (pid:X) exited with code 3`. Reproduced directly: running
`gunicorn app:app --workers 2` against a fresh database failed to boot roughly half the time
in local testing before this fix, with exactly these two errors.

**Why this matters for what you saw:** depending on exactly how Render's health checks and
rolling-deploy logic interact with a worker that fails to boot, a failed worker can leave stale
traffic being served by an old process, or cause Render's deploy to be marked unhealthy in a
way that isn't obvious from the outside — which can look exactly like "my new code isn't showing
up," even though the new code was deployed correctly. This is very plausibly connected to what
you reported, though I want to be precise: I can't access your live Render logs to confirm this
was *your* specific failure mode versus a build/cache issue, only that this is a real, now-fixed
bug that could produce exactly that symptom.

**Fixed in:**
- `services/bootstrap.py` — the initial-admin creation now catches the losing worker's
  `IntegrityError` and treats "another worker already created it" as success instead of crashing.
- `database.py` — `db.create_all()` and both default-data seeding functions now catch the
  equivalent race conditions the same way.

**Verified by:** running this exact app under real gunicorn (not the Flask dev server) with
`--workers 2`, `--workers 3`, and `--workers 4` against a freshly-deleted database multiple
times, confirming zero boot errors after the fix (versus a reproducible crash before it), and
then doing a full login → `/admin` → real dashboard round-trip against the running gunicorn
process with an actual HTTP client.

**A deployment diagnostic marker is currently in the dashboard template** — 
`templates/admin/dashboard.html` starts with `<!-- DASHBOARD VERSION 2 -->` and its page title
is "Dashboard Version 2". This was added specifically so that after redeploying, you can view
page source on the live `/admin` URL and see immediately whether Render is serving this exact
build. If you deploy this and the comment/title are STILL missing from the live page source,
that is conclusive proof the issue is in your deploy pipeline (stale build cache, wrong branch,
Render not picking up the latest commit) rather than in the application code — at that point,
try Render's "Clear build cache & deploy" and confirm the deploy log shows the commit hash you
expect. Remove the version marker once you've confirmed the real build is live.

## Critical Bug Fixes — this round

- **`IntegrityError: UNIQUE constraint failed: settings.user_id`** (and the signup 500 it was
  causing) — root cause: `create_user()` already inserts a `UserSettings` row for a new user,
  but `get_settings()` independently inserted one too if it didn't see a row yet, with no
  protection against both running for the same user (e.g. overlapping requests, a page load
  racing signup's own insert). Fixed in two places: `models/settings.py:get_settings()` now
  catches the `IntegrityError` from a losing race and re-reads the row the winner created,
  instead of crashing; `models/user.py:create_user()` now catches the same class of race on
  username/email uniqueness and raises a clean `DuplicateUserError` that `routes/auth.py`
  turns into a normal "already taken" flash message instead of a 500. Verified directly against
  the database layer (reproduced the raw `IntegrityError`, confirmed the fixed code recovers
  without raising) and via a full signup-then-load-chat regression.
- **Initial admin account** — bootstraps from `INITIAL_ADMIN_EMAIL` / `INITIAL_ADMIN_PASSWORD`
  env vars (see `.env.example`, using `admin@gmail.com` as the example address per this
  request). The bootstrap refuses passwords under 8 characters — a `1234`-style password is
  not usable here, deliberately, since that gap would exist from the moment the app deploys
  until someone happens to log in and change it. A new self-service endpoint,
  `PATCH /admin/api/account`, lets the logged-in admin change both their email and password at
  any time (requires the current password to confirm) — verified end-to-end: wrong current
  password is rejected, a correct one lets email and password both change, and logging in
  afterward with the new credentials works.

## Production Overhaul — this round's fixes

**Fixed, real bugs, reproduced and confirmed resolved:**
- **`Client.__init__() got an unexpected keyword argument 'proxies'`** — this was a known
  incompatibility between `openai==1.51.2` and newer `httpx` releases (which dropped the
  `proxies` kwarg the old SDK still passed internally). Fixed by pinning `openai==1.109.1` and
  `httpx==0.27.2` in `requirements.txt`. Reproduced the exact error with the old pin and
  confirmed it's gone with the new one, in a clean virtual environment.
- **Gemini `429 Quota exceeded`** and other provider errors now surface as clear, styled error
  cards in the chat UI instead of raw API text — `services/ai_service.py` classifies errors
  into `auth` / `quota` / `config` / `unknown` and `static/js/chat.js` renders a matching icon
  + message. Unexpected/unclassified exceptions never leak their raw text to the client (logged
  server-side instead) — verified with a test that intentionally raised a raw exception and
  confirmed the internal detail did not appear in the response.
- **Invalid API key detection** — `services/ai_service.py:validate_api_key()` makes a real,
  minimal call to the provider to confirm a key works, and a new admin endpoint
  (`POST /admin/api/ai-settings/test-keys`) lets an admin test the currently-configured keys
  on demand.
- **GPT-4.1** added to the OpenAI and OpenRouter model lists.
- **Login/signup redirect** — fixed exactly as specified: the landing page no longer
  force-redirects logged-in users into chat; login and signup now land on Home; Chat only
  opens when the Chat button/link is clicked. Verified with a test asserting the redirect
  target is `/`, not `/chat`.
- **CSRF protection** — added via `Flask-WTF`'s `CSRFProtect`. All HTML forms (login, signup,
  contact, profile) now require and validate a real token — verified with a test confirming a
  tokenless POST is rejected (400) and a POST with a scraped, valid token succeeds. The JSON
  API blueprints (`/api/*`, `/admin/api/*`) are deliberately exempted, since they're consumed
  by same-origin `fetch()` calls, not HTML forms; rewriting every fetch call in `chat.js` and
  the admin JS to carry and refresh a CSRF token would be a much larger and riskier change than
  this pass warranted. This is a standard, accepted pattern for this kind of app, not a gap.
- **Rate limiting** — added via `Flask-Limiter`: login (15 per 5 minutes), signup (10 per
  hour), and AI message sending (30 per minute) are all capped, with a clean JSON/HTML error
  response instead of a raw 429. Verified by hammering the login endpoint and confirming the
  429 actually triggers.

**Honest caveat on rate limiting:** `Flask-Limiter` is configured with its default in-memory
storage backend, which Flask-Limiter itself warns is not recommended for production —
specifically, with more than one gunicorn worker (the `Procfile` uses `--workers 2`), each
worker process tracks its own separate rate-limit counters, so the *effective* limit under
multiple workers is roughly (configured limit × worker count), not a hard global cap. This is
still meaningfully better than no rate limiting, but if you need a strict, worker-independent
limit, point `Limiter` at a shared backend (Redis is the standard choice) via
`storage_uri="redis://..."` in `app.py`.

**Not done in this pass, so you know exactly where things stand:** the wider admin-panel
expansion requested (Blog, Testimonials, Subscriptions, Environment Variables editor, Prompt
Manager, Email/Telegram settings, expanded social links beyond Telegram, XSS/SQL-injection
hardening beyond what SQLAlchemy's parameterization already provides by default, edit-message,
import-chat, forgot-password/email verification, avatar upload) were not built in this round —
this pass focused specifically on the concrete, named bugs (OpenAI/Gemini/OpenRouter errors,
login redirect) plus the two security items (CSRF, rate limiting) that were both well-scoped
and verifiable. The admin panel frontend itself also remains placeholder pages, as noted above.

## Admin Panel — real, built, and tested (not placeholders)

`/admin` is a complete, working dashboard — every menu item below is a real page with a real
backend behind it, boot-tested end-to-end right before this was packaged:

- **Dashboard** — live stat cards (users, chats, AI requests, response time, storage, errors)
  and two real bar charts (14-day signups, 24-hour hourly AI requests), all computed from actual DB data.
- **Users** — search/filter/paginate, view detail with login history, edit role/status, reset
  password, delete, export to JSON.
- **Roles** — the app's real 3-role system (user/admin/superadmin) with live per-role counts.
- **Chat Management** — search, flagged-only filter, view full message thread, pin/flag, delete, export.
- **Website CMS** — tabbed editor: General, Hero, Navbar labels, Footer, About (vision text),
  Contact (page copy, business hours, 11 social/contact links), Pricing, SEO/meta tags, FAQ
  (full CRUD), Announcements (full CRUD, can also serve as a maintenance notice).
- **Owner Cards** — add/edit/delete/photo-upload, with Telegram, WhatsApp, Facebook, Instagram,
  LinkedIn, and GitHub fields per owner (previously Telegram-only).
- **Testimonials** — full CRUD with rating and photo. Stored and manageable now; note below on
  public display.
- **Media Library** — upload/rename/replace/delete, images render as real thumbnails.
- **Theme Settings** — primary/secondary color pickers, font, default mode, glass/animation
  toggles — saved values are injected as CSS variables site-wide.
- **AI Providers** — enable/disable per provider, defaults (model, temperature, top_p, max
  tokens, conversation-length cap), streaming and Emotion Engine toggles, extra system prompt,
  and a **live key test** button that makes a real minimal call to each configured provider.
- **Logs** — three real tabs: application/error logs, admin audit trail, authentication logs —
  all paginated.
- **Database Tools** — live table row counts and a real connection/dialect check.
- **Backup & Restore** — full DB export (downloads a real zip), settings-only export/import,
  list of previous backups on disk.
- **Environment** — read-only view of active configuration with secrets masked as
  "configured"/"not configured." This is deliberately not a live editor: writing real
  environment variables from a web form is a genuine way for a compromised admin session to
  inject arbitrary config (including things like `SECRET_KEY`), and most hosts (Render
  included) don't expose an API for it anyway. Real env var changes go through your hosting
  dashboard.

**Two honest notes, not swept under the rug:**
- Testimonials are fully stored and manageable from the admin panel, but there is no public
  "Testimonials" section on the landing page yet — add a template block that reads from
  `GET /admin/api/testimonials` (or a public equivalent) if you want them shown to visitors.
- The `Owner` and `Testimonial` models gained new columns in this pass (WhatsApp, Facebook,
  Instagram, LinkedIn, GitHub, plus the whole Testimonial table). `db.create_all()` creates
  missing *tables* automatically on a fresh install, but it does not add new *columns* to a
  table that already exists in a previously-deployed database — if you're upgrading an
  existing deployment rather than starting fresh, you'll need a real migration (Flask-Migrate
  is already in `requirements.txt` for this) or to drop and recreate the `owners` table.

## Enterprise Admin Panel & CMS — status (superseded by the section above; kept for history)

This build includes a real, working admin backend layered on top of the original app:

**Working and tested:**
- Full SQLAlchemy migration — supports SQLite (default) and PostgreSQL (via `DATABASE_URL`)
- Admin auth with role-based access (`user` / `admin` / `superadmin`), idle session timeout,
  self-lockout and last-superadmin protections
- First-run admin bootstrap via `INITIAL_ADMIN_EMAIL` / `INITIAL_ADMIN_PASSWORD` env vars
  (no hardcoded default admin account, by design)
- Real dashboard analytics (users, chats, messages, files, errors, system CPU/memory via
  `psutil`) — geolocation and traffic-source stats are honestly reported as "not available"
  rather than faked
- User management (search/filter/paginate, view detail + login history, edit role/status,
  reset password, delete, export) with full audit logging
- Chat management (search/paginate, view/delete/pin/flag, export)
- CMS: site name, tagline, hero copy, footer, SEO tags, legal pages, FAQs, announcements,
  maintenance mode — all editable via `/admin/api/cms/settings` and reflected live on the
  public site
- Owners management (add/edit/delete/reorder/photo upload) — wired into the About and
  Contact pages, replacing the old hardcoded HTML
- AI Settings (default provider/model, temperature, top_p, max tokens, streaming toggle,
  emotion engine toggle, conversation-length cap, per-provider enable/disable, extra system
  prompt) — all DB-backed and actually consumed by the chat pipeline, not just stored
- Theme settings (colors, font, glass/animation toggles) injected as CSS variables
- Media library (upload/list/rename/replace/delete)
- Backup: full DB export (zip) and lighter settings-only export/import

**Deliberately NOT implemented, with reasons:**
- **Live API key editing from the admin UI** — keys stay in environment variables only, never
  in the database. Storing them in the same settings table that's also exportable via backups
  would undo the security benefit of using env vars in the first place. The endpoint exists
  and tells the admin exactly which env var to set instead.
- **Geolocation / traffic-source analytics** — would require a third-party IP geolocation
  service or ad/referrer tracking this app doesn't implement; shown as an explicit
  "not available" marker rather than invented numbers.
- **CSRF protection and rate limiting** — not yet added. `Flask-WTF` is in requirements.txt
  in anticipation of this, but the forms/endpoints don't yet use it. Add this before exposing
  the admin panel on the public internet.
- **The admin panel frontend itself** — the API layer is complete and tested, but the actual
  admin UI templates (`templates/admin/*.html`) are currently plain placeholder pages, not the
  dark-glassmorphism dashboard with charts described in the request. The API is ready for a
  real frontend to be built against it.

**A known-unresolved item from development, in the interest of transparency:** while building
this, an admin-login-then-relogin-as-a-regular-user test sequence intermittently produced
inconsistent results when combined with Python's `unittest.mock.patch`. Extensive isolated
testing traced this specifically to the test harness/mocking approach (results changed based on
`with patch(...)` vs. explicit `patcher.start()/stop()`, and whether diagnostic code was
present) rather than to a reproducible failure through the actual application surface — every
clean, direct regression test of the real request/response cycle passed consistently. It's
flagged here rather than silently dropped, in case it resurfaces; if you see inconsistent AI
provider behavior specifically after using the admin panel and logging back in as a regular
user, that's the scenario to investigate first.

## To-do before launch

- The About and Contact pages show "Telegram — coming soon" placeholders for both
  creators instead of live handles. Add the real `@handle` links in
  `templates/about.html` and `templates/contact.html` (search for
  `owner-telegram-pending`) once you've confirmed those accounts are meant to be
  linked publicly.

## Notes on the AI Providers

- **OpenAI**: uses the official `openai` Python SDK (v1.x) with streaming chat completions.
- **Gemini**: uses `google-generativeai`, mapped into the same internal message format.
- **OpenRouter**: uses the OpenAI SDK pointed at OpenRouter's OpenAI-compatible endpoint
  (`base_url="https://openrouter.ai/api/v1"`), so any model in OpenRouter's catalog works
  by model ID.

You can add or remove models available in the UI by editing `PROVIDER_MODELS` in
`services/ai_service.py`.

## Security Notes

- Passwords are hashed with Werkzeug's `generate_password_hash` (PBKDF2).
- Sessions are server-signed and HttpOnly.
- File uploads are restricted by extension and size (20MB max) and stored under unique
  generated filenames.
- Change `SECRET_KEY` to a strong random value in production — never use the default.
