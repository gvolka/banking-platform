from django.urls import path

from users import views

urlpatterns = [
    path("auth/signup", views.SignUpView.as_view()),
    path("auth/login", views.LoginView.as_view()),
    path("auth/login/mfa", views.MfaLoginView.as_view()),
    path("auth/step-up", views.StepUpView.as_view()),
    path("auth/refresh", views.RefreshView.as_view()),
    path("auth/logout", views.LogoutView.as_view()),
    path("auth/password/forgot", views.ForgotPasswordView.as_view()),
    path("auth/password/reset", views.ResetPasswordView.as_view()),
    path("auth/password/change", views.ChangePasswordView.as_view()),
    path("me", views.MeView.as_view()),
    path("me/mfa/enrol", views.EnrolMfaView.as_view()),
    path("me/mfa/confirm", views.ConfirmMfaView.as_view()),
    path("me/mfa/disable", views.DisableMfaView.as_view()),
]
