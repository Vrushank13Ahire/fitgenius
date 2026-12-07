import json
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .models import (
    ChatConversation,
    FitnessProfile,
    FoodLog,
    MealPlan,
    ProgressReport,
    User,
    WeightRecord,
    WorkoutLog,
    WorkoutPlan,
)
from .services.fitness_math import build_user_analytics, compute_nutrition_targets

EQUIPMENT_OPTIONS = [
    ("bodyweight", "Bodyweight Only"),
    ("dumbbells", "Dumbbells"),
    ("barbell", "Barbell & Plates"),
    ("kettlebells", "Kettlebells"),
    ("resistance_bands", "Resistance Bands"),
    ("pullup_bar", "Pull-up Bar"),
    ("bench", "Weight Bench"),
    ("cardio_machine", "Treadmill / Stationary Bike"),
    ("full_gym", "Full Commercial Gym"),
]


def _get_profile_or_none(user):
    try:
        return user.fitness_profile
    except FitnessProfile.DoesNotExist:
        return None


def home_view(request):
    if request.user.is_authenticated:
        profile = _get_profile_or_none(request.user)
        if profile and profile.onboarding_completed:
            return redirect("dashboard")
        return redirect("onboarding")
    return redirect("login")


@require_http_methods(["GET", "POST"])
def register_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip().lower()
        full_name = request.POST.get("full_name", "").strip()
        password = request.POST.get("password", "")
        confirm_password = request.POST.get("confirm_password", "")

        errors = []
        if not username or len(username) < 3:
            errors.append("Username must be at least 3 characters.")
        if not email or "@" not in email:
            errors.append("Please enter a valid email address.")
        if password != confirm_password:
            errors.append("Passwords do not match.")
        try:
            validate_password(password)
        except ValidationError as exc:
            errors.extend(exc.messages)

        if User.objects.filter(username__iexact=username).exists():
            errors.append("That username is already taken.")
        if User.objects.filter(email__iexact=email).exists():
            errors.append("An account with that email already exists.")

        if errors:
            return render(
                request,
                "coach/auth/register.html",
                {
                    "errors": errors,
                    "form_data": {
                        "username": username,
                        "email": email,
                        "full_name": full_name,
                    },
                },
            )

        try:
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password,
                full_name=full_name,
            )
        except IntegrityError:
            return render(
                request,
                "coach/auth/register.html",
                {"errors": ["Unable to create account with those credentials."]},
            )

        login(request, user)
        return redirect("onboarding")

    return render(request, "coach/auth/register.html")


@require_http_methods(["GET", "POST"])
def login_view(request):
    if request.user.is_authenticated:
        profile = _get_profile_or_none(request.user)
        if profile and profile.onboarding_completed:
            return redirect("dashboard")
        return redirect("onboarding")

    if request.method == "POST":
        identifier = request.POST.get("identifier", "").strip()
        password = request.POST.get("password", "")

        username_to_auth = identifier
        if "@" in identifier:
            matched = User.objects.filter(email__iexact=identifier).first()
            if matched:
                username_to_auth = matched.username

        user = authenticate(request, username=username_to_auth, password=password)
        if user is None:
            return render(
                request,
                "coach/auth/login.html",
                {
                    "error": "Invalid username/email or password.",
                    "identifier": identifier,
                },
            )

        login(request, user)
        profile = _get_profile_or_none(user)
        if profile and profile.onboarding_completed:
            return redirect("dashboard")
        return redirect("onboarding")

    return render(request, "coach/auth/login.html")


@require_http_methods(["POST"])
def logout_view(request):
    logout(request)
    return redirect("login")


