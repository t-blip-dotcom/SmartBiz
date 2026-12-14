from rest_framework import viewsets

from core.audit import audit
from core.mixins import TenantMixin

from .models import Service, ServiceCategory
from .serializers import ServiceCategorySerializer, ServiceSerializer


class ServiceViewSet(TenantMixin, viewsets.ModelViewSet):
    queryset = Service.objects.select_related("category").prefetch_related("employees")
    serializer_class = ServiceSerializer
    required_perms = {"list": None, "retrieve": None, "*": "manage_services"}
    http_method_names = ["get", "post", "patch", "head", "options"]   # no delete: deactivate instead

    def perform_update(self, serializer):
        old_price = serializer.instance.price
        obj = serializer.save()
        # Appointments keep their own price snapshot, so changing a price never rewrites history.
        audit(self.request.business, self.request.user, "update", obj,
              {"old_price": str(old_price), "new_price": str(obj.price)})


class ServiceCategoryViewSet(TenantMixin, viewsets.ModelViewSet):
    queryset = ServiceCategory.objects.all()
    serializer_class = ServiceCategorySerializer
    required_perms = {"list": None, "retrieve": None, "*": "manage_services"}
