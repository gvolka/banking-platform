from django.urls import path

from kyc import admin_views, views

urlpatterns = [
    path("me/kyc", views.KycView.as_view()),
    path("me/export", views.ExportView.as_view()),
    path("admin/customers", admin_views.CustomersView.as_view()),
    path("admin/customers/<uuid:pk>", admin_views.CustomerView.as_view()),
    path("admin/customers/<uuid:pk>/approve", admin_views.ApproveView.as_view()),
    path("admin/customers/<uuid:pk>/reject", admin_views.RejectView.as_view()),
]
