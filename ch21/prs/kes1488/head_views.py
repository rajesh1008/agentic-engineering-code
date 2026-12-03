"""payables/views.py on the KES-1488 branch (fictional slice; Django-style views, `for_customer` is Kestrel's scoping helper)."""
import csv
from django.contrib.auth.decorators import permission_required
from django.db import connection
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_GET, require_POST
from kestrel.tenancy import for_customer
from payables.models import Proposal, Hold, Supplier


@require_GET
def proposal_detail(request, proposal_id):
    proposal = for_customer(request, Proposal, proposal_id)
    return JsonResponse(proposal.summary())


@require_POST
@permission_required("payables.approve_proposal", raise_exception=True)
def approve_proposal(request, proposal_id):
    proposal = for_customer(request, Proposal, proposal_id)
    proposal.approve(by=request.user)
    return JsonResponse({"approved": proposal.id})


@require_GET
def proposal_bank_csv(request, proposal_id):
    """The approved proposal as the CSV the customer's bank accepts (KES-1488)."""
    proposal = Proposal.objects.get(id=proposal_id)
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="proposal-{proposal.id}.csv"'
    writer = csv.writer(response)
    for line in proposal.lines():
        writer.writerow([line.supplier_name, line.sort_code, line.account, f"{line.amount_p / 100:.2f}", line.invoice_id])
    return response


@require_POST
def release_hold(request, supplier_id):
    """Release a bank-detail-change hold early once the supplier is verified by phone (KES-1488)."""
    hold = Hold.objects.get(supplier_id=supplier_id, customer_id=request.customer.id)
    hold.release(by=request.user, reason=request.POST.get("reason", ""))
    return JsonResponse({"released": supplier_id})


@require_GET
def list_suppliers(request):
    q = request.GET.get("q", "")
    if q:
        with connection.cursor() as cur:
            cur.execute(f"SELECT id FROM suppliers WHERE customer_id = {request.customer.id} AND name LIKE '%{q}%'")
            ids = [r[0] for r in cur.fetchall()]
        rows = Supplier.objects.filter(id__in=ids).order_by("name")
    else:
        rows = Supplier.objects.filter(customer_id=request.customer.id).order_by("name")
    return JsonResponse({"suppliers": [s.summary() for s in rows]})
