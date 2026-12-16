# Course Registration Assistant — revised registration verification

This revision preserves old class-attendance data in the database (legacy, read-only admin UI) and adds a separate registration verification record, once per approved plan. An assigned advisor or authorized administrator checks identity and physical presence, then confirms the plan. The browser-based Teachable Machine model provides a suggestion only; it is not tamper-proof or liveness detection. Manual ID check is available. Final confirmation writes one enrollment per course and checks schedule, prerequisites, credit limits and confirmed section capacity.

## Upgrade an existing local project (Windows PowerShell)
1. Stop the development server. Back up the whole existing project, especially `db.sqlite3` and `.env`. Keep them private. Copy the contents of this archive over the existing project directory containing `manage.py`, preserving the existing virtual environment, database and `.env`. Delete the obsolete `templates/attendance/report.html` if desired (no longer routed).
2. Generate a new local secret in a terminal: `./venv_new/Scripts/python.exe -c "import secrets; print(secrets.token_urlsafe(50))"`. Replace SECRET_KEY in your local `.env` only; do not commit it. Changing it invalidates old sessions.
3. Run `./venv_new/Scripts/python.exe manage.py migrate` (adds two migrations; existing attendance records are preserved).
4. Run `./venv_new/Scripts/python.exe manage.py check` and `./venv_new/Scripts/python.exe manage.py test`.
5. Run `./venv_new/Scripts/python.exe manage.py runserver`. Open `http://127.0.0.1:8000/` and sign in with the intended role. Student and admin sessions should use separate browser windows/profiles.
6. Student generates and submits a plan. Assigned advisor approves it. On Registration verification, select the approved plan, check identity and presence, then confirm with the face suggestion or manual ID check. Student can see confirmed courses in the transcript.

For a fresh demo database: create a private `.env` with SECRET_KEY and DEBUG=True, install compatible requirements, migrate, run `manage.py seed`, and optionally `manage.py seed_attendance` to create demo approved plans. Set passwords with `manage.py changepassword student1` and `manage.py changepassword advisor1`. Do not run seed commands on real student data. Do not upload face photos, actual records or `.env` to GitHub.

## Verification limits
Python syntax was checked. Django/OR-Tools dependencies were unavailable in the editing environment, so migrations, Django tests, and actual camera/model behavior must be tested locally. The model's class labels must match the student's full name, and internet/camera access is needed. The external model is retained from the original project. This is a supervised classroom prototype, not a production biometric identity system.
