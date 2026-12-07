import contextvars
from datetime import date, timedelta
from typing import Optional

from asgiref.sync import sync_to_async
from django.utils import timezone

from coach.models import (
    FitnessProfile,
    FoodLog,
    MealPlan,
    ProgressReport,
    User,
    WeightRecord,
    WorkoutLog,
    WorkoutPlan,
)
from coach.services.fitness_math import build_user_analytics, compute_nutrition_targets
from coach.services.plan_generator import (
    generate_meal_plan_for_user,
    generate_workout_plan_for_user,
)

# Strictly populated by the authenticated Django backend before running FitGeniusAgent.
# Tools never accept a user_id parameter from the LLM or frontend.
_current_user_id: contextvars.ContextVar[Optional[int]] = contextvars.ContextVar(
    "fitgenius_current_user_id", default=None
)
_tool_audit_log: contextvars.ContextVar[Optional[list]] = contextvars.ContextVar(
    "fitgenius_tool_audit_log", default=None
)


def set_agent_user_context(user_id: int) -> tuple:
    t1 = _current_user_id.set(user_id)
    t2 = _tool_audit_log.set([])
    return t1, t2


def reset_agent_user_context(tokens: tuple) -> None:
    t1, t2 = tokens
    _current_user_id.reset(t1)
    _tool_audit_log.reset(t2)


def get_tool_audit_log() -> list:
    log = _tool_audit_log.get()
    return list(log) if log is not None else []


def _record_tool_call(tool_name: str, summary: str) -> None:
    log = _tool_audit_log.get()
    if log is not None:
        log.append({"tool": tool_name, "summary": summary})


def _require_user() -> User:
    uid = _current_user_id.get()
    if not uid:
        raise PermissionError("Authenticated user context is required.")
    return User.objects.get(pk=uid)


# --- Synchronous Django ORM helpers ---

def _sync_get_user_fitness_profile() -> dict:
    user = _require_user()
    profile = getattr(user, "fitness_profile", None)
    if not profile:
        return {
            "status": "no_profile",
            "username": user.username,
            "display_name": user.get_display_name(),
            "message": "User has not completed fitness onboarding yet.",
        }
    return {
        "status": "ok",
        "username": user.username,
        "display_name": user.get_display_name(),
        "age": profile.age,
        "height_cm": profile.height_cm,
        "weight_kg": profile.weight_kg,
        "target_weight_kg": profile.target_weight_kg,
        "bmi": profile.bmi,
        "gender": profile.gender or "not_specified",
        "fitness_goal": profile.get_fitness_goal_display(),
        "experience_level": profile.get_experience_level_display(),
        "activity_level": profile.get_activity_level_display(),
        "available_equipment": profile.available_equipment,
        "dietary_preferences": profile.get_dietary_preferences_display(),
        "allergies": profile.allergies or "None",
        "physical_limitations": profile.physical_limitations or "None",
        "daily_calorie_target": profile.daily_calorie_target,
        "protein_target_g": profile.protein_target_g,
        "carbs_target_g": profile.carbs_target_g,
        "fat_target_g": profile.fat_target_g,
    }


def _sync_generate_workout_plan(days_per_week: int, duration_weeks: int, custom_focus: str) -> dict:
    user = _require_user()
    plan = generate_workout_plan_for_user(
        user,
        days_per_week=days_per_week,
        duration_weeks=duration_weeks,
        custom_focus=custom_focus,
    )
    days_summary = [
        {
            "day_number": d.day_number,
            "day_name": d.day_name,
            "focus_area": d.focus_area,
            "exercises_count": d.exercises.count(),
            "exercises": [
                f"{ex.name} ({ex.sets}x{ex.reps}, rest {ex.rest_seconds}s)"
                for ex in d.exercises.all()
            ],
        }
        for d in plan.days.prefetch_related("exercises").all()
    ]
    return {
        "status": "saved",
        "workout_plan_id": plan.id,
        "title": plan.title,
        "days_per_week": plan.days_per_week,
        "duration_weeks": plan.duration_weeks,
        "summary": plan.summary,
        "safety_notes": plan.safety_notes,
        "days": days_summary,
    }


