import json
from typing import Optional

from django.db import transaction
from google.genai import types

from coach.models import (
    Exercise,
    FitnessProfile,
    Meal,
    MealPlan,
    WorkoutDay,
    WorkoutPlan,
)
from coach.services.gemini_config import get_gemini_model, get_genai_client


def _profile_context_text(profile: Optional[FitnessProfile]) -> str:
    if not profile:
        return (
            "No detailed profile found yet. Assume beginner general fitness, "
            "bodyweight equipment, 2000 kcal balanced diet, no known allergies."
        )
    equipment = (
        ", ".join(profile.available_equipment)
        if isinstance(profile.available_equipment, list) and profile.available_equipment
        else "Bodyweight only"
    )
    return (
        f"Age: {profile.age}, Height: {profile.height_cm} cm, Weight: {profile.weight_kg} kg, "
        f"Target Weight: {profile.target_weight_kg or 'Not specified'} kg, "
        f"Gender: {profile.gender or 'Not specified'}, "
        f"Goal: {profile.get_fitness_goal_display()}, "
        f"Experience: {profile.get_experience_level_display()}, "
        f"Activity Level: {profile.get_activity_level_display()}, "
        f"Available Equipment: {equipment}, "
        f"Dietary Preference: {profile.get_dietary_preferences_display()}, "
        f"Allergies: {profile.allergies or 'None'}, "
        f"Physical Limitations: {profile.physical_limitations or 'None'}, "
        f"Daily Calorie Target: {profile.daily_calorie_target} kcal "
        f"(P: {profile.protein_target_g}g, C: {profile.carbs_target_g}g, F: {profile.fat_target_g}g)."
    )


def generate_workout_plan_for_user(
    user,
    days_per_week: int = 4,
    duration_weeks: int = 4,
    custom_focus: str = "",
) -> WorkoutPlan:
    """Generate a personalized workout plan with Gemini and persist it in MySQL."""
    profile = getattr(user, "fitness_profile", None)
    client = get_genai_client()

    days_per_week = max(1, min(7, int(days_per_week)))
    duration_weeks = max(1, min(16, int(duration_weeks)))

    prompt = (
        "Design a safe, structured, personalized workout plan as JSON.\n"
        f"User Profile: {_profile_context_text(profile)}\n"
        f"Requested Schedule: {days_per_week} training days per week for {duration_weeks} weeks.\n"
        f"Custom Focus / Notes: {custom_focus or 'Tailor to the user goal and equipment.'}\n\n"
        "Requirements:\n"
        "- Only prescribe exercises compatible with the user's available equipment and physical limitations.\n"
        "- Include 4 to 6 exercises per training day with clear sets, reps, rest_seconds, muscle_group, equipment, and concise form instructions.\n"
        "- Include a clear safety_notes reminder (warm-up, form, and disclaimer that this is fitness coaching, not medical advice).\n"
        "- Return strict JSON matching this exact structure:\n"
        "{\n"
        '  "title": "string",\n'
        '  "summary": "string",\n'
        '  "safety_notes": "string",\n'
        '  "days": [\n'
        "    {\n"
        '      "day_number": 1,\n'
        '      "day_name": "string",\n'
        '      "focus_area": "string",\n'
        '      "estimated_duration_min": 45,\n'
        '      "notes": "string",\n'
        '      "exercises": [\n'
        "        {\n"
        '          "name": "string",\n'
        '          "muscle_group": "string",\n'
        '          "sets": 3,\n'
        '          "reps": "10-12",\n'
        '          "rest_seconds": 60,\n'
        '          "equipment": "string",\n'
        '          "instructions": "string"\n'
        "        }\n"
        "      ]\n"
        "    }\n"
        "  ]\n"
        "}"
    )

    response = client.models.generate_content(
        model=get_gemini_model(),
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=(
                "You are FitGenius, a certified strength and conditioning coach. "
                "Output valid JSON only. Respect injuries and physical limitations strictly."
            ),
            response_mime_type="application/json",
        ),
    )

    raw_text = (response.text or "").strip()
    if not raw_text:
        raise RuntimeError("Gemini returned an empty workout plan response.")

    data = json.loads(raw_text)
    days_data = data.get("days") or []
    if not days_data:
        raise RuntimeError("Generated workout plan did not contain any training days.")

    with transaction.atomic():
        WorkoutPlan.objects.filter(user=user, is_active=True).update(is_active=False)
        plan = WorkoutPlan.objects.create(
            user=user,
            title=str(data.get("title", "AI Personalized Workout Plan"))[:200],
            goal=profile.fitness_goal if profile else "general_fitness",
            experience_level=profile.experience_level if profile else "beginner",
            duration_weeks=duration_weeks,
            days_per_week=len(days_data),
            summary=str(data.get("summary", ""))[:2000],
            safety_notes=str(
                data.get(
                    "safety_notes",
                    "Warm up 5-10 minutes before each session. Stop if you experience pain or dizziness. Not medical advice.",
                )
            )[:2000],
            is_active=True,
            generated_by_ai=True,
        )

        for idx, day_item in enumerate(days_data, start=1):
            day_obj = WorkoutDay.objects.create(
                workout_plan=plan,
                day_number=int(day_item.get("day_number") or idx),
                day_name=str(day_item.get("day_name", f"Training Day {idx}"))[:120],
                focus_area=str(day_item.get("focus_area", "Full Body"))[:120],
                estimated_duration_min=max(
                    15, min(180, int(day_item.get("estimated_duration_min") or 45))
                ),
                notes=str(day_item.get("notes", ""))[:1000],
            )
            for ex_idx, ex in enumerate(day_item.get("exercises") or [], start=1):
                Exercise.objects.create(
                    workout_day=day_obj,
                    order=ex_idx,
                    name=str(ex.get("name", f"Exercise {ex_idx}"))[:150],
                    muscle_group=str(ex.get("muscle_group", "Full Body"))[:80],
                    sets=max(1, min(12, int(ex.get("sets") or 3))),
                    reps=str(ex.get("reps", "10-12"))[:50],
                    rest_seconds=max(0, min(300, int(ex.get("rest_seconds") or 60))),
                    equipment=str(ex.get("equipment", "Bodyweight"))[:100],
                    instructions=str(ex.get("instructions", ""))[:1000],
                )

    return plan