def _save_profile_from_post(user, post_data) -> tuple:
    errors = []
    try:
        age = int(post_data.get("age", 0))
        if not (13 <= age <= 110):
            errors.append("Age must be between 13 and 110.")
    except (TypeError, ValueError):
        age = 0
        errors.append("Please provide a valid age.")

    try:
        height_cm = float(post_data.get("height_cm", 0))
        if not (90 <= height_cm <= 260):
            errors.append("Height must be between 90 and 260 cm.")
    except (TypeError, ValueError):
        height_cm = 0.0
        errors.append("Please provide a valid height in cm.")

    try:
        weight_kg = float(post_data.get("weight_kg", 0))
        if not (25 <= weight_kg <= 350):
            errors.append("Weight must be between 25 and 350 kg.")
    except (TypeError, ValueError):
        weight_kg = 0.0
        errors.append("Please provide a valid weight in kg.")

    target_weight_raw = post_data.get("target_weight_kg", "").strip()
    target_weight_kg = None
    if target_weight_raw:
        try:
            target_weight_kg = float(target_weight_raw)
            if not (25 <= target_weight_kg <= 350):
                errors.append("Target weight must be between 25 and 350 kg.")
        except ValueError:
            errors.append("Target weight must be a valid number.")

    gender = post_data.get("gender", "").strip()
    fitness_goal = post_data.get("fitness_goal", "general_fitness").strip()
    experience_level = post_data.get("experience_level", "beginner").strip()
    activity_level = post_data.get("activity_level", "moderate").strip()
    equipment = post_data.getlist("available_equipment")
    if not equipment:
        equipment = ["bodyweight"]
    dietary_preferences = post_data.get("dietary_preferences", "balanced").strip()
    allergies = post_data.get("allergies", "").strip()
    physical_limitations = post_data.get("physical_limitations", "").strip()

    if errors:
        return None, errors

    targets = compute_nutrition_targets(
        age=age,
        height_cm=height_cm,
        weight_kg=weight_kg,
        gender=gender,
        activity_level=activity_level,
        fitness_goal=fitness_goal,
    )

    profile, created = FitnessProfile.objects.update_or_create(
        user=user,
        defaults={
            "age": age,
            "height_cm": height_cm,
            "weight_kg": weight_kg,
            "target_weight_kg": target_weight_kg,
            "gender": gender,
            "fitness_goal": fitness_goal,
            "experience_level": experience_level,
            "activity_level": activity_level,
            "available_equipment": equipment,
            "dietary_preferences": dietary_preferences,
            "allergies": allergies,
            "physical_limitations": physical_limitations,
            "daily_calorie_target": targets["daily_calorie_target"],
            "protein_target_g": targets["protein_target_g"],
            "carbs_target_g": targets["carbs_target_g"],
            "fat_target_g": targets["fat_target_g"],
            "onboarding_completed": True,
        },
    )

    if created or not WeightRecord.objects.filter(user=user).exists():
        WeightRecord.objects.create(
            user=user,
            weight_kg=weight_kg,
            notes="Initial onboarding weight",
            recorded_date=timezone.localdate(),
        )

    return profile, []


@login_required
@require_http_methods(["GET", "POST"])
def onboarding_view(request):
    profile = _get_profile_or_none(request.user)
    if request.method == "POST":
        saved_profile, errors = _save_profile_from_post(request.user, request.POST)
        if errors:
            return render(
                request,
                "coach/onboarding.html",
                {
                    "errors": errors,
                    "profile": profile,
                    "equipment_options": EQUIPMENT_OPTIONS,
                    "goal_choices": FitnessProfile.GOAL_CHOICES,
                    "experience_choices": FitnessProfile.EXPERIENCE_CHOICES,
                    "activity_choices": FitnessProfile.ACTIVITY_CHOICES,
                    "diet_choices": FitnessProfile.DIET_CHOICES,
                    "gender_choices": FitnessProfile.GENDER_CHOICES,
                },
            )
        messages.success(
            request, "Fitness profile saved! Your personalized dashboard is ready."
        )
        return redirect("dashboard")

    return render(
        request,
        "coach/onboarding.html",
        {
            "profile": profile,
            "equipment_options": EQUIPMENT_OPTIONS,
            "goal_choices": FitnessProfile.GOAL_CHOICES,
            "experience_choices": FitnessProfile.EXPERIENCE_CHOICES,
            "activity_choices": FitnessProfile.ACTIVITY_CHOICES,
            "diet_choices": FitnessProfile.DIET_CHOICES,
            "gender_choices": FitnessProfile.GENDER_CHOICES,
        },
    )


@login_required
def dashboard_view(request):
    profile = _get_profile_or_none(request.user)
    if not profile or not profile.onboarding_completed:
        return redirect("onboarding")

    today = timezone.localdate()
    analytics = build_user_analytics(request.user, days=7)
    active_workout = (
        WorkoutPlan.objects.filter(user=request.user, is_active=True)
        .prefetch_related("days__exercises")
        .first()
    )
    active_meal = (
        MealPlan.objects.filter(user=request.user, is_active=True)
        .prefetch_related("meals")
        .first()
    )
    today_workouts = WorkoutLog.objects.filter(user=request.user, logged_date=today)[:6]
    today_foods = FoodLog.objects.filter(user=request.user, logged_date=today)[:6]

    today_workout_day = active_workout.days.first() if active_workout else None
    day_one_meals = (
        active_meal.meals.filter(day_number=1) if active_meal else []
    )

    calorie_pct = min(
        100,
        int(
            round(
                (analytics["today"]["calories_consumed"] / max(1, profile.daily_calorie_target))
                * 100
            )
        ),
    )

    return render(
        request,
        "coach/dashboard.html",
        {
            "active_nav": "dashboard",
            "page_title": "Dashboard",
            "profile": profile,
            "analytics": analytics,
            "analytics_json": json.dumps(analytics),
            "active_workout": active_workout,
            "today_workout_day": today_workout_day,
            "active_meal": active_meal,
            "day_one_meals": day_one_meals,
            "today_workouts": today_workouts,
            "today_foods": today_foods,
            "calorie_pct": calorie_pct,
        },
    )


