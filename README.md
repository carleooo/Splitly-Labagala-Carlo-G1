# Splitly — Group Expense Sharing System

Splitly is a Django-based expense-sharing application designed to help friends, students, and roommates organize shared expenses.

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

Create a `.env` file in the project root.

```env
DJANGO_SECRET_KEY=your_secret_key
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost

DB_NAME=postgres
DB_USER=your_supabase_pooler_username
DB_PASSWORD=your_database_password
DB_HOST=your_supabase_pooler_host
DB_PORT=5432
```

Replace the example values with your own Supabase database credentials.

**Security reminder:** Do not commit `.env` or share actual database credentials and secret keys in the repository.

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

### Latest Verified PD3 Test Result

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

The PD3 Hardening Report documents validation improvements, security controls, automated tests, evidence screenshots, remaining tasks, known limitations, and GitHub Pull Requests.
