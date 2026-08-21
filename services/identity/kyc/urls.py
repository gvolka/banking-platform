from django.urls import path

from kyc import views

urlpatterns = [path("me/kyc", views.KycView.as_view())]