@login_required
def workouts_view(request):
    profile = _get_profile_or_none(request.user)
    if not profile or not profile.onboarding_completed:
        return redirect("onboarding")

    workout_plans = (
        WorkoutPlan.objects.filter(user=request.user)
        .prefetch_related("days__exercises")
        .all()
    )
    active_plan = workout_plans.filter(is_active=True).first()
    recent_logs = WorkoutLog.objects.filter(user=request.user)[:20]

    return render(
        request,
        "coach/workouts.html",
        {
            "active_nav": "workouts",
            "page_title": "Workouts & Tracker",
            "profile": profile,
            "active_plan": active_plan,
            "workout_plans": workout_plans,
            "recent_logs": recent_logs,
        },
    )


@login_required
def meals_view(request):
    profile = _get_profile_or_none(request.user)
    if not profile or not profile.onboarding_completed:
        return redirect("onboarding")

    today = timezone.localdate()
    meal_plans = MealPlan.objects.filter(user=request.user).prefetch_related("meals").all()
    active_plan = meal_plans.filter(is_active=True).first()
    recent_logs = FoodLog.objects.filter(user=request.user)[:25]
    analytics = build_user_analytics(request.user, days=7)

    return render(
        request,
        "coach/meals.html",
        {
            "active_nav": "meals",
            "page_title": "Meals & Nutrition",
            "profile": profile,
            "active_plan": active_plan,
            "meal_plans": meal_plans,
            "recent_logs": recent_logs,
            "today_nutrition": analytics["today"],
            "today_date": today.isoformat(),
        },
    )


@login_required
def progress_view(request):
    profile = _get_profile_or_none(request.user)
    if not profile or not profile.onboarding_completed:
        return redirect("onboarding")

    analytics = build_user_analytics(request.user, days=14)
    weight_records = WeightRecord.objects.filter(user=request.user)[:30]
    reports = ProgressReport.objects.filter(user=request.user)[:10]

    return render(
        request,
        "coach/progress.html",
        {
            "active_nav": "progress",
            "page_title": "Progress & Analytics",
            "profile": profile,
            "analytics": analytics,
            "analytics_json": json.dumps(analytics),
            "weight_records": weight_records,
            "reports": reports,
        },
    )


@login_required
def assistant_view(request):
    profile = _get_profile_or_none(request.user)
    if not profile or not profile.onboarding_completed:
        return redirect("onboarding")

    conversations = ChatConversation.objects.filter(user=request.user).prefetch_related(
        "messages"
    )
    active_conv = conversations.first()

    return render(
        request,
        "coach/assistant.html",
        {
            "active_nav": "assistant",
            "page_title": "AI Fitness Coach",
            "profile": profile,
            "conversations": conversations,
            "active_conversation": active_conv,
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def profile_view(request):
    profile = _get_profile_or_none(request.user)
    if request.method == "POST":
        full_name = request.POST.get("full_name", "").strip()
        if full_name:
            request.user.full_name = full_name[:150]
            request.user.save(update_fields=["full_name", "updated_at"])

        saved_profile, errors = _save_profile_from_post(request.user, request.POST)
        if errors:
            return render(
                request,
                "coach/profile.html",
                {
                    "active_nav": "profile",
                    "page_title": "Fitness Profile",
                    "errors": errors,
                    "profile": profile,
                    "equipment_options": EQUIPMENT_OPTIONS,
                    "goal_choices": FitnessProfile.GOAL_CHOICES,
                    "experience_choices": FitnessProfile.EXPERIENCE_CHOICES,
                    "activity_choices": FitnessProfile.ACTIVITY_CHOICES,
                    "diet_choices": FitnessProfile.DIET_CHOICES,
                    "gender_choices": FitnessProfile.GENDER_CHOICES,
                },
            )
        messages.success(request, "Fitness profile updated and daily targets recalculated.")
        return redirect("profile")

    return render(
        request,
        "coach/profile.html",
        {
            "active_nav": "profile",
            "page_title": "Fitness Profile",
            "profile": profile,
            "equipment_options": EQUIPMENT_OPTIONS,
            "goal_choices": FitnessProfile.GOAL_CHOICES,
            "experience_choices": FitnessProfile.EXPERIENCE_CHOICES,
            "activity_choices": FitnessProfile.ACTIVITY_CHOICES,
            "diet_choices": FitnessProfile.DIET_CHOICES,
            "gender_choices": FitnessProfile.GENDER_CHOICES,
        },
    )
