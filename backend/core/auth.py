from rest_framework_simplejwt.authentication import JWTAuthentication


class TenantJWTAuthentication(JWTAuthentication):
    """After JWT auth, attach the user's business, membership and employee profile to the request."""

    def authenticate(self, request):
        result = super().authenticate(request)
        if result is not None:
            from businesses.models import Employee, Membership
            user = result[0]
            m = (Membership.objects.select_related("business", "business__settings")
                 .filter(user=user, is_active=True).first())
            request.membership = m
            request.business = m.business if m else None
            request.employee = Employee.objects.filter(business=m.business, user=user).first() if m else None
        return result
