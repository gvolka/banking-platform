from django.urls import path, register_converter

from ledger import admin_views, views


class Extension:
    regex = "pdf|csv"

    def to_python(self, value):
        return value

    def to_url(self, value):
        return value


register_converter(Extension, "extension")

urlpatterns = [
    path("accounts", views.MyAccountsView.as_view()),
    path("accounts/<uuid:pk>", views.MyAccountView.as_view()),
    path("accounts/<uuid:pk>/transactions", views.TransactionsView.as_view()),
    path(
        "accounts/<uuid:pk>/statements/<int:year>-<int:month>.<extension:extension>",
        views.StatementView.as_view(),
    ),
    path("me/export", views.ExportView.as_view()),
    path("admin/accounts", admin_views.AccountsView.as_view()),
    path("admin/reconciliation", admin_views.ReconciliationView.as_view()),
    path("admin/accounts/<uuid:pk>/freeze", admin_views.FreezeView.as_view()),
    path("admin/accounts/<uuid:pk>/unfreeze", admin_views.UnfreezeView.as_view()),
]
