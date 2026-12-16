from django.urls import path

from . import views

urlpatterns = [
    path("health", views.health_view),
    path("auth/session", views.session_view),
    path("auth/login", views.login_view),
    path("auth/logout", views.logout_view),
    path("balance", views.balance_view),
    path("leave-requests", views.requests_view),
    path("leave-requests/preview", views.preview_view),
    path("leave-requests/<int:pk>", views.request_view),
    path("leave-requests/<int:pk>/approve", views.approve_view),
    path("leave-requests/<int:pk>/reject", views.reject_view),
    path("leave-requests/<int:pk>/cancel", views.cancel_view),
    path("leave-requests/<int:pk>/read", views.read_view),
]
