from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from coach.agent.fitgenius_agent import build_fitgenius_agent
from coach.agent.tools import (
    _sync_create_progress_report,
    _sync_get_fitness_progress,
    _sync_get_user_fitness_profile,
    _sync_log_food,
    _sync_log_workout,
    _sync_update_weight_record,
    reset_agent_user_context,
    set_agent_user_context,
)
from coach.models import FitnessProfile, FoodLog, ProgressReport, WeightRecord, WorkoutLog

User = get_user_model()


class FitGeniusBackendTests(TestCase):
    def setUp(self):
        self.client = Client()

    def test_register_onboarding_and_dashboard_flow(self):
        resp = self.client.post(
            reverse("register"),
            {
                "full_name": "Jordan Taylor",
                "username": "jordant",
                "email": "jordan@example.com",
                "password": "StrongPassword123!",
                "confirm_password": "StrongPassword123!",
            },
        )
        self.assertRedirects(resp, reverse("onboarding"))

        onboard_resp = self.client.post(
            reverse("onboarding"),
            {
                "age": "28",
                "gender": "non_binary",
                "height_cm": "176",
                "weight_kg": "74",
                "target_weight_kg": "70",
                "fitness_goal": "weight_loss",
                "experience_level": "intermediate",
                "activity_level": "moderate",
                "available_equipment": ["dumbbells", "bodyweight"],
                "dietary_preferences": "high_protein",
                "allergies": "peanuts",
                "physical_limitations": "mild right knee sensitivity",
            },
        )
        self.assertRedirects(onboard_resp, reverse("dashboard"))

        user = User.objects.get(username="jordant")
        profile = FitnessProfile.objects.get(user=user)
        self.assertTrue(profile.onboarding_completed)
        self.assertGreater(profile.daily_calorie_target, 1200)
        self.assertEqual(WeightRecord.objects.filter(user=user).count(), 1)

        dash_resp = self.client.get(reverse("dashboard"))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertContains(dash_resp, "Jordan Taylor")

    def test_user_data_isolation_on_api_endpoints(self):
        user_a = User.objects.create_user(
            username="alice", email="alice@example.com", password="Password123!"
        )
        user_b = User.objects.create_user(
            username="bob", email="bob@example.com", password="Password123!"
        )
        log_a = WorkoutLog.objects.create(
            user=user_a,
            exercise_name="Push-ups",
            sets_completed=3,
            reps_completed="15",
            duration_minutes=10,
            calories_burned=75,
        )

        self.client.force_login(user_b)
        list_resp = self.client.get("/api/workouts/logs/")
        self.assertEqual(list_resp.status_code, 200)
        self.assertEqual(len(list_resp.json()), 0)

        del_resp = self.client.delete(f"/api/workouts/logs/{log_a.id}/")
        self.assertEqual(del_resp.status_code, 404)
        self.assertTrue(WorkoutLog.objects.filter(pk=log_a.id).exists())

    def test_adk_agent_and_authenticated_tools(self):
        agent = build_fitgenius_agent()
        self.assertEqual(agent.name, "FitGeniusAgent")
        self.assertEqual(len(agent.tools), 9)

        user = User.objects.create_user(
            username="samfit",
            email="sam@example.com",
            password="Password123!",
            full_name="Sam Fit",
        )
        FitnessProfile.objects.create(
            user=user,
            age=26,
            height_cm=180,
            weight_kg=80,
            fitness_goal="muscle_gain",
            experience_level="beginner",
            activity_level="moderate",
            available_equipment=["dumbbells"],
            onboarding_completed=True,
        )

        tokens = set_agent_user_context(user.id)
        try:
            prof = _sync_get_user_fitness_profile()
            self.assertEqual(prof["username"], "samfit")

            wlog = _sync_log_workout("Dumbbell Row", 3, "12", 15, 110, 14.0, "Clean form")
            self.assertEqual(wlog["status"], "logged")
            self.assertEqual(WorkoutLog.objects.filter(user=user).count(), 1)

            flog = _sync_log_food("Greek Yogurt Bowl", "breakfast", 360, 28, 35, 9, "1 bowl")
            self.assertEqual(flog["status"], "logged")
            self.assertEqual(FoodLog.objects.filter(user=user).count(), 1)

            wrec = _sync_update_weight_record(79.4, 16.5, "Morning check")
            self.assertEqual(wrec["status"], "recorded")

            prog = _sync_get_fitness_progress(7)
            self.assertEqual(prog["analytics"]["period_summary"]["workouts_completed"], 1)

            rep = _sync_create_progress_report(7)
            self.assertEqual(rep["status"], "created")
            self.assertEqual(ProgressReport.objects.filter(user=user).count(), 1)
        finally:
            reset_agent_user_context(tokens)
