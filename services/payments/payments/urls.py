from django.urls import path

from payments import views

urlpatterns = [
    path("payees", views.PayeesView.as_view()),
    path("payees/check", views.CheckPayeeView.as_view()),
    path("payees/<uuid:pk>", views.PayeeView.as_view()),
]
