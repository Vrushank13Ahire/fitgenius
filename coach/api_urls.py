from django.urls import path

from . import api_views

urlpatterns = [
    path("dashboard/", api_views.DashboardSummaryAPIView.as_view(), name="api_dashboard"),
    path("profile/", api_views.FitnessProfileAPIView.as_view(), name="api_profile"),
    path("workouts/plans/", api_views.WorkoutPlanListAPIView.as_view(), name="api_workout_plans"),
    path("workouts/plans/generate/", api_views.GenerateWorkoutPlanAPIView.as_view(), name="api_generate_workout_plan"),
    path("workouts/plans/<int:pk>/activate/", api_views.ActivateWorkoutPlanAPIView.as_view(), name="api_activate_workout_plan"),
    path("workouts/logs/", api_views.WorkoutLogListCreateAPIView.as_view(), name="api_workout_logs"),
    path("workouts/logs/<int:pk>/", api_views.WorkoutLogDeleteAPIView.as_view(), name="api_delete_workout_log"),
    path("meals/plans/", api_views.MealPlanListAPIView.as_view(), name="api_meal_plans"),
    path("meals/plans/generate/", api_views.GenerateMealPlanAPIView.as_view(), name="api_generate_meal_plan"),
    path("meals/plans/<int:pk>/activate/", api_views.ActivateMealPlanAPIView.as_view(), name="api_activate_meal_plan"),
    path("meals/logs/", api_views.FoodLogListCreateAPIView.as_view(), name="api_food_logs"),
    path("meals/logs/<int:pk>/", api_views.FoodLogDeleteAPIView.as_view(), name="api_delete_food_log"),
    path("progress/weights/", api_views.WeightRecordListCreateAPIView.as_view(), name="api_weights"),
    path("progress/weights/<int:pk>/", api_views.WeightRecordDeleteAPIView.as_view(), name="api_delete_weight"),
    path("progress/analytics/", api_views.ProgressAnalyticsAPIView.as_view(), name="api_analytics"),
    path("progress/reports/", api_views.ProgressReportListCreateAPIView.as_view(), name="api_reports"),
    path("assistant/conversations/", api_views.ConversationListCreateAPIView.as_view(), name="api_conversations"),
    path("assistant/conversations/<int:pk>/", api_views.ConversationDetailAPIView.as_view(), name="api_conversation_detail"),
    path("assistant/conversations/<int:pk>/chat/", api_views.AssistantChatAPIView.as_view(), name="api_assistant_chat"),
]
