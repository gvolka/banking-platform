from django.urls import include, path

urlpatterns = [
    path("", include("ledgerly_common.health")),
    path("", include("ledgerly_common.metrics")),
    path("", include("ledgerly_common.docs")),
    path("v1/", include("ledgerly_common.audit.api")),
    path("v1/", include("ledger.urls")),
    path("internal/", include("ledger.internal_urls")),
]
