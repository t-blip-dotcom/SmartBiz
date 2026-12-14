from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils.text import slugify
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from businesses.models import Business, BusinessSettings, Employee, Membership
from catalog.models import ServiceCategory
from core.exceptions import DomainError
from core.permissions import PERMISSIONS, effective_permissions
from expenses.models import ExpenseCategory

from .models import User

DEFAULT_EXPENSE_CATEGORIES = [
    "Rent", "Electricity and water", "Supplies and products", "Employee salaries",
    "Transport", "Internet and communication", "Equipment maintenance", "Other expenses",
]
DEFAULT_SERVICE_CATEGORIES = ["Hair", "Nails", "Barber", "Beauty"]


class LoginThrottle(AnonRateThrottle):
    scope = "login"


class LoginView(TokenObtainPairView):
    throttle_classes = [LoginThrottle]
    authentication_classes = []
    permission_classes = [AllowAny]


def me_payload(request):
    m = request.membership
    return {
        "user": {"id": request.user.id, "email": request.user.email, "full_name": request.user.full_name},
        "business": {"id": m.business.id, "name": m.business.name, "slug": m.business.slug},
        "role": m.role,
        "permissions": effective_permissions(m),
        "employee_id": request.employee.id if request.employee else None,
        "all_permissions": PERMISSIONS,
    }


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not getattr(request, "membership", None):
            return Response({"detail": "This account has no active business."}, status=403)
        return Response(me_payload(request))


class RegisterView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [LoginThrottle]

    @transaction.atomic
    def post(self, request):
        d = request.data
        business_name = (d.get("business_name") or "").strip()
        full_name = (d.get("full_name") or "").strip()
        email = (d.get("email") or "").strip().lower()
        password = d.get("password") or ""
        if not (business_name and full_name and email and password):
            raise DomainError("Business name, your name, email and password are required.")
        if User.objects.filter(email=email).exists():
            raise DomainError("An account with this email already exists.")
        try:
            validate_password(password)
        except DjangoValidationError as e:
            raise DomainError(" ".join(e.messages))

        first, _, last = full_name.partition(" ")
        user = User.objects.create_user(email=email, password=password, first_name=first, last_name=last,
                                        phone=d.get("phone", ""))
        base = slugify(business_name) or "business"
        slug, n = base, 1
        while Business.objects.filter(slug=slug).exists():
            n += 1
            slug = f"{base}-{n}"
        business = Business.objects.create(name=business_name, slug=slug, phone=d.get("phone", ""),
                                           location=d.get("location", ""), email=email)
        BusinessSettings.objects.create(business=business)
        Membership.objects.create(business=business, user=user, role="owner")
        Employee.objects.create(business=business, user=user, name=full_name, phone=d.get("phone", ""))
        ExpenseCategory.objects.bulk_create(
            [ExpenseCategory(business=business, name=n) for n in DEFAULT_EXPENSE_CATEGORIES])
        ServiceCategory.objects.bulk_create(
            [ServiceCategory(business=business, name=n) for n in DEFAULT_SERVICE_CATEGORIES])
        refresh = RefreshToken.for_user(user)
        return Response({"refresh": str(refresh), "access": str(refresh.access_token), "slug": slug}, status=201)
