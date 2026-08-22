from django.urls import path

from kyc import views

urlpatterns = [path("customers/<uuid:user_id>/name-match", views.NameMatchView.as_view())]
