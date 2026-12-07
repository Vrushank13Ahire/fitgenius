from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (
    ChatConversation,
    ChatMessage,
    Exercise,
    FitnessProfile,
    FoodLog,
    Meal,
    MealPlan,
    ProgressReport,
    User,
    WeightRecord,
    WorkoutDay,
    WorkoutLog,
    WorkoutPlan,
)

admin.site.register(User, UserAdmin)
admin.site.register(FitnessProfile)
admin.site.register(WorkoutPlan)
admin.site.register(WorkoutDay)
admin.site.register(Exercise)
admin.site.register(WorkoutLog)
admin.site.register(MealPlan)
admin.site.register(Meal)
admin.site.register(FoodLog)
admin.site.register(WeightRecord)
admin.site.register(ProgressReport)
admin.site.register(ChatConversation)
admin.site.register(ChatMessage)
