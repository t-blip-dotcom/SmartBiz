from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("services", views.ServiceViewSet, basename="service")
router.register("service-categories", views.ServiceCategoryViewSet, basename="service-category")
urlpatterns = router.urls