def generate_meal_plan_for_user(
    user,
    days_count: int = 3,
    custom_notes: str = "",
) -> MealPlan:
    """Generate a personalized meal plan with Gemini and persist it in MySQL."""
    profile = getattr(user, "fitness_profile", None)
    client = get_genai_client()

    days_count = max(1, min(7, int(days_count)))
    target_kcal = profile.daily_calorie_target if profile else 2000
    target_p = profile.protein_target_g if profile else 140
    target_c = profile.carbs_target_g if profile else 220
    target_f = profile.fat_target_g if profile else 65
    diet_pref = profile.dietary_preferences if profile else "balanced"

    prompt = (
        "Design a practical, appetizing, nutritionally balanced meal plan as JSON.\n"
        f"User Profile: {_profile_context_text(profile)}\n"
        f"Number of Days to Generate: {days_count} (each day should include breakfast, lunch, dinner, and 1 snack).\n"
        f"Custom Notes: {custom_notes or 'Use accessible, whole-food ingredients.'}\n\n"
        "Requirements:\n"
        "- Strictly exclude any listed allergies.\n"
        "- Align daily totals closely with the calorie and macronutrient targets.\n"
        "- meal_type MUST be one of: breakfast, lunch, dinner, snack.\n"
        "- Return strict JSON matching this exact structure:\n"
        "{\n"
        '  "title": "string",\n'
        '  "summary": "string",\n'
        '  "safety_notes": "string",\n'
        '  "meals": [\n'
        "    {\n"
        '      "day_number": 1,\n'
        '      "meal_type": "breakfast",\n'
        '      "name": "string",\n'
        '      "description": "string",\n'
        '      "calories": 500,\n'
        '      "protein_g": 35,\n'
        '      "carbs_g": 50,\n'
        '      "fat_g": 16,\n'
        '      "fiber_g": 8,\n'
        '      "prep_time_min": 15,\n'
        '      "ingredients": ["item 1", "item 2"]\n'
        "    }\n"
        "  ]\n"
        "}"
    )

    response = client.models.generate_content(
        model=get_gemini_model(),
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=(
                "You are FitGenius, a sports nutrition planner. Output valid JSON only. "
                "Respect all dietary preferences and food allergies strictly."
            ),
            response_mime_type="application/json",
        ),
    )

    raw_text = (response.text or "").strip()
    if not raw_text:
        raise RuntimeError("Gemini returned an empty meal plan response.")

    data = json.loads(raw_text)
    meals_data = data.get("meals") or []
    if not meals_data:
        raise RuntimeError("Generated meal plan did not contain any meals.")

    valid_types = {"breakfast", "lunch", "dinner", "snack"}

    with transaction.atomic():
        MealPlan.objects.filter(user=user, is_active=True).update(is_active=False)
        plan = MealPlan.objects.create(
            user=user,
            title=str(data.get("title", "AI Personalized Meal Plan"))[:200],
            daily_calories=target_kcal,
            protein_g=target_p,
            carbs_g=target_c,
            fat_g=target_f,
            dietary_preference=diet_pref,
            summary=str(data.get("summary", ""))[:2000],
            safety_notes=str(
                data.get(
                    "safety_notes",
                    "Always verify food labels for allergens. Nutritional figures are estimates for general fitness support and not medical nutrition therapy.",
                )
            )[:2000],
            is_active=True,
            generated_by_ai=True,
        )

        for meal_item in meals_data:
            mtype = str(meal_item.get("meal_type", "lunch")).lower()
            if mtype not in valid_types:
                mtype = "snack"
            ingredients = meal_item.get("ingredients")
            if not isinstance(ingredients, list):
                ingredients = []

            Meal.objects.create(
                meal_plan=plan,
                day_number=max(1, min(7, int(meal_item.get("day_number") or 1))),
                meal_type=mtype,
                name=str(meal_item.get("name", "Balanced Meal"))[:180],
                description=str(meal_item.get("description", ""))[:1000],
                calories=max(50, min(3000, int(meal_item.get("calories") or 400))),
                protein_g=max(0.0, float(meal_item.get("protein_g") or 20)),
                carbs_g=max(0.0, float(meal_item.get("carbs_g") or 40)),
                fat_g=max(0.0, float(meal_item.get("fat_g") or 12)),
                fiber_g=max(0.0, float(meal_item.get("fiber_g") or 5)),
                ingredients=[str(i)[:120] for i in ingredients[:15]],
                prep_time_min=max(1, min(180, int(meal_item.get("prep_time_min") or 15))),
            )

    return plan
