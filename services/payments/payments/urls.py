from django.urls import path

from payments import admin_views, views

urlpatterns = [
    path("transfers", views.TransfersView.as_view()),
    path("payments", views.PaymentsView.as_view()),
    path("payments/<uuid:pk>", views.PaymentView.as_view()),
    path("me/export", views.ExportView.as_view()),
    path("admin/payments", admin_views.PaymentsView.as_view()),
    path("admin/payments/<uuid:pk>", admin_views.PaymentView.as_view()),
    path("admin/payments/<uuid:pk>/approve", admin_views.ApproveView.as_view()),
    path("admin/payments/<uuid:pk>/reject", admin_views.RejectView.as_view()),
    path("admin/payments/<uuid:pk>/reverse", admin_views.ReverseView.as_view()),
    path("standing-orders", views.StandingOrdersView.as_view()),
    path("standing-orders/<uuid:pk>", views.StandingOrderView.as_view()),
    path("topups", views.TopUpsView.as_view()),
    path("topups/<uuid:pk>", views.TopUpView.as_view()),
    path("webhooks/stripe", views.StripeWebhookView.as_view()),
    path("fx/quotes", views.FxQuotesView.as_view()),
    path("fx/exchanges", views.FxExchangesView.as_view()),
    path("payees", views.PayeesView.as_view()),
    path("payees/check", views.CheckPayeeView.as_view()),
    path("payees/<uuid:pk>", views.PayeeView.as_view()),
]
