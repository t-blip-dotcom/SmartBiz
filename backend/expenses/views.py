import uuid
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.http import FileResponse
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from core.audit import audit
from core.dates import local_dt, parse_date
from core.exceptions import DomainError
from core.mixins import TenantMixin

from .extraction import extract
from .models import Expense, ExpenseCategory, Receipt
from .serializers import ExpenseCategorySerializer, ExpenseSerializer, ReceiptSerializer

PERM = ("manage_expenses", "view_finances")
MAGIC = {b"\xff\xd8\xff": ("jpg", "image/jpeg"), b"\x89PNG\r\n\x1a\n": ("png", "image/png"),
         b"%PDF": ("pdf", "application/pdf")}


def validate_upload(f):
    """Accept only real JPG/PNG/PDF files under the size limit; ignore the client-supplied name and type."""
    if not f:
        raise DomainError("Choose a receipt file to upload.")
    if f.size > settings.MAX_RECEIPT_BYTES:
        raise DomainError("The file is too large (maximum 5 MB).")
    head = f.read(8)
    f.seek(0)
    for sig, (ext, ctype) in MAGIC.items():
        if head.startswith(sig):
            return ext, ctype
    raise DomainError("Only JPG, PNG or PDF files are accepted.")


def store_receipt(request, f):
    ext, ctype = validate_upload(f)
    original = (f.name or "receipt")[:200]
    f.name = f"{uuid.uuid4().hex}.{ext}"
    return Receipt.objects.create(business=request.business, file=f, original_name=original, content_type=ctype,
                                  uploaded_by=request.user)


class ExpenseCategoryViewSet(TenantMixin, viewsets.ModelViewSet):
    queryset = ExpenseCategory.objects.all()
    serializer_class = ExpenseCategorySerializer
    required_perms = {"list": PERM, "*": "manage_expenses"}
    http_method_names = ["get", "post", "head", "options"]


class ExpenseViewSet(TenantMixin, viewsets.ModelViewSet):
    queryset = Expense.objects.select_related("category")
    serializer_class = ExpenseSerializer
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    required_perms = {"list": PERM, "retrieve": PERM, "*": "manage_expenses"}
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        qs = super().get_queryset().filter(is_void=False)
        p = self.request.query_params
        if p.get("from"):
            qs = qs.filter(date_incurred__gte=parse_date(p["from"]))
        if p.get("to"):
            qs = qs.filter(date_incurred__lte=parse_date(p["to"]))
        if p.get("category"):
            qs = qs.filter(category=p["category"])
        return qs

    @transaction.atomic
    def perform_create(self, serializer):
        obj = serializer.save(business=self.request.business, source="manual", created_by=self.request.user)
        f = self.request.FILES.get("attachment")
        if f:   # optional receipt attached to a manual expense (no extraction)
            r = store_receipt(self.request, f)
            r.status = "confirmed"
            r.save(update_fields=["status"])
            obj.receipt = r
            obj.save(update_fields=["receipt"])
        audit(self.request.business, self.request.user, "create_expense", obj, {"amount": str(obj.amount)})

    def perform_update(self, serializer):
        old = {k: str(getattr(serializer.instance, k)) for k in ("name", "amount", "category_id", "date_incurred")}
        obj = serializer.save()
        audit(self.request.business, self.request.user, "update_expense", obj, {"before": old})

    def perform_destroy(self, instance):   # void, not delete: the record stays for the audit trail
        instance.is_void = True
        instance.save(update_fields=["is_void"])
        audit(self.request.business, self.request.user, "void_expense", instance, {"amount": str(instance.amount)})


class ReceiptViewSet(TenantMixin, viewsets.ReadOnlyModelViewSet):
    queryset = Receipt.objects.all()
    serializer_class = ReceiptSerializer
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    required_perms = {"*": "manage_expenses"}

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action != "list":
            return qs
        s = self.request.query_params.get("status")
        return qs.filter(status__in=s.split(",")) if s else qs.exclude(status__in=("confirmed", "discarded"))

    def create(self, request):
        """Upload -> extract -> status 'awaiting_verification' (or 'failed'). No expense is created here."""
        r = store_receipt(request, request.FILES.get("file"))
        try:
            data, cat = extract(r.file.path, r.original_name)
            r.extracted, r.suggested_category, r.status = data, cat, "awaiting_verification"
        except RuntimeError as e:
            r.status, r.error = "failed", str(e)[:300]
        r.save()
        audit(request.business, request.user, "upload_receipt", r, {"status": r.status})
        return Response(ReceiptSerializer(r).data, status=201)

    @action(detail=True, methods=["get"])
    def file(self, request, pk=None):
        r = self.get_object()
        resp = FileResponse(r.file.open("rb"), content_type=r.content_type)
        resp["Content-Disposition"] = f'inline; filename="receipt-{r.pk}.{r.file.name.rsplit(".", 1)[-1]}"'
        resp["X-Content-Type-Options"] = "nosniff"
        return resp

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def confirm(self, request, pk=None):
        """The only way a receipt becomes an expense: the user submits the reviewed values."""
        r = Receipt.objects.select_for_update().get(pk=self.get_object().pk)
        if r.status not in ("awaiting_verification", "failed"):
            raise DomainError("This receipt has already been handled.")
        s = ExpenseSerializer(data=request.data, context={"request": request})
        s.is_valid(raise_exception=True)
        exp = s.save(business=request.business, source="receipt", receipt=r, created_by=request.user)
        r.status = "confirmed"
        r.save(update_fields=["status"])
        audit(request.business, request.user, "confirm_receipt_expense", exp, {"receipt": r.pk})
        return Response(ExpenseSerializer(exp).data, status=201)

    @action(detail=True, methods=["post"])
    def discard(self, request, pk=None):
        r = self.get_object()
        r.status = "discarded"
        r.save(update_fields=["status"])
        audit(request.business, request.user, "discard_receipt", r)
        return Response({"ok": True})
