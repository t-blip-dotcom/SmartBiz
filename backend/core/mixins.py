from rest_framework import serializers


class TenantMixin:
    """Scopes a viewset to the caller's business and stamps new rows with it."""

    def get_queryset(self):
        return super().get_queryset().filter(business=self.request.business)

    def perform_create(self, serializer):
        serializer.save(business=self.request.business)


class TenantPK(serializers.PrimaryKeyRelatedField):
    """Foreign-key field that only accepts rows belonging to the caller's business."""

    def get_queryset(self):
        qs = super().get_queryset()
        req = self.context.get("request")
        biz = getattr(req, "business", None)
        return qs.filter(business=biz) if biz else qs.none()
