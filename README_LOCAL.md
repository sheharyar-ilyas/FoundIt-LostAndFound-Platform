# FindIt — Lost and Found Platform

**University Software Engineering project | SRS implementation**

FindIt is a responsive campus lost-and-found web app built with **HTML, CSS, JavaScript, Python/Flask and MySQL**, as specified in the supplied *FindIt — Lost and Found Platform* SRS. It supports student account verification, reporting items, discovery, deterministic matching, ownership claims, admin decisions, status history, in-app notifications, and private messages.

> **Important:** This is a source-code project, not a hosted service. You must install the dependencies, configure and start MySQL, and set up student-email verification to use it. Full live-browser/MySQL testing should be done on your machine. The `.env.example` student-email domain is a **placeholder**, not a confirmed UET address.

## 1. Project structure

```text
FindIt/
├── app/
│   ├── __init__.py           # Flask app factory, CSRF, headers, CLI commands
│   ├── config.py             # Environment configuration
│   ├── extensions.py         # SQLAlchemy and Flask-Login
│   ├── models.py             # 8 database entities
│   ├── auth.py               # Registration, email verification, login/logout
│   ├── reports.py            # Reports, search, filters, matches, moderation flags
│   ├── matching.py           # Defined matching rules
│   ├── claims.py             # Claim submission, history and private evidence
│   ├── admin.py              # Approve/reject claims; moderate flagged reports
│   ├── messages.py           # Claimant-finder private conversations
│   ├── notifications.py      # In-app notifications
│   ├── services.py           # Status history and notifications
│   ├── uploads.py            # Validated image uploads
│   ├── security.py           # CSRF, permissions, input validation
│   ├── mailer.py             # Email delivery (console development / SMTP)
│   ├── templates/            # Jinja HTML screens
│   └── static/               # Responsive CSS, vanilla JavaScript, SVG assets
├── sql/create_database.sql   # database + user
├── sql/schema.sql            # optional: all tables as plain SQL
├── tests/                    # Automated Flask tests (SQLite test database)
├── .env.example
├── requirements.txt
├── requirements-dev.txt
└── run.py
```

## 2. Setup on Windows (VS Code + MySQL Workbench)

1. Install Python 3.11+ (3.13 is supported by the selected dependency ranges), MySQL Server 8+, and optional MySQL Workbench.
2. Open the `FindIt` folder in VS Code and open a terminal.
3. Create a virtual environment, activate it, and install dependencies:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

   For Windows Command Prompt use `.venv\Scripts\activate.bat` instead. If PowerShell denies activation, use `.venv\Scripts\python.exe -m pip install -r requirements.txt` and prefix the following Python/Flask commands with `.venv\Scripts\python.exe -m flask` instead.

4. Open MySQL Workbench as a MySQL administrator, open `sql/create_database.sql`, **replace every instance** of `replace_this_password` with your chosen strong database password, and execute the SQL.
5. Copy `.env.example` to `.env`:

   ```powershell
   Copy-Item .env.example .env
   ```

6. Edit `.env`: replace `SECRET_KEY` with a secure random value, set the matching database password in `DATABASE_URL`, and update `ALLOWED_STUDENT_EMAIL_DOMAINS` to the university's **actual student-email domain** (it is **not specified in the SRS**). Generate a random secret:

   ```powershell
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```

   If a database password contains characters like `@`, `#`, `:` or `/`, URL-encode them in `DATABASE_URL`. `FLASK_DEBUG=true` and `MAIL_MODE=console` are intended for **local development only**.

7. Initialize the database and create an administrator:

   ```powershell
   python -m flask --app run.py init-db
   python -m flask --app run.py create-admin
   python -m flask --app run.py seed-demo   # optional demo students and items
   ```

   Enter the administrator's name, email, and password (8+ characters). The administrator is created using the **trusted terminal only**, not via public signup.

8. Start the app:

   ```powershell
   python -m flask --app run.py run
   ```

   Open **http://127.0.0.1:5000**. You can now register users with the configured student email domain. In development, the verification link is printed in the Flask terminal; copy and open that link to verify an account.

### Setup on macOS/Linux

Use `python3 -m venv .venv`, `source .venv/bin/activate`, `cp .env.example .env`, then follow steps 4–8 using `python -m flask ...`.

### Using real emails

For real verification, change to `MAIL_MODE=smtp` and set `MAIL_FROM`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, and `SMTP_USE_TLS` in `.env`. Verification tokens are random, hashed in the database, expire after 24 hours and cannot be reused. **Do not leave MAIL_MODE=console enabled on a production server.**

## 3. How to use the platform

