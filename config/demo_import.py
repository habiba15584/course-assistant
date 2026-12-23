"""One-use, superuser-only import of the specifically approved classroom snapshot."""
import datetime as dt
import decimal
import hashlib
import hmac
import os
import sqlite3
import tempfile
from pathlib import Path

from django.contrib.auth import logout
from django.db import connection, transaction
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods

SNAPSHOT_SHA256 = "63118c246e16248f85fd94781d89c5526b27f75ad7859b890f6275b5717bb3ff"
BACKUP_SCHEMA = "course_assistant_before_import_20261223"
TABLES = (
    "accounts_studentprofile", "accounts_user", "accounts_user_groups",
    "accounts_user_user_permissions", "attendance_attendance",
    "attendance_registrationverification", "auth_group", "auth_group_permissions",
    "auth_permission", "catalog_course", "catalog_course_prerequisites",
    "catalog_section", "catalog_term", "django_admin_log", "django_content_type",
    "django_session", "records_enrollment", "registration_plan", "registration_planitem",
)


def load_snapshot(payload):
    if not hmac.compare_digest(hashlib.sha256(payload).hexdigest(), SNAPSHOT_SHA256):
        raise ValueError("Please select the exact SQLite file approved for this import.")
    with tempfile.TemporaryDirectory() as root:
        source = Path(root) / "snapshot.sqlite3"
        source.write_bytes(payload)
        with sqlite3.connect(source.as_uri() + "?mode=ro&immutable=1", uri=True) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise ValueError("Snapshot failed its integrity check.")
            migrations = set(db.execute("SELECT app, name FROM django_migrations"))
            data = {}
            for table in TABLES:
                cols = [row[1] for row in db.execute(f'PRAGMA table_info("{table}")')]
                if not cols:
                    raise ValueError("Snapshot schema is incomplete.")
                rows = list(db.execute(f'SELECT * FROM "{table}"'))
                data[table] = (cols, rows)
            return migrations, data


def convert(value, typ):
    if value is None:
        return None
    if typ == "boolean":
        return bool(value)
    if typ == "numeric":
        return decimal.Decimal(str(value))
    if typ == "date":
        return dt.date.fromisoformat(value)
    if typ == "time without time zone":
        return dt.time.fromisoformat(value)
    if typ == "timestamp with time zone":
        converted = dt.datetime.fromisoformat(value)
        return converted if converted.tzinfo else converted.replace(tzinfo=dt.timezone.utc)
    return value


def import_snapshot(migrations, data):
    if connection.vendor != "postgresql":
        raise ValueError("Only the hosted PostgreSQL database is supported.")
    q = connection.ops.quote_name
    qualified = lambda t: f'public.{q(t)}'
    with transaction.atomic(), connection.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(69212029)")
        cur.execute("SELECT EXISTS(SELECT 1 FROM information_schema.schemata WHERE schema_name=%s)", [BACKUP_SCHEMA])
        if cur.fetchone()[0]:
            raise ValueError("The approved import has already been completed.")
        cur.execute("SELECT app,name FROM public.django_migrations")
        if set(cur.fetchall()) != migrations:
            raise ValueError("Migration histories differ; no records changed.")
        types = {}
        for table, (cols, _) in data.items():
            cur.execute("SELECT column_name,data_type FROM information_schema.columns WHERE table_schema='public' AND table_name=%s", [table])
            types[table] = dict(cur.fetchall())
            if set(cols) != set(types[table]):
                raise ValueError("Database columns differ; no records changed.")
        # Lock all affected tables before taking a complete in-database backup.
        tables = ", ".join(qualified(t) for t in TABLES)
        cur.execute(f"LOCK TABLE {tables} IN ACCESS EXCLUSIVE MODE")
        cur.execute(f"CREATE SCHEMA {q(BACKUP_SCHEMA)}")
        for table in TABLES:
            cur.execute(f"CREATE TABLE {q(BACKUP_SCHEMA)}.{q(table)} AS TABLE {qualified(table)}")

        # Retain existing active superusers so the hosted service remains manageable.
        user_cols, local_users = data["accounts_user"]
        cur.execute(f"SELECT {', '.join(map(q, user_cols))} FROM public.accounts_user WHERE is_superuser AND is_active")
        admins = cur.fetchall()
        if not admins:
            raise ValueError("No active administrator to retain.")
        i_id, i_name = user_cols.index("id"), user_cols.index("username")
        local_ids = {u[i_id] for u in local_users}
        local_names = {u[i_name] for u in local_users}
        next_id = max(local_ids | {a[i_id] for a in admins}, default=0) + 1
        for admin in admins:
            admin = list(admin)
            if admin[i_name] in local_names:
                raise ValueError("An administrator name conflicts with the snapshot.")
            if admin[i_id] in local_ids:
                admin[i_id] = next_id
                next_id += 1
            local_ids.add(admin[i_id])
            local_users.append(tuple(admin))

        # Do not transfer browser sessions, which are tied to the other machine.
        data["django_session"] = (data["django_session"][0], [])
        cur.execute("SET CONSTRAINTS ALL DEFERRED")
        cur.execute(f"TRUNCATE TABLE {tables} RESTART IDENTITY")
        for table, (cols, rows) in data.items():
            if not rows:
                continue
            placeholders = ", ".join(["%s"] * len(cols))
            query = f"INSERT INTO {qualified(table)} ({', '.join(map(q, cols))}) VALUES ({placeholders})"
            def adapt_row(row):
                return [
                    convert(value, types[table][col]) if not isinstance(value, (dt.datetime, dt.date, dt.time, decimal.Decimal)) else value
                    for col, value in zip(cols, row)
                ]
            cur.executemany(query, [adapt_row(row) for row in rows])
            cur.execute(f"SELECT COUNT(*) FROM {qualified(table)}")
            if cur.fetchone()[0] != len(rows):
                raise ValueError("Row count verification failed.")
        cur.execute("SET CONSTRAINTS ALL IMMEDIATE")
        for table, (cols, rows) in data.items():
            if "id" in cols:
                cur.execute("SELECT pg_get_serial_sequence(%s, 'id')", [qualified(table)])
                seq = cur.fetchone()[0]
                if seq and rows:
                    max_id = max(row[cols.index("id")] for row in rows)
                    cur.execute("SELECT setval(%s::regclass,%s,true)", [seq, max_id])


@csrf_protect
@require_http_methods(["GET", "POST"])
def import_classroom_snapshot(request):
    if not (request.user.is_authenticated and request.user.is_active and request.user.is_superuser):
        raise Http404
    if os.environ.get("ENABLE_CLASSROOM_IMPORT") != "20261223":
        raise Http404
    context = {}
    if request.method == "POST":
        upload = request.FILES.get("snapshot")
        if request.POST.get("confirm") != "yes" or not upload or upload.size > 10 * 1024 * 1024:
            context["error"] = "Select the approved database and confirm the replacement."
        else:
            try:
                migrations, data = load_snapshot(upload.read())
                import_snapshot(migrations, data)
            except ValueError as err:
                context["error"] = str(err)
            except Exception:
                context["error"] = "Import failed. No changes were committed. Contact the project maintainer."
            else:
                logout(request)
                context["success"] = True
    return render(request, "registration/classroom_import.html", context)
