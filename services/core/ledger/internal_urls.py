from django.urls import path

from ledger import internal_views as views

urlpatterns = [
    path("accounts", views.AccountsView.as_view()),
    path("accounts/system", views.SystemAccountView.as_view()),
    path("accounts/<uuid:pk>", views.AccountView.as_view()),
    path(
        "accounts/by-number/<str:sort_code>/<str:account_number>",
        views.FindAccountView.as_view(),
    ),
    path("holds", views.HoldsView.as_view()),
    path("holds/<uuid:pk>/release", views.ReleaseHoldView.as_view()),
    path("journals", views.JournalsView.as_view()),
    path("journals/<uuid:pk>", views.JournalView.as_view()),
    path("journals/<uuid:pk>/reverse", views.ReverseJournalView.as_view()),
]
