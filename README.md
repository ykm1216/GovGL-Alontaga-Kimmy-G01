# GovGL: Quotations and Government Guarantee Letters Tracker

**Name:** Kimmy Swain C. Alontaga
**Section:** G1

GovGL helps Filipino families track Government Guarantee Letter (GL)
applications, keep medical records in one place, and compare pharmacy
price quotations.

This repository includes the account feature, the **Project Development 2 core feature: Government Guarantee Letter (GL) applications**, the **Project Development 3 hardening** of that feature (security, validation, data integrity and automated tests), and the **Project Development 4 deployment** on Render with a Supabase PostgreSQL database.

## Live Demo (Project Development 4)
**Deployment link:** https://govgl.onrender.com
**GitHub repository:** https://github.com/ykm1216/GovGL-Alontaga-Kimmy-G01

The site runs on Render's free plan, so it sleeps after about 15 minutes without visitors.
The first visit after that can take up to a minute to load.

### Test Accounts (test passwords only)
| Role | Username | Password | What to try |
|---|---|---|---|
| Patient | `user` | `yousir@2026` | My applications: open the sample draft, add documents and quotations, submit |
| Administrator | `admin` | `admin` | Review queue: open the submitted application, review documents, approve or reject |

The Patient account has three sample applications (one Draft, one Submitted, one Approved). The Draft and Submitted samples have received quotations, so the price comparison is visible.
New Patient accounts can also be created with **Register**.

## Tech Stack
- Django (full stack, Django templates)
- PostgreSQL, hosted on Supabase
- Render (hosting), gunicorn (production server), WhiteNoise (static files)
- python-dotenv and dj-database-url for environment settings

## Account Feature
- [x] Registration with validation (required fields, valid e-mail, unique username and e-mail, matching passwords)
- [x] Passwords hashed with Django's built-in authentication
- [x] Login and logout, with error messages for invalid credentials
- [x] Protected pages with `@login_required`
- [x] Two roles, Patient and Administrator, each with its own dashboard
- [x] Users cannot open another role's dashboard by typing its URL
- [x] Profile page where users view and edit their own details

## Core Feature: Guarantee Letter Applications
- Patients can create, view, update, and delete their own draft applications.
- An application records its assistance program, type, patient, hospital, diagnosis, and requested amount.
- Patients upload the required supporting documents and record supplier quotations before submitting.
- Required document and quotation checks run before submission; uploads accept PDF, JPG, and PNG files up to 5 MB.
- Administrators can review submitted applications, accept or reject individual documents, and approve or reject the application with remarks.
- Patients can view the status and reviewer remarks for their own applications. Administrators can access the review queue.
- Application, document, and quotation data are stored in PostgreSQL/Supabase and related to the creating user.

### Tracking and comparison
- **Dashboard summary:** the patient dashboard shows application counts by status, the documents and
  quotations each draft still needs, rejected documents, applications waiting for a decision, and recent updates.
- **Application timeline:** each application shows its steps (created, submitted, under review, decision),
  how many days it has been pending, and an expected decision date based on the program's estimated
  processing time (DSWD about 90 days; PCSO, DOH, Senate and OP about 30 days; reference estimates only).
  Applications past the expected date are marked, and the review queue shows days pending.
- **Quotation price comparison:** with two or more received quotations, the application shows the lowest,
  highest and average price, the price gap, and whether the lowest quote is within the amount requested.

The program and document requirements are reference information for this academic project. Confirm current requirements with the relevant agency.

## Security and Reliability (Project Development 3)
**Access control**
- Every core page requires login, and the role check runs inside each view (`accounts/decorators.py`).
- Patients only see their own records: other users' application IDs return 404.
- Administrators can only open files from submitted applications, never from a patient's draft.
- Delete, submit and review actions accept POST only, with CSRF protection and a confirmation prompt before deleting.

**Validation and errors**
- Server-side validation on every form, with clear success and error messages.
- Uploads must be PDF, JPG or PNG, match their file signature, and be 5 MB or smaller. They are stored under random names.
- Custom 400, 403, 404, 500 and expired-form pages.

**Data integrity**
- Database check constraints: requested amounts above zero, quotation amounts not negative, received quotations must have an amount.
- `transaction.atomic()` and row locks on submit and review, so double clicks or two reviewers cannot conflict.
- Stored files are deleted only after the database change is saved.
- `select_related` / `prefetch_related` to avoid repeated queries.

**Settings**
- `SECRET_KEY`, `DEBUG` and database credentials come from `.env`. `DEBUG` is off unless `.env` turns it on,
  and the app refuses to start with the placeholder key when `DEBUG` is off.
- HttpOnly session and CSRF cookies, no-sniff and frame-deny headers, and HTTPS-only cookies when `HTTPS=True`.

## User Roles
| Role | Created by | Dashboard |
|---|---|---|
| Patient | Public registration | `/accounts/dashboard/patient/` |
| Administrator | Set by an existing admin in `/admin/` | `/accounts/dashboard/admin/` |

## Application Routes
| Role | Page |
|---|---|
| Patient | `/applications/` — own applications |
| Patient | `/applications/new/` — start an application |
| Administrator | `/applications/review/` — review submitted applications |

