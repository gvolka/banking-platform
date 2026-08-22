from django.urls import path

from ledger import views

urlpatterns = [
    path("accounts", views.MyAccountsView.as_view()),
    path("accounts/<uuid:pk>", views.MyAccountView.as_view()),
    path("accounts/<uuid:pk>/transactions", views.TransactionsView.as_view()),
]
