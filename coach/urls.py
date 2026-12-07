from django.urls import path

from . import views

urlpatterns = [
    path("", views.home_view, name="home"),
    path("register/", views.register_view, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("onboarding/", views.onboarding_view, name="onboarding"),
    path("dashboard/", views.dashboard_view, name="dashboard"),
    path("workouts/", views.workouts_view, name="workouts"),
    path("meals/", views.meals_view, name="meals"),
    path("progress/", views.progress_view, name="progress"),
    path("assistant/", views.assistant_view, name="assistant"),
    path("profile/", views.profile_view, name="profile"),
]
