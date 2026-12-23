from django.contrib.admin.views.decorators import staff_member_required
from django.http import Http404
from django.shortcuts import render, redirect
from django.contrib import messages
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_protect
from catalog.models import Term
from registration.models import Plan
from registration.demo_reset import ResetError, reset_current_registration

@staff_member_required
@csrf_protect
@require_http_methods(["GET","POST"])
def registration_reset(request):
    if not request.user.is_superuser:
        raise Http404
    terms = list(Term.objects.filter(is_current=True))
    term = terms[0] if len(terms) == 1 else None
    if request.method == "POST":
        if request.POST.get("confirm") != "yes":
            messages.error(request, "Please confirm before resetting.")
        else:
            try:
                result = reset_current_registration()
            except ResetError as exc:
                messages.error(request, str(exc))
            else:
                messages.success(request, f"Reset complete: {result['plans']} plans; "
                    f"{result['items']} schedule selections and {result['verifications']} confirmations cleared. "
                    f"Backup ID: {result['backup_id'] or 'No changes needed'}.")
        return redirect("registration_reset")
    plans = Plan.objects.filter(term=term, student__role="STUDENT").select_related("student").order_by("student__username") if term else Plan.objects.none()
    return render(request, "registration/reset.html", {"term":term, "plans":plans})
