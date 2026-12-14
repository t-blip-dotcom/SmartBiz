from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from core.audit import audit
from core.exceptions import DomainError
from core.permissions import EMPLOYEE_DEFAULT, MANAGER_DEFAULT, PERMISSIONS

from .models import Employee, Membership
from .serializers import BusinessSerializer, SettingsSerializer


class BusinessProfileView(APIView):
    required_perms = {"*": "manage_settings"}
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_permissions(self):
        # anyone in the business can read the profile
        if self.request.method == "GET":
            self.required_perms = {"*": None}
        return super().get_permissions()

    def get(self, request):
        return Response(BusinessSerializer(request.business, context={"request": request}).data)

    def patch(self, request):
        s = BusinessSerializer(request.business, data=request.data, partial=True, context={"request": request})
        s.is_valid(raise_exception=True)
        s.save()
        audit(request.business, request.user, "update", request.business, {"fields": list(request.data.keys())})
        return Response(s.data)


class SettingsView(APIView):
    required_perms = {"*": "manage_settings"}

    def get_permissions(self):
        if self.request.method == "GET":
            self.required_perms = {"*": None}
        return super().get_permissions()

    def get(self, request):
        return Response(SettingsSerializer(request.business.settings).data)

    def patch(self, request):
        s = SettingsSerializer(request.business.settings, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        audit(request.business, request.user, "update_settings", request.business, s.validated_data and
              {k: str(v) for k, v in s.validated_data.items()})
        return Response(s.data)


def clean_permissions(role, perms):
    if role == "manager" and perms is None:
        return list(MANAGER_DEFAULT)
    if perms is None:
        return list(EMPLOYEE_DEFAULT)
    return [p for p in perms if p in PERMISSIONS]


def employee_dict(e, m):
    return {
        "id": e.id, "name": e.name, "phone": e.phone, "is_active": e.is_active,
        "email": e.user.email if e.user else "", "has_login": bool(e.user),
        "role": m.role if m else "employee", "permissions": list(m.permissions) if m else [],
    }


class EmployeeViewSet(viewsets.ViewSet):
    """Employees plus (optionally) their login and the permissions the owner grants them."""
    required_perms = {"list": None, "retrieve": None, "*": "manage_staff"}

    def _qs(self, request):
        return Employee.objects.filter(business=request.business).select_related("user")

    def _memberships(self, request):
        return {m.user_id: m for m in Membership.objects.filter(business=request.business)}

    def list(self, request):
        ms = self._memberships(request)
        qs = self._qs(request)
        if request.query_params.get("active") == "1":
            qs = qs.filter(is_active=True)
        return Response([employee_dict(e, ms.get(e.user_id)) for e in qs])

    @transaction.atomic
    def create(self, request):
        d = request.data
        name = (d.get("name") or "").strip()
        if not name:
            raise DomainError("Employee name is required.")
        role = d.get("role") if d.get("role") in ("manager", "employee") else "employee"
        user, email = None, (d.get("email") or "").strip().lower()
        if email or d.get("password"):
            if not (email and d.get("password")):
                raise DomainError("Give both an email and a password to create a login.")
            if User.objects.filter(email=email).exists():
                raise DomainError("A login with this email already exists.")
            try:
                validate_password(d["password"])
            except DjangoValidationError as e:
                raise DomainError(" ".join(e.messages))
            first, _, last = name.partition(" ")
            user = User.objects.create_user(email=email, password=d["password"], first_name=first, last_name=last)
        e = Employee.objects.create(business=request.business, user=user, name=name, phone=d.get("phone", ""))
        m = None
        if user:
            m = Membership.objects.create(business=request.business, user=user, role=role,
                                          permissions=clean_permissions(role, d.get("permissions")))
        audit(request.business, request.user, "create", e, {"role": role})
        return Response(employee_dict(e, m), status=201)

    def retrieve(self, request, pk=None):
        e = self._qs(request).filter(pk=pk).first()
        if not e:
            return Response(status=404)
        return Response(employee_dict(e, self._memberships(request).get(e.user_id)))

    @transaction.atomic
    def partial_update(self, request, pk=None):
        e = self._qs(request).filter(pk=pk).first()
        if not e:
            return Response(status=404)
        d = request.data
        m = Membership.objects.filter(business=request.business, user_id=e.user_id).first() if e.user_id else None
        if m and m.role == "owner" and (d.get("is_active") is False or "role" in d):
            raise DomainError("The owner's role and access cannot be changed here.")
        for f in ("name", "phone"):
            if f in d:
                setattr(e, f, d[f])
        if "is_active" in d:
            e.is_active = bool(d["is_active"])
            if m:
                m.is_active = e.is_active
        if m and m.role != "owner":
            if d.get("role") in ("manager", "employee"):
                m.role = d["role"]
            if "permissions" in d:
                m.permissions = clean_permissions(m.role, d["permissions"])
        if m and d.get("password"):
            try:
                validate_password(d["password"])
            except DjangoValidationError as ex:
                raise DomainError(" ".join(ex.messages))
            m.user.set_password(d["password"])
            m.user.save()
        e.save()
        if m:
            m.save()
        audit(request.business, request.user, "update", e, {"fields": list(d.keys() if hasattr(d, "keys") else [])})
        return Response(employee_dict(e, m))
