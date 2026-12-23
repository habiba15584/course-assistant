"""Reset current-term demo registration only; keep an atomic, private backup."""
import json
import uuid

from django.core import serializers
from django.db import connection, transaction
from django.utils import timezone

from attendance.models import RegistrationVerification
from catalog.models import Term
from records.models import Enrollment
from registration.models import Plan, PlanItem


class ResetError(Exception):
    pass


def reset_current_registration():
    with transaction.atomic():
        terms = list(Term.objects.select_for_update().filter(is_current=True))
        if len(terms) != 1:
            raise ResetError("Exactly one current term is required. Nothing was changed.")
        term = terms[0]
        plans = list(Plan.objects.select_for_update().filter(term=term, student__role="STUDENT")
                     .order_by("pk"))
        if not plans:
            return {"plans": 0, "items": 0, "verifications": 0, "enrollments": 0, "backup_id": None}
        plan_ids = [p.pk for p in plans]
        items = list(PlanItem.objects.select_for_update().filter(plan_id__in=plan_ids))
        verifications = list(RegistrationVerification.objects.select_for_update().filter(plan_id__in=plan_ids))
        enrollment_ids = []
        for plan in plans:
            if plan.status == Plan.Status.CONFIRMED:
                courses = set(plan.items.values_list("section__course_id", flat=True))
                enrollments = list(Enrollment.objects.select_for_update().filter(
                    student_id=plan.student_id, term_id=term.pk, course_id__in=courses))
                if (not courses or {e.course_id for e in enrollments} != courses
                        or any(e.status != Enrollment.Status.IN_PROGRESS or e.grade for e in enrollments)):
                    raise ResetError("A confirmed plan contains graded or inconsistent enrollments. Nothing was changed.")
                enrollment_ids.extend(e.pk for e in enrollments)
        enrollments = list(Enrollment.objects.filter(pk__in=enrollment_ids))
        # The backup belongs to the existing private database. No new migration
        # is required, so the approved classroom import remains compatible.
        backup_id = str(uuid.uuid4())
        backup = {
            "term": str(term), "term_id": term.pk,
            "created_at": timezone.now().isoformat(),
            "objects": json.loads(serializers.serialize("json", [*plans, *items, *verifications, *enrollments])),
        }
        with connection.cursor() as cursor:
            cursor.execute(
                "CREATE TABLE IF NOT EXISTS course_registration_reset_backup "
                "(backup_id varchar(36) PRIMARY KEY, created_at varchar(40) NOT NULL, payload text NOT NULL)"
            )
            cursor.execute(
                "INSERT INTO course_registration_reset_backup (backup_id, created_at, payload) VALUES (%s,%s,%s)",
                [backup_id, backup["created_at"], json.dumps(backup)]
            )
        Enrollment.objects.filter(pk__in=enrollment_ids).delete()
        RegistrationVerification.objects.filter(plan_id__in=plan_ids).delete()
        PlanItem.objects.filter(plan_id__in=plan_ids).delete()
        Plan.objects.filter(pk__in=plan_ids).update(
            status=Plan.Status.DRAFT, advisor_comment="", updated=timezone.now())
        return {"plans":len(plans), "items":len(items), "verifications":len(verifications),
                "enrollments":len(enrollments), "backup_id":backup_id}
