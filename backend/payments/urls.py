from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("payments", views.PaymentViewSet, basename="payment")
urlpatterns = router.urls + [
    path("debts/", views.DebtListView.as_view()),
    path("debts/repay/", views.RepayView.as_view()),
    path("debts/clients/<int:client_id>/statement/", views.StatementView.as_view()),
]
