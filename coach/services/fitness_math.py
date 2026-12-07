from datetime import timedelta
from django.db.models import Sum
from django.utils import timezone


ACTIVITY_MULTIPLIERS = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "active": 1.725,
    "very_active": 1.9,
}


def compute_nutrition_targets(
    age: int,
    height_cm: float,
    weight_kg: float,
    gender: str,
    activity_level: str,
    fitness_goal: str,
) -> dict:
    """Calculate BMR (Mifflin-St Jeor), TDEE, and goal-aligned macro targets."""
    base = (10.0 * weight_kg) + (6.25 * height_cm) - (5.0 * age)
    if gender == "male":
        bmr = base + 5.0
    elif gender == "female":
        bmr = base - 161.0
    else:
        bmr = base - 78.0

    multiplier = ACTIVITY_MULTIPLIERS.get(activity_level, 1.55)
    tdee = bmr * multiplier

    if fitness_goal == "weight_loss":
        calories = max(1350, int(round(tdee - 450)))
        protein_g = int(round(weight_kg * 2.0))
        fat_g = int(round((calories * 0.27) / 9.0))
    elif fitness_goal in ("muscle_gain", "strength"):
        calories = int(round(tdee + 300))
        protein_g = int(round(weight_kg * 2.1))
        fat_g = int(round((calories * 0.25) / 9.0))
    elif fitness_goal == "endurance":
        calories = int(round(tdee + 150))
        protein_g = int(round(weight_kg * 1.6))
        fat_g = int(round((calories * 0.24) / 9.0))
    else:
        calories = int(round(tdee))
        protein_g = int(round(weight_kg * 1.7))
        fat_g = int(round((calories * 0.28) / 9.0))

    remaining_kcal = max(200, calories - (protein_g * 4) - (fat_g * 9))
    carbs_g = int(round(remaining_kcal / 4.0))

    return {
        "bmr": int(round(bmr)),
        "tdee": int(round(tdee)),
        "daily_calorie_target": calories,
        "protein_target_g": max(60, protein_g),
        "carbs_target_g": max(50, carbs_g),
        "fat_target_g": max(35, fat_g),
    }


def build_user_analytics(user, days: int = 7) -> dict:
    """Compute real database metrics & chart series for the given authenticated user."""
    from coach.models import FoodLog, WeightRecord, WorkoutLog

    today = timezone.localdate()
    start_date = today - timedelta(days=days - 1)

    date_labels = []
    date_keys = []
    for i in range(days):
        d = start_date + timedelta(days=i)
        date_keys.append(d)
        date_labels.append(d.strftime("%b %d"))

    workout_qs = (
        WorkoutLog.objects.filter(user=user, logged_date__gte=start_date, logged_date__lte=today)
        .values("logged_date")
        .annotate(
            total_minutes=Sum("duration_minutes"),
            total_burned=Sum("calories_burned"),
        )
    )
    workout_by_date = {row["logged_date"]: row for row in workout_qs}

    food_qs = (
        FoodLog.objects.filter(user=user, logged_date__gte=start_date, logged_date__lte=today)
        .values("logged_date")
        .annotate(
            total_calories=Sum("calories"),
            total_protein=Sum("protein_g"),
            total_carbs=Sum("carbs_g"),
            total_fat=Sum("fat_g"),
        )
    )
    food_by_date = {row["logged_date"]: row for row in food_qs}

    workout_minutes_series = []
    calories_burned_series = []
    calories_consumed_series = []

    for d in date_keys:
        w = workout_by_date.get(d)
        f = food_by_date.get(d)
        workout_minutes_series.append(int(w["total_minutes"] or 0) if w else 0)
        calories_burned_series.append(int(w["total_burned"] or 0) if w else 0)
        calories_consumed_series.append(int(f["total_calories"] or 0) if f else 0)

    today_food = food_by_date.get(today, {})
    today_workout = workout_by_date.get(today, {})

    weight_qs = WeightRecord.objects.filter(user=user).order_by("recorded_date", "created_at")[:30]
    weight_labels = [w.recorded_date.strftime("%b %d") for w in weight_qs]
    weight_values = [round(float(w.weight_kg), 1) for w in weight_qs]

    latest_weight = weight_values[-1] if weight_values else (
        round(user.fitness_profile.weight_kg, 1) if hasattr(user, "fitness_profile") else None
    )
    first_weight = weight_values[0] if weight_values else latest_weight
    weight_delta = round(latest_weight - first_weight, 1) if (latest_weight is not None and first_weight is not None) else 0.0

    total_workouts_period = WorkoutLog.objects.filter(
        user=user, logged_date__gte=start_date, logged_date__lte=today
    ).count()

    return {
        "labels": date_labels,
        "workout_minutes": workout_minutes_series,
        "calories_burned": calories_burned_series,
        "calories_consumed": calories_consumed_series,
        "weight_labels": weight_labels,
        "weight_values": weight_values,
        "today": {
            "calories_consumed": int(today_food.get("total_calories") or 0),
            "protein_g": round(float(today_food.get("total_protein") or 0), 1),
            "carbs_g": round(float(today_food.get("total_carbs") or 0), 1),
            "fat_g": round(float(today_food.get("total_fat") or 0), 1),
            "calories_burned": int(today_workout.get("total_burned") or 0),
            "workout_minutes": int(today_workout.get("total_minutes") or 0),
            "workouts_count": WorkoutLog.objects.filter(user=user, logged_date=today).count(),
        },
        "period_summary": {
            "days": days,
            "workouts_completed": total_workouts_period,
            "total_minutes": sum(workout_minutes_series),
            "total_burned": sum(calories_burned_series),
            "avg_calories_consumed": round(sum(calories_consumed_series) / max(1, len([c for c in calories_consumed_series if c > 0])), 1),
            "latest_weight_kg": latest_weight,
            "weight_change_kg": weight_delta,
        },
    }
