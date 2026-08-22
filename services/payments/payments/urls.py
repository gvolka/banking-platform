from django.urls import path

from payments import views

urlpatterns = [
    path("transfers", views.TransfersView.as_view()),
    path("payments", views.PaymentsView.as_view()),
    path("payments/<uuid:pk>", views.PaymentView.as_view()),
    path("payees", views.PayeesView.as_view()),
    path("payees/check", views.CheckPayeeView.as_view()),
    path("payees/<uuid:pk>", views.PayeeView.as_view()),
]
