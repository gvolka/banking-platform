from django.urls import path

from ledger import admin_views, views

urlpatterns = [
    path("accounts", views.MyAccountsView.as_view()),
    path("accounts/<uuid:pk>", views.MyAccountView.as_view()),
    path("accounts/<uuid:pk>/transactions", views.TransactionsView.as_view()),
    path("admin/accounts", admin_views.AccountsView.as_view()),
    path("admin/accounts/<uuid:pk>/freeze", admin_views.FreezeView.as_view()),
    path("admin/accounts/<uuid:pk>/unfreeze", admin_views.UnfreezeView.as_view()),
]
