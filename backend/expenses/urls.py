from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("expenses", views.ExpenseViewSet, basename="expense")
router.register("expense-categories", views.ExpenseCategoryViewSet, basename="expense-category")
router.register("receipts", views.ReceiptViewSet, basename="receipt")
urlpatterns = router.urls
