from django.urls import path

from . import views

urlpatterns = [path("reports/<str:name>/", views.ReportView.as_view())]