1. **Register:** choose a student email matching the accepted domain, then follow the verification link.
2. **Report:** open **New report**, choose Lost or Found, enter the item name, category, description, location and date, and optionally upload a photo.
3. **Discover:** use **Explore items** to filter by type, keyword, category, campus location and date range; open any listing to see matching items.
4. **Claim:** open an active **Found** report posted by someone else and choose **This is my item**; explain ownership and optionally attach private image evidence.
5. **Communicate:** use the claim's **Private messages** link to contact the finder; no other user (including admins) can read the conversation.
6. **Review:** log in as the administrator, open **Admin**, examine pending claims/evidence, then **Approve** or **Reject**. Approval marks the item **Returned**, rejects other pending claims for that item and notifies everyone involved.
7. **Track:** use **My reports**, **Claims**, and **Inbox**. Owners may close/reopen reports without active claims; an administrator can moderate suspicious reports submitted through **Report a suspicious listing**.

## 4. SRS requirements traceability

| SRS ID | Implemented behavior | Key files |
|---|---|---|
| FR-01 | Register, student email domain check, verification link, login/logout | `auth.py`, `models.py`, `mailer.py` |
| FR-02 | Authenticated lost-item reports | `reports.py` |
| FR-03 | Authenticated found-item reports | `reports.py` |
| FR-04 | Required fields, date/category checks, image validation | `reports.py`, `uploads.py` |
| FR-05 | Search by keyword, type, category, dates, location | `reports.py`, `reports/browse.html` |
| FR-06 | Defined lost/found matching rules and ranked suggestions | `matching.py`, `reports/detail.html` |
| FR-07 | Ownership claim for active found items, private evidence | `claims.py` |
| FR-08 | Administrator review; approval/rejection with optional notes | `admin.py` |
| FR-09 | Open/claimed/returned/closed states and history | `services.py`, `models.py` |
| FR-10 | View/edit/close/reopen owned reports | `reports.py` |
| FR-11 | In-app claim, decision, private message, moderation notifications | `notifications.py`, `services.py` |
| FR-12 | Private claimant–finder messaging, access control | `messages.py` |

**NFR implementation notes:** the UI is responsive; SQL columns used for common filters are indexed; passwords are scrypt-hashed; database data persists in MySQL; application modules are separated; authorization, CSRF, HTML escaping and upload re-encoding are implemented. Production-level throughput, uptime, load testing, database backups, SSL/TLS termination, automated rate limiting and horizontal scaling require further deployment work and are not claimed as verified here.

## 5. Matching rules

For a lost report and a found report, the system requires the **same category**, then calculates:

- Category matches: **40 points**.
- Item-title token similarity: up to **35 points**, using Jaccard overlap of meaningful words.
- Location token similarity: up to **15 points**.
- Item dates differ by no more than 7 days: **10 points**; by no more than 30 days: **5 points**; otherwise 0.

Items with at least **55 points** appear as potential matches, ranked by score and recency. Matching scores are heuristic rankings, **not verified ownership or statistical probabilities**. The item owner and administrator still need to verify claims.

## 6. Security & data model

- Models: `User`, `VerificationToken`, `Report`, `Claim`, `StatusHistory`, `Notification`, `Message`, and `ReportFlag`.
- Photos in public item reports are viewable publicly; ownership evidence is kept in a **separate private folder** and only served to claimant, finder or administrator.
- Message threads are only available to the claimant and finder (not admins). Rejected claims cannot receive new messages.
- POST forms have CSRF tokens. Sensitive ownership routes require verified login. HTML text is Jinja-escaped. Images are checked and re-encoded to WEBP using randomized filenames, stripping EXIF metadata.
- Role separation: ordinary users cannot open the admin dashboard or moderate reports; normal users cannot modify other people's reports, view other people's claims/evidence, or read other conversations.
- **Deployment:** use HTTPS, a production WSGI server, strict server hostname validation, secure cookies (`COOKIE_SECURE=true`), real SMTP, authentication rate limiting, backups and environment secrets before launching the public service. Keep `FLASK_DEBUG=false` in production.
- **Privacy:** a reported item's optional photo is public and could contain personal information; warn users not to upload identification details or proof of ownership as public item photos.

## 7. Testing

Install test dependencies:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

The automated tests use an **isolated SQLite in-memory database** for convenience and verify key application flows (registration, domain enforcement, verification, reporting, claims, permissions, approval, notification, private evidence, CSRF and moderation). The application itself remains configured for **MySQL**. Before submission, run the same workflows manually against MySQL 8 and verify the responsive site in a browser.

## 8. Before course submission

- Verify the actual student email domain with your instructor or university IT service and update `.env`.
- Run a live test with a student account, a finder account and an administrator account.
- For your project demo, local terminal verification (`MAIL_MODE=console`) can be used **only in development**, but use SMTP for actual email delivery.
- Do not submit `.env`, database passwords, claims/evidence, or users' personal data in a public GitHub repository.
- Run `git init`, commit project source files, and push to your own GitHub repo if required. The project is **not** automatically uploaded or deployed.

## 9. Known boundaries

- The SRS does not name an institution-specific email domain, SMTP service, or hosting platform. These are configurable rather than guessed.
- Matching is heuristic; it does not automatically confirm an owner.
- Notifications are stored in the application, not sent as push notifications.
- `init-db` creates tables; for schema changes after deployment, add versioned SQLAlchemy/Alembic migrations.
- A publicly deployed production service additionally needs operational hardening, monitoring and a real MySQL integration run.
