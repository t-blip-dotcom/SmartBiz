from rest_framework.permissions import BasePermission

PERMISSIONS = {
    "manage_settings": "Change business settings and policies",
    "manage_staff": "Add and manage employees and their permissions",
    "manage_services": "Add and edit services and prices",
    "manage_clients": "View and edit the client database",
    "manage_bookings": "See all appointments; create, confirm, reschedule and cancel them",
    "register_walkins": "Register walk-in clients",
    "record_payments": "Record and verify payments and debt repayments",
    "view_finances": "See payments, debts and the financial dashboard",
    "manage_expenses": "Record expenses and upload receipts",
    "view_insights": "See business insights and analytics",
    "view_reports": "Generate and export reports",
}
MANAGER_DEFAULT = [p for p in PERMISSIONS if p not in ("manage_settings", "manage_staff")]
EMPLOYEE_DEFAULT = []   # employees can always see and progress their own appointments


def effective_permissions(membership):
    return list(PERMISSIONS) if membership.role == "owner" else list(membership.permissions)


def has_perm(membership, code):
    return membership.role == "owner" or code in membership.permissions


class MemberPerm(BasePermission):
    """
    Requires a logged-in user with an active business membership. If the view defines
    `required_perms = {"action": "code", "*": "code"}`, that permission is checked too.
    A value may be None (any member) or a tuple of codes (any one of them).
    """

    def has_permission(self, request, view):
        m = getattr(request, "membership", None)
        if not (request.user and request.user.is_authenticated and m):
            return False
        perms = getattr(view, "required_perms", None)
        if perms is None:
            return True
        code = perms.get(getattr(view, "action", None), perms.get("*"))
        if code is None:
            return True
        codes = code if isinstance(code, (tuple, list)) else (code,)
        return any(has_perm(m, c) for c in codes)
