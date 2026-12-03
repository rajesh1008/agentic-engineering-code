"""payables/views.py at main (fictional slice; Django-style views, `for_customer` is Kestrel's scoping helper)."""
from django.contrib.auth.decorators import permission_required
from django.http import JsonResponse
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
def list_suppliers(request):
    rows = Supplier.objects.filter(customer_id=request.customer.id).order_by("name")
    return JsonResponse({"suppliers": [s.summary() for s in rows]})
