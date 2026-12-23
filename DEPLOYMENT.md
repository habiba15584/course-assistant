# Hosted classroom demo

The Render Blueprint on the registration-update branch provisions a free web service and a free PostgreSQL database. Select this branch when creating the Blueprint in Render. No local database or .env file is needed.

Demo accounts: student1, advisor1, demo_admin. Their individual generated passwords are available only in the Render service Environment page. Do not commit or share the admin password. The second student account is disabled by default. The empty database is initialized once; existing records are not overwritten on restart.

The hosted demo uses fictional display names and sample course records. The original face model is disabled by default online. Use supervised manual ID verification, or configure TM_MODEL_URL only with an authorized synthetic/consented demo model and matching test labels. This is not a production identity verification system.

After deployment, test login, timetable generation, advisor approval and final registration. A free Render web service may sleep when idle. Free PostgreSQL expires after 30 days. Do not use this deployment for real academic or biometric data.

No deployment or live integration testing has been completed yet.
