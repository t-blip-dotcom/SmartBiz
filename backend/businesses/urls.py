from django.urls import path

from . import views

urlpatterns = [
    path("business/", views.BusinessProfileView.as_view()),
    path("business/settings/", views.SettingsView.as_view()),
    path("employees/", views.EmployeeViewSet.as_view({"get": "list", "post": "create"})),
    path("employees/<int:pk>/", views.EmployeeViewSet.as_view({"get": "retrieve", "patch": "partial_update"})),
]