def _sync_generate_meal_plan(days_count: int, custom_notes: str) -> dict:
    user = _require_user()
    plan = generate_meal_plan_for_user(
        user,
        days_count=days_count,
        custom_notes=custom_notes,
    )
    meals_summary = [
        {
            "day_number": m.day_number,
            "meal_type": m.meal_type,
            "name": m.name,
            "calories": m.calories,
            "protein_g": m.protein_g,
            "carbs_g": m.carbs_g,
            "fat_g": m.fat_g,
        }
        for m in plan.meals.all()
    ]
    return {
        "status": "saved",
        "meal_plan_id": plan.id,
        "title": plan.title,
        "daily_calories": plan.daily_calories,
        "macros_target": {
            "protein_g": plan.protein_g,
            "carbs_g": plan.carbs_g,
            "fat_g": plan.fat_g,
        },
        "summary": plan.summary,
        "safety_notes": plan.safety_notes,
        "meals": meals_summary,
    }


def _sync_get_saved_plans() -> dict:
    user = _require_user()
    active_workout = (
        WorkoutPlan.objects.filter(user=user, is_active=True)
        .prefetch_related("days__exercises")
        .first()
    )
    active_meal = (
        MealPlan.objects.filter(user=user, is_active=True)
        .prefetch_related("meals")
        .first()
    )

    workout_data = None
    if active_workout:
        workout_data = {
            "id": active_workout.id,
            "title": active_workout.title,
            "days_per_week": active_workout.days_per_week,
            "duration_weeks": active_workout.duration_weeks,
            "summary": active_workout.summary,
            "days": [
                {
                    "day_number": d.day_number,
                    "day_name": d.day_name,
                    "focus_area": d.focus_area,
                    "exercises": [
                        {
                            "name": e.name,
                            "sets": e.sets,
                            "reps": e.reps,
                            "rest_seconds": e.rest_seconds,
                        }
                        for e in d.exercises.all()
                    ],
                }
                for d in active_workout.days.all()
            ],
        }

    meal_data = None
    if active_meal:
        meal_data = {
            "id": active_meal.id,
            "title": active_meal.title,
            "daily_calories": active_meal.daily_calories,
            "summary": active_meal.summary,
            "meals": [
                {
                    "day_number": m.day_number,
                    "meal_type": m.meal_type,
                    "name": m.name,
                    "calories": m.calories,
                    "protein_g": m.protein_g,
                    "carbs_g": m.carbs_g,
                    "fat_g": m.fat_g,
                }
                for m in active_meal.meals.all()
            ],
        }

    return {
        "active_workout_plan": workout_data,
        "active_meal_plan": meal_data,
        "total_workout_plans": WorkoutPlan.objects.filter(user=user).count(),
        "total_meal_plans": MealPlan.objects.filter(user=user).count(),
    }


def _sync_log_workout(
    exercise_name: str,
    sets_completed: int,
    reps_completed: str,
    duration_minutes: int,
    calories_burned: int,
    weight_used_kg: Optional[float],
    notes: str,
) -> dict:
    user = _require_user()
    log = WorkoutLog.objects.create(
        user=user,
        exercise_name=exercise_name[:160],
        sets_completed=max(1, int(sets_completed)),
        reps_completed=str(reps_completed)[:50],
        weight_used_kg=weight_used_kg,
        duration_minutes=max(1, int(duration_minutes)),
        calories_burned=max(0, int(calories_burned)),
        notes=notes[:1000],
        logged_date=timezone.localdate(),
    )
    return {
        "status": "logged",
        "workout_log_id": log.id,
        "exercise_name": log.exercise_name,
        "sets_completed": log.sets_completed,
        "reps_completed": log.reps_completed,
        "duration_minutes": log.duration_minutes,
        "calories_burned": log.calories_burned,
        "logged_date": str(log.logged_date),
    }


def _sync_log_food(
    food_name: str,
    meal_type: str,
    calories: int,
    protein_g: float,
    carbs_g: float,
    fat_g: float,
    serving_size: str,
) -> dict:
    user = _require_user()
    mtype = meal_type.lower().strip()
    if mtype not in ("breakfast", "lunch", "dinner", "snack"):
        mtype = "snack"
    entry = FoodLog.objects.create(
        user=user,
        food_name=food_name[:180],
        meal_type=mtype,
        calories=max(0, int(calories)),
        protein_g=max(0.0, float(protein_g)),
        carbs_g=max(0.0, float(carbs_g)),
        fat_g=max(0.0, float(fat_g)),
        serving_size=serving_size[:100] or "1 serving",
        logged_date=timezone.localdate(),
    )
    return {
        "status": "logged",
        "food_log_id": entry.id,
        "food_name": entry.food_name,
        "meal_type": entry.meal_type,
        "calories": entry.calories,
        "protein_g": entry.protein_g,
        "carbs_g": entry.carbs_g,
        "fat_g": entry.fat_g,
        "logged_date": str(entry.logged_date),
    }


