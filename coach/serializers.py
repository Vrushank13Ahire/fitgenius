from rest_framework import serializers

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


class UserSerializer(serializers.ModelSerializer):
    display_name = serializers.CharField(source="get_display_name", read_only=True)

    class Meta:
        model = User
        fields = ["id", "username", "email", "full_name", "display_name", "date_joined"]
        read_only_fields = ["id", "date_joined"]


class FitnessProfileSerializer(serializers.ModelSerializer):
    bmi = serializers.FloatField(read_only=True)

    class Meta:
        model = FitnessProfile
        fields = [
            "id",
            "age",
            "height_cm",
            "weight_kg",
            "target_weight_kg",
            "gender",
            "fitness_goal",
            "experience_level",
            "activity_level",
            "available_equipment",
            "dietary_preferences",
            "allergies",
            "physical_limitations",
            "daily_calorie_target",
            "protein_target_g",
            "carbs_target_g",
            "fat_target_g",
            "bmi",
            "onboarding_completed",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "daily_calorie_target",
            "protein_target_g",
            "carbs_target_g",
            "fat_target_g",
            "bmi",
            "created_at",
            "updated_at",
        ]


class ExerciseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Exercise
        fields = [
            "id",
            "order",
            "name",
            "muscle_group",
            "sets",
            "reps",
            "rest_seconds",
            "equipment",
            "instructions",
        ]


class WorkoutDaySerializer(serializers.ModelSerializer):
    exercises = ExerciseSerializer(many=True, read_only=True)

    class Meta:
        model = WorkoutDay
        fields = [
            "id",
            "day_number",
            "day_name",
            "focus_area",
            "estimated_duration_min",
            "notes",
            "exercises",
        ]


class WorkoutPlanSerializer(serializers.ModelSerializer):
    days = WorkoutDaySerializer(many=True, read_only=True)

    class Meta:
        model = WorkoutPlan
        fields = [
            "id",
            "title",
            "goal",
            "experience_level",
            "duration_weeks",
            "days_per_week",
            "summary",
            "safety_notes",
            "is_active",
            "generated_by_ai",
            "created_at",
            "days",
        ]


class WorkoutLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkoutLog
        fields = [
            "id",
            "exercise",
            "workout_day",
            "exercise_name",
            "sets_completed",
            "reps_completed",
            "weight_used_kg",
            "duration_minutes",
            "calories_burned",
            "notes",
            "logged_date",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class MealSerializer(serializers.ModelSerializer):
    meal_type_display = serializers.CharField(
        source="get_meal_type_display", read_only=True
    )

    class Meta:
        model = Meal
        fields = [
            "id",
            "day_number",
            "meal_type",
            "meal_type_display",
            "name",
            "description",
            "calories",
            "protein_g",
            "carbs_g",
            "fat_g",
            "fiber_g",
            "ingredients",
            "prep_time_min",
        ]


class MealPlanSerializer(serializers.ModelSerializer):
    meals = MealSerializer(many=True, read_only=True)

    class Meta:
        model = MealPlan
        fields = [
            "id",
            "title",
            "daily_calories",
            "protein_g",
            "carbs_g",
            "fat_g",
            "dietary_preference",
            "summary",
            "safety_notes",
            "is_active",
            "generated_by_ai",
            "created_at",
            "meals",
        ]


class FoodLogSerializer(serializers.ModelSerializer):
    meal_type_display = serializers.CharField(
        source="get_meal_type_display", read_only=True
    )

    class Meta:
        model = FoodLog
        fields = [
            "id",
            "meal",
            "food_name",
            "meal_type",
            "meal_type_display",
            "calories",
            "protein_g",
            "carbs_g",
            "fat_g",
            "serving_size",
            "notes",
            "logged_date",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class WeightRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = WeightRecord
        fields = [
            "id",
            "weight_kg",
            "body_fat_pct",
            "notes",
            "recorded_date",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class ProgressReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProgressReport
        fields = [
            "id",
            "title",
            "period_start",
            "period_end",
            "workouts_completed",
            "total_workout_minutes",
            "total_calories_burned",
            "avg_daily_calories_consumed",
            "weight_change_kg",
            "summary",
            "recommendations",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class ChatMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatMessage
        fields = ["id", "role", "content", "tool_calls", "created_at"]


class ChatConversationSerializer(serializers.ModelSerializer):
    messages = ChatMessageSerializer(many=True, read_only=True)

    class Meta:
        model = ChatConversation
        fields = ["id", "title", "created_at", "updated_at", "messages"]
