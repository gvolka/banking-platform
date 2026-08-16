from django.urls import path

from users import views

urlpatterns = [
    path("auth/signup", views.SignUpView.as_view()),
]