def _sync_update_weight_record(
    weight_kg: float,
    body_fat_pct: Optional[float],
    notes: str,
) -> dict:
    user = _require_user()
    weight_val = round(float(weight_kg), 2)
    record = WeightRecord.objects.create(
        user=user,
        weight_kg=weight_val,
        body_fat_pct=body_fat_pct,
        notes=notes[:1000],
        recorded_date=timezone.localdate(),
    )
    profile = getattr(user, "fitness_profile", None)
    if profile:
        profile.weight_kg = weight_val
        targets = compute_nutrition_targets(
            age=profile.age,
            height_cm=profile.height_cm,
            weight_kg=weight_val,
            gender=profile.gender,
            activity_level=profile.activity_level,
            fitness_goal=profile.fitness_goal,
        )
        profile.daily_calorie_target = targets["daily_calorie_target"]
        profile.protein_target_g = targets["protein_target_g"]
        profile.carbs_target_g = targets["carbs_target_g"]
        profile.fat_target_g = targets["fat_target_g"]
        profile.save()

    return {
        "status": "recorded",
        "weight_record_id": record.id,
        "weight_kg": record.weight_kg,
        "body_fat_pct": record.body_fat_pct,
        "recorded_date": str(record.recorded_date),
    }


def _sync_get_fitness_progress(days: int = 7) -> dict:
    user = _require_user()
    days = max(1, min(90, int(days)))
    analytics = build_user_analytics(user, days=days)
    recent_reports = [
        {
            "id": r.id,
            "title": r.title,
            "period_start": str(r.period_start),
            "period_end": str(r.period_end),
            "workouts_completed": r.workouts_completed,
            "weight_change_kg": r.weight_change_kg,
            "summary": r.summary,
        }
        for r in ProgressReport.objects.filter(user=user)[:5]
    ]
    return {
        "analytics": analytics,
        "recent_reports": recent_reports,
    }


def _sync_create_progress_report(days: int = 7) -> dict:
    user = _require_user()
    days = max(1, min(90, int(days)))
    analytics = build_user_analytics(user, days=days)
    today = timezone.localdate()
    start_date = today - timedelta(days=days - 1)
    summary_data = analytics["period_summary"]

    summary_text = (
        f"Over the last {days} days ({start_date} to {today}), you completed "
        f"{summary_data['workouts_completed']} logged exercises totaling "
        f"{summary_data['total_minutes']} minutes and {summary_data['total_burned']} kcal burned. "
        f"Average daily intake on logged days was {summary_data['avg_calories_consumed']} kcal."
    )
    recs = (
        "Maintain consistent hydration, aim for progressive overload on key movements, "
        "and log meals daily for accurate calorie feedback."
    )
    report = ProgressReport.objects.create(
        user=user,
        title=f"{days}-Day Fitness Progress Report ({today.strftime('%b %d, %Y')})",
        period_start=start_date,
        period_end=today,
        workouts_completed=summary_data["workouts_completed"],
        total_workout_minutes=summary_data["total_minutes"],
        total_calories_burned=summary_data["total_burned"],
        avg_daily_calories_consumed=summary_data["avg_calories_consumed"],
        weight_change_kg=summary_data["weight_change_kg"],
        summary=summary_text,
        recommendations=recs,
    )
    return {
        "status": "created",
        "report_id": report.id,
        "title": report.title,
        "summary": report.summary,
        "recommendations": report.recommendations,
    }


# --- Async Google ADK Tool Functions ---

async def get_user_fitness_profile() -> dict:
    """Retrieves the authenticated user's fitness profile, goals, equipment, allergies, limitations, and calorie/macro targets from MySQL."""
    _record_tool_call("get_user_fitness_profile", "Fetched user fitness profile")
    return await sync_to_async(_sync_get_user_fitness_profile)()


async def generate_and_save_workout_plan(
    days_per_week: int = 4,
    duration_weeks: int = 4,
    custom_focus: str = "",
) -> dict:
    """Generates a personalized multi-day workout plan tailored to the user's profile and saves it in MySQL as their active workout plan.

    Args:
        days_per_week: Number of training days per week (1 to 7).
        duration_weeks: Total plan duration in weeks (1 to 16).
        custom_focus: Optional training emphasis requested by the user (e.g., upper body, core, low-impact).
    """
    _record_tool_call(
        "generate_and_save_workout_plan",
        f"Generated {days_per_week}-day/week workout plan ({duration_weeks} weeks)",
    )
    return await sync_to_async(_sync_generate_workout_plan)(
        days_per_week, duration_weeks, custom_focus
    )


