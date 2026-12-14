from django.urls import path
from rest_framework.routers import DefaultRouter

from . import public, views

router = DefaultRouter()
router.register("appointments", views.AppointmentViewSet, basename="appointment")

urlpatterns = router.urls + [
    path("public/<slug:slug>/", public.PublicBusinessView.as_view()),
    path("public/<slug:slug>/slots/", public.PublicSlotsView.as_view()),
    path("public/<slug:slug>/book/", public.PublicBookView.as_view()),
    path("public/<slug:slug>/booking/<uuid:ref>/", public.PublicBookingView.as_view()),
    path("public/<slug:slug>/booking/<uuid:ref>/pay/", public.PublicPayView.as_view()),
]
