from django.urls import include, path

urlpatterns = [
    path("", include("ledgerly_common.health")),
    path("", include("ledgerly_common.docs")),
    path("internal/", include("ledger.internal_urls")),
]