async def generate_and_save_meal_plan(
    days_count: int = 3,
    custom_notes: str = "",
) -> dict:
    """Generates a personalized meal plan respecting the user's calorie target, dietary preferences, and allergies, and saves it in MySQL as their active meal plan.

    Args:
        days_count: Number of days to generate (1 to 7).
        custom_notes: Optional meal preferences or constraints requested by the user.
    """
    _record_tool_call(
        "generate_and_save_meal_plan",
        f"Generated {days_count}-day personalized meal plan",
    )
    return await sync_to_async(_sync_generate_meal_plan)(days_count, custom_notes)


async def get_saved_plans() -> dict:
    """Retrieves the authenticated user's currently active workout plan and active meal plan from MySQL."""
    _record_tool_call("get_saved_plans", "Retrieved active workout and meal plans")
    return await sync_to_async(_sync_get_saved_plans)()


async def log_workout(
    exercise_name: str,
    sets_completed: int = 3,
    reps_completed: str = "10",
    duration_minutes: int = 15,
    calories_burned: int = 90,
    weight_used_kg: Optional[float] = None,
    notes: str = "",
) -> dict:
    """Logs a completed exercise or workout session in MySQL for the authenticated user.

    Args:
        exercise_name: Name of the exercise or workout performed.
        sets_completed: Number of sets completed.
        reps_completed: Repetitions completed (e.g. '10', '12', or '30s').
        duration_minutes: Total duration in minutes.
        calories_burned: Estimated calories burned.
        weight_used_kg: Optional weight used in kilograms.
        notes: Optional session notes.
    """
    _record_tool_call("log_workout", f"Logged workout: {exercise_name}")
    return await sync_to_async(_sync_log_workout)(
        exercise_name,
        sets_completed,
        reps_completed,
        duration_minutes,
        calories_burned,
        weight_used_kg,
        notes,
    )


async def log_food(
    food_name: str,
    calories: int,
    meal_type: str = "lunch",
    protein_g: float = 0.0,
    carbs_g: float = 0.0,
    fat_g: float = 0.0,
    serving_size: str = "1 serving",
) -> dict:
    """Logs a food or meal entry in MySQL for the authenticated user's daily nutrition tracker.

    Args:
        food_name: Name of the food or meal eaten.
        calories: Total calories in kcal.
        meal_type: One of 'breakfast', 'lunch', 'dinner', or 'snack'.
        protein_g: Protein in grams.
        carbs_g: Carbohydrates in grams.
        fat_g: Fat in grams.
        serving_size: Serving description (e.g., '1 bowl', '200g').
    """
    _record_tool_call("log_food", f"Logged food: {food_name} ({calories} kcal)")
    return await sync_to_async(_sync_log_food)(
        food_name, meal_type, calories, protein_g, carbs_g, fat_g, serving_size
    )


async def update_weight_record(
    weight_kg: float,
    body_fat_pct: Optional[float] = None,
    notes: str = "",
) -> dict:
    """Records a new body weight measurement in MySQL and recalculates the user's daily calorie and macro targets.

    Args:
        weight_kg: Body weight in kilograms.
        body_fat_pct: Optional body fat percentage.
        notes: Optional note about the weigh-in.
    """
    _record_tool_call("update_weight_record", f"Updated weight to {weight_kg} kg")
    return await sync_to_async(_sync_update_weight_record)(
        weight_kg, body_fat_pct, notes
    )


async def get_fitness_progress(days: int = 7) -> dict:
    """Retrieves the user's workout, calorie, weight history analytics and recent progress reports from MySQL.

    Args:
        days: Number of past days to inspect (1 to 90, default 7).
    """
    _record_tool_call("get_fitness_progress", f"Retrieved {days}-day fitness analytics")
    return await sync_to_async(_sync_get_fitness_progress)(days)


async def create_progress_report(days: int = 7) -> dict:
    """Generates and saves a formal ProgressReport record in MySQL summarizing workouts, calories, and weight trends.

    Args:
        days: Number of days covered by the report (default 7).
    """
    _record_tool_call("create_progress_report", f"Saved {days}-day progress report")
    return await sync_to_async(_sync_create_progress_report)(days)


FITGENIUS_TOOLS = [
    get_user_fitness_profile,
    generate_and_save_workout_plan,
    generate_and_save_meal_plan,
    get_saved_plans,
    log_workout,
    log_food,
    update_weight_record,
    get_fitness_progress,
    create_progress_report,
]
