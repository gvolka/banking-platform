from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView

urlpatterns = [
    path("", include("ledgerly_common.health")),
    path("schema", SpectacularAPIView.as_view(), name="schema"),
]