## How to Run
1. Clone the repository and open the folder
2. Create and activate a virtual environment
   ```
   python3 -m venv venv
   source venv/bin/activate        # macOS/Linux
   venv\Scripts\activate           # Windows
   ```
3. Install dependencies
   ```
   pip install -r requirements.txt
   ```
4. Copy `.env.example` to `.env` and fill in your own values:
   - `SECRET_KEY`: generate one with
     `python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"`
   - `DEBUG=True` only on your own computer (it is off when missing)
   - `HTTPS=True` only when the site is served over HTTPS
   - `DATABASE_URL`: the Supabase connection string (Connect → Session pooler), or the separate
     `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` values
   - `USE_SQLITE=True` only if Supabase is not available: it uses a local `db.sqlite3` file instead
5. Create the database tables
   ```
   python manage.py migrate
   ```
6. Create the test accounts and sample data (or use `python manage.py createsuperuser` and set
   **Role** to Administrator in `/admin/`)
   ```
   python manage.py seed_demo
   ```
7. Start the server and open http://127.0.0.1:8000/
   ```
   python manage.py runserver
   ```
8. Uploaded application files are saved in `media/` during local development and are only served
   through the login-protected download links.

## Deployment Steps (Render + Supabase)
These are the steps followed to deploy the live site.

1. **Database (Supabase PostgreSQL).** In the Supabase project, open **Connect → Session pooler** and copy
   the connection string (`postgresql://postgres.<project-ref>:<password>@<region>.pooler.supabase.com:5432/postgres`).
   The session pooler is used because Render connects over IPv4.
2. **Production settings in code** (`govgl/settings.py`, branch `deploy/production-settings`):
   - `DATABASE_URL` is read with dj-database-url; SSL is required.
   - `DEBUG` is off unless the environment turns it on; `SECRET_KEY` must be set.
   - Render's domain (`RENDER_EXTERNAL_HOSTNAME`) is added to `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`.
   - `HTTPS=True` turns on secure cookies, HTTPS redirect, HSTS and the proxy SSL header.
   - WhiteNoise serves static files collected into `staticfiles/`.
   - SQLite (`USE_SQLITE=True`) is a backup for local development only and is ignored on Render.
3. **Build and start commands.** `build.sh` installs `requirements.txt`, runs `collectstatic`, applies all
   migrations and runs `python manage.py seed_demo` (test accounts and sample data; safe to repeat).
   The site is started with `gunicorn govgl.wsgi:application`.
4. **Render Blueprint.** On Render: **New → Blueprint**, select this repository. `render.yaml` creates the
   `govgl` web service from the `main` branch with these environment variables:

   | Variable | Value |
   |---|---|
   | `DATABASE_URL` | Supabase session pooler connection string (entered by hand, secret) |
   | `SECRET_KEY` | generated by Render |
   | `DEBUG` | `False` |
   | `HTTPS` | `True` |
   | `DB_SSLMODE` | `require` |
   | `PYTHON_VERSION` | `3.13.5` |
5. **Deploy.** Render builds and deploys automatically on every merge into `main`.
6. **Check.** Open https://govgl.onrender.com in a private window, log in with both test accounts,
   try the core feature, and open a wrong URL to confirm the custom 404 page.

**Limitation:** Render's free plan has no permanent disk, so uploaded documents are cleared when the
service restarts or redeploys. Accounts, applications, quotations and review results are stored in
Supabase and are kept.

## Running the Tests
The project has 53 automated tests in `accounts/tests.py` and `applications/tests.py`.
Django creates a separate, temporary test database, so your real data is never touched.

1. Activate the virtual environment. The quickest way is to run the tests on a temporary SQLite
   test database:
   ```
   USE_SQLITE=True python manage.py test          # macOS/Linux
   set USE_SQLITE=True && python manage.py test   # Windows (cmd)
   ```
2. Or run them against PostgreSQL / Supabase (the database user needs permission to create the
   test database):
   ```
   python manage.py test
   ```
3. Run one app or one test class:
   ```
   python manage.py test accounts
   python manage.py test applications.tests.OwnershipTests
   ```

A passing run ends with `OK`. The tests cover:
- valid and invalid input (application, quotation, registration and upload validation)
- login required on every core page
- role access (patients cannot open admin pages and admins cannot open patient pages)
- blocked access to another user's applications, documents and quotations
- database constraints, file cleanup and the custom 404 / 500 / expired-form pages
- login/logout, safe login redirects, profile e-mail rules and the `seed_demo` command
- the application timeline, quotation price comparison and patient dashboard summary

## Project Structure
```
accounts/      registration, login, logout, dashboards, profile, role decorators,
               seed_demo command (accounts/management/commands/), tests
applications/  Guarantee Letter applications, document uploads, quotations, review, tests
govgl/         project settings and URLs
templates/     HTML templates, including the custom 400/403/404/500 pages
static/css/    stylesheet
docs/          Project Development reports and the Final SDD (PDF)
build.sh       Render build script (install, collectstatic, migrate, seed_demo)
render.yaml    Render Blueprint (web service, environment variables)
```