# Splitly — Group Expense Sharing System

Splitly is a Django-based expense-sharing application designed to help friends, students, and roommates organize shared expenses.

**Deployment:** [Splitly on Render](https://splitly-4alb.onrender.com/login/). The site root currently displays the custom 404 page.

## Project Development 2 — Core Feature

The implemented core feature is **Group Expense Tracking and Equal Splitting**.

### Features

- Account registration, login, and logout
- Admin and Member dashboards
- User profile viewing and editing
- Create, view, edit, and delete expense groups
- Add existing Splitly users to expense groups
- Record shared expenses and select who paid
- Split expenses equally among group members
- View each member's calculated share
- Edit and delete expenses created by the logged-in user
- Validate expense amounts and group information
- Restrict access based on group membership and ownership
- Store records in Supabase PostgreSQL

## Project Development 3 — Validation and Security Hardening

PD3 strengthens Splitly's existing core feature by improving input validation, application security, database integrity, automated testing, and error handling.

### Validation and Error Handling

- Server-side validation for expense and group forms
- Rejection of expense amounts below ₱0.01
- Form validation errors and user feedback messages
- Custom 404 Page Not Found and 500 Internal Server Error pages
- Handling of invalid resource IDs
- Django model constraints to protect expense data integrity

### Security and Access Control

- Authentication requirements for protected pages
- Role-based restrictions for administrator and member dashboards
- Group ownership and membership checks
- Restrictions preventing unauthorized modification of expenses
- CSRF protection for POST forms
- POST-based data modification and deletion
- Environment-based Django configuration for `DEBUG` and `ALLOWED_HOSTS`
- Database credentials and secret key stored outside tracked source code

### Database Hardening

- Positive expense amount constraint
- Non-negative expense share constraint
- Database migration `0003`
- Validation at both application and database levels

### Automated Testing

Splitly includes 10 automated Django tests covering core feature functionality, input validation, authentication, and access control.

The tests are located in:

`expenses/tests.py`

## Technology Stack

- Python
- Django
- PostgreSQL / Supabase
- HTML, CSS, Bootstrap
- Git and GitHub

## Local Setup

The following setup instructions use Windows PowerShell.

### 1. Clone the repository

```powershell
git clone https://github.com/carleooo/Splitly-Labagala-Carlo-G1.git
```

### 2. Enter the project directory

```powershell
cd Splitly-Labagala-Carlo-G1
```

### 3. Create and activate a virtual environment

```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```powershell
python -m pip install -r requirements.txt
```

### 5. Configure environment variables

Place your own or your professor-provided `.env` in the project root. Use [.env.example](.env.example) as a reference. Choose one PostgreSQL format: `DATABASE_URL` (percent-encode special characters in credentials) or `DB_NAME`, `DB_USER`, `DB_PASSWORD`, and `DB_HOST`. The PostgreSQL port defaults to 5432 and TLS is required by default. For separate local fields, `DB_SSLMODE=disable` is available for a disposable server without TLS. For URLs, put `sslmode` in the URL query.

Existing process variables override the file, including across aliases. Within the same source, `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, and `DJANGO_CSRF_TRUSTED_ORIGINS` take precedence over `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, and `CSRF_TRUSTED_ORIGINS`. A process-level URL or connection field selects the PostgreSQL format before any file-level format. Within a source, a nonblank URL wins, and invalid PostgreSQL settings or connection failures surface as errors.

For standalone SQLite evaluation, use this local configuration with a key you generate yourself:

```env
DJANGO_ENV=local
DJANGO_SECRET_KEY=replace-with-your-own-local-key
DJANGO_USE_SQLITE=1
```

SQLite is also selected in local mode when no database configuration is supplied. Both paths use the Git-ignored `db.sqlite3` in the project root and create an independent database when you apply migrations. A configured PostgreSQL connection failure never triggers a fallback. To return to PostgreSQL, remove `DJANGO_USE_SQLITE` or set it to `0`. A process value of `DJANGO_USE_SQLITE=0` overrides a file value of `1`.

On Render or with `DJANGO_ENV=production`, Splitly requires hosted PostgreSQL with TLS, a nonblank secret key, `DEBUG=False`, exact deployment hostnames, and HTTPS CSRF trusted origins. SQLite is only for local development and evaluation. Keep `.env` and credentials out of version control.

### 6. Apply database migrations

```powershell
python manage.py migrate
```

### 7. Check Django configuration

```powershell
python manage.py check
```

### 8. Start the application

For normal local development, set `DJANGO_DEBUG=True` in `.env`, then run:

```powershell
python manage.py runserver
```

For local testing of the custom 404 and 500 error pages, use `DJANGO_DEBUG=False` and run:

```powershell
python manage.py runserver --insecure
```

The `--insecure` option is for local development testing only and must not be used in production.

### 9. Open Splitly

Visit:

http://127.0.0.1:8000/login/

## Render deployment

The PD4 release reached `main` through [release PR #24](https://github.com/carleooo/Splitly-Labagala-Carlo-G1/pull/24). The repository includes the Render Blueprint and build script for the release. On December 8, 2026, the live login and registration pages and fingerprinted static images responded successfully, HTTP redirected to HTTPS, and the login response included HSTS and a secure CSRF cookie.

The deployment sequence defined in the repository is:

1. Configure the Render Python web service to deploy from `main` using `render.yaml` and supply the private environment settings below.
2. Run `bash build.sh` on Render. It installs the pinned dependencies, runs `collectstatic --noinput`, and then applies pending migrations with `migrate --noinput`.
3. Start Gunicorn and use `/login/` for Render's health check.

A read-only check of the hosted PostgreSQL connection configured in the project environment found zero pending migrations. The client connection used TLS with `sslmode=require`, and the PostgreSQL backend reported its connection as unencrypted. The Render dashboard settings and build history were unavailable for direct inspection during this verification.

| Setting | Value |
| --- | --- |
| Python | `3.14.10`, pinned in `.python-version` |
| Build | `bash build.sh` |
| Start | `gunicorn --bind 0.0.0.0:$PORT --workers 1 --threads 2 --timeout 60 splitly.wsgi:application` |
| Health check | `/login/` |

Set `DJANGO_ENV=production`, `DJANGO_DEBUG=False`, and provide a strong `DJANGO_SECRET_KEY` of at least 50 characters in Render's private environment settings. The Blueprint also prompts for `DATABASE_URL`. A manually configured service can supply `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and optional `DB_PORT` and `DB_SSLMODE` instead. Hosted PostgreSQL must use TLS. SQLite is permitted only for local development and evaluation using the setup above.

Render supplies `RENDER_EXTERNAL_HOSTNAME` and `RENDER_EXTERNAL_URL`. Splitly adds the deployed hostname and HTTPS origin to Django's configuration. For custom domains, set `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS` with exact entries. The existing unprefixed aliases also work.

The [free plan lacks a pre-deploy command](https://render.com/docs/deploys#pre-deploy-command). The build installs dependencies, collects compressed manifest static files, then applies reviewed migrations using `python manage.py migrate --noinput`. This applies pending migrations to the configured Supabase database when you deploy. It does not seed accounts or reset data. The production build requires Render's environment marker. Use the normal local setup commands for evaluation.

Django recognizes HTTPS forwarded by Render's TLS proxy and uses secure session and CSRF cookies. HSTS starts at five minutes for the current host. Subdomain coverage and preload are deliberately disabled. Splitly has no email delivery workflow, so production uses Django's dummy mail backend and silences only deployment check `mail.E001`.

## Using the Core Feature

1. Register or log in.
2. Open the Admin or Member Dashboard.
3. Select **Groups**.
4. Create an expense group.
5. Add existing Splitly users as members.
6. Open the group's **View Expenses** page.
7. Select **Add Expense**.
8. Enter the expense title, amount, and payer.
9. Save the expense to calculate the equal shares.
10. View, edit, or delete expenses as permitted.

## Demonstration dataset

### PD4 test accounts

| Role | Username | Password distribution |
| --- | --- | --- |
| Member | `splitly_demo_member` | Available privately for evaluation |
| Administrator | `splitly_demo_admin` | Available privately for evaluation |

Both passwords were rotated with approval. The demo administrator retains the Splitly Administrator role with Django staff and superuser privileges removed. Both accounts can update their own passwords and modify demonstration records within their ownership permissions, so the passwords are distributed privately.

The demo command previews or creates 10 fictional accounts, six groups, 33 memberships, 60 Philippine-peso expenses, and 330 stored shares. It uses the database selected by Splitly’s normal environment configuration. Confirm the target environment before applying.

```powershell
python manage.py seed_demo --dry-run
python manage.py seed_demo --apply
```

Preview is also the default. For a reproducible presentation date, pass `--as-of YYYY-MM-DD` to both commands. The default anchor is today on first creation. Reruns without an explicit date retain the stored anchor.

- For local evaluation, set `DJANGO_ENV=local` and `DJANGO_USE_SQLITE=1`, then run `python manage.py migrate` before previewing and applying.
- For hosted PostgreSQL, run the same command in an explicitly configured PostgreSQL environment after checking the target and migration status. Preview first and apply only when authorized to add demo records to that database. Deployment builds do not run this command.
- Before the first apply, supply distinct strong passwords in the process variables `SPLITLY_DEMO_MEMBER_PASSWORD` and `SPLITLY_DEMO_ADMIN_PASSWORD`. Inject them privately through your shell or secret manager. The command uses Django’s password validators and does not print passwords. Administrator credentials are available separately for private sharing with the professor.
- Sign in as `splitly_demo_member` to see all six groups, recent spending, and stored shares. Sign in separately as `splitly_demo_admin` to verify the Administrator Dashboard. The eight supporting Member accounts, `splitly_demo_member02` through `splitly_demo_member09`, have unusable passwords and represent fictional participants.
- An intact dataset can be rerun without duplicates or password changes. If the command reports a collision, verify the reserved identifiers and target database. It leaves existing rows untouched and does not repair or reset a partial dataset.

## Access Control

- Only authenticated users can access group and expense pages.
- Group members can view their groups and recorded expenses.
- Only group creators can edit or delete groups and add members.
- Only expense creators can edit or delete their expenses.
- Administrators use the same group ownership restrictions for the expense-sharing feature.
- Regular members cannot access the administrator dashboard.

## Running Automated Tests

To run the automated expense feature tests:

```powershell
python manage.py test expenses
```

To reuse an existing test database:

```powershell
python manage.py test expenses --keepdb
```

To run all discovered Django tests:

```powershell
python manage.py test
```

To verify Django's configuration:

```powershell
python manage.py check
```

To check for pending model changes:

```powershell
python manage.py makemigrations --check --dry-run
```

### Latest Verified PD4 Test Result

On December 8, 2026, the full Django suite passed against an isolated SQLite test database on `deploy/final-documentation`, based on `develop` at `c0c7c58`.

| Command | Verified result |
| --- | --- |
| `python manage.py test` | 36 passed in 6.410 seconds |
| `python manage.py check` | No issues |
| `python manage.py makemigrations --check --dry-run` | No changes detected |
| `python manage.py check --deploy` with Render-mode settings | Two warnings for disabled HSTS subdomain coverage and preload. One mail check silenced by settings. |
| `python manage.py collectstatic --noinput` with Render-mode settings | 142 static files copied and a WhiteNoise manifest generated |

Additional local request checks passed for registration, sign-in and sign-out, role routing, profile edits, password changes, group and expense creation, viewing, editing and deletion, member addition, payer selection, share rounding and recalculation, ownership checks, CSRF protection, and custom 404 and 500 responses. The custom 404 was also verified on Render.

Live checks on Render confirmed that anonymous requests to both role dashboards, the profile, and the group list redirect to sign-in. A login POST without a CSRF token returns HTTP 403.

Both demo accounts signed in on Render, opened their profiles, viewed group details and expense lists across all six demo groups, opened an expense form, and signed out successfully. The stored centavo rounding was visible in the expense list. Live checks confirmed that group membership alone does not permit group editing and that the demo administrator cannot edit a member-owned expense. Both accounts were denied access to Django's staff site, including when submitting its sign-in form. The Member dashboard worked on Render. The deployed version still sends the demo administrator to the Member dashboard and returns HTTP 403 from the Splitly Administrator dashboard. The branch separates Splitly dashboard authorization from Django staff access, and the updated administrator flow passed locally. It requires deployment and a live retest.

### Verified PD3 Test Result

Tests were run on the `develop` branch on November 29, 2026.

```text
System check identified no issues (0 silenced).

Found 10 test(s).
..........
----------------------------------------------------------------------
Ran 10 tests in 15.436s

OK

No changes detected
```

**Result:** All 10 expense feature tests passed, and no pending model migrations were detected.

## Manual Security Testing

The following behaviors were tested during PD3:

| Test | Expected Behavior |
|---|---|
| Submit expense amount of ₱0.00 | Server rejects the input and displays a validation error |
| Access administrator dashboard as regular member | HTTP 403 Forbidden |
| Visit a nonexistent URL | Custom 404 page displayed |
| Load a custom 500 error template | Django recognizes the custom 500 template |
| Submit protected forms without valid CSRF tokens | Request rejected |

For the custom 404 page, visit:

http://127.0.0.1:8000/this-page-does-not-exist/

Custom error pages require `DJANGO_DEBUG=False` to be displayed by Django's normal error handling.

## Current Limitations

- Expenses are divided equally among group members.
- Custom unequal splits are not implemented.
- Consolidated net balances and settlements are not yet implemented.
- Adding a group member does not automatically recalculate previously saved expense shares.
- Some dashboard statistics and reports remain planned features.

## Branching Strategy

- `main` — Stable release branch
- `develop` — Integration branch
- `feature/expense-groups` — Expense Groups implementation
- `feature/expense-splitting` — Expense Tracking and Equal Splitting
- `hardening/validation-security` — PD3 validation, security, and database hardening
- `test/core-feature-tests` — PD3 automated tests
- `hardening/error-pages` — PD3 custom error pages and configuration
- `feature/complete-ui-redesign` — Integrated Splitly UI redesign
- `deploy/final-documentation` — PD4 pre-submission documentation

Development follows:

Feature or hardening branch → Pull Request into `develop` → Release Pull Request into `main`

### PD3 Pull Requests

- [PR #4 — Validation and Database Integrity](https://github.com/carleooo/Splitly-Labagala-Carlo-G1/pull/4)
- [PR #5 — Automated Core Feature Tests](https://github.com/carleooo/Splitly-Labagala-Carlo-G1/pull/5)
- [PR #6 — Error Pages and Secure Configuration](https://github.com/carleooo/Splitly-Labagala-Carlo-G1/pull/6)
- [PR #7 — Complete Splitly UI Redesign](https://github.com/carleooo/Splitly-Labagala-Carlo-G1/pull/7)

All four Pull Requests have been merged into `develop`.

## Project Documentation

Project reports and supporting documentation are stored in the `docs/` directory.

- [Final System Design Document (SDD)](docs/Splitly-Labagala-CarloJose-G1-SDD.pdf)

The PD3 Hardening Report documents validation improvements, security controls, automated tests, evidence screenshots, remaining tasks, known limitations, and GitHub Pull Requests.
