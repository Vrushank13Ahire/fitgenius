import uuid
from datetime import timedelta

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .agent.fitgenius_agent import run_fitgenius_agent
from .models import (
    ChatConversation,
    ChatMessage,
    FitnessProfile,
    FoodLog,
    MealPlan,
    ProgressReport,
    WeightRecord,
    WorkoutLog,
    WorkoutPlan,
)
from .serializers import (
    ChatConversationSerializer,
    ChatMessageSerializer,
    FitnessProfileSerializer,
    FoodLogSerializer,
    MealPlanSerializer,
    ProgressReportSerializer,
    WeightRecordSerializer,
    WorkoutLogSerializer,
    WorkoutPlanSerializer,
)
from .services.fitness_math import build_user_analytics, compute_nutrition_targets
from .services.plan_generator import (
    generate_meal_plan_for_user,
    generate_workout_plan_for_user,
)


class DashboardSummaryAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = FitnessProfile.objects.filter(user=request.user).first()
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
        analytics = build_user_analytics(request.user, days=7)
        return Response(
            {
                "profile": FitnessProfileSerializer(profile).data if profile else None,
                "active_workout_plan": (
                    WorkoutPlanSerializer(active_workout).data if active_workout else None
                ),
                "active_meal_plan": (
                    MealPlanSerializer(active_meal).data if active_meal else None
                ),
                "analytics": analytics,
            }
        )


class FitnessProfileAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile = get_object_or_404(FitnessProfile, user=request.user)
        return Response(FitnessProfileSerializer(profile).data)

    def put(self, request):
        profile = FitnessProfile.objects.filter(user=request.user).first()
        serializer = FitnessProfileSerializer(profile, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        instance = serializer.save(user=request.user, onboarding_completed=True)
        targets = compute_nutrition_targets(
            age=instance.age,
            height_cm=instance.height_cm,
            weight_kg=instance.weight_kg,
            gender=instance.gender,
            activity_level=instance.activity_level,
            fitness_goal=instance.fitness_goal,
        )
        instance.daily_calorie_target = targets["daily_calorie_target"]
        instance.protein_target_g = targets["protein_target_g"]
        instance.carbs_target_g = targets["carbs_target_g"]
        instance.fat_target_g = targets["fat_target_g"]
        instance.save()
        return Response(FitnessProfileSerializer(instance).data)


class WorkoutPlanListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        plans = WorkoutPlan.objects.filter(user=request.user).prefetch_related(
            "days__exercises"
        )
        return Response(WorkoutPlanSerializer(plans, many=True).data)


class GenerateWorkoutPlanAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        days_per_week = request.data.get("days_per_week", 4)
        duration_weeks = request.data.get("duration_weeks", 4)
        custom_focus = str(request.data.get("custom_focus", "")).strip()
        try:
            plan = generate_workout_plan_for_user(
                request.user,
                days_per_week=int(days_per_week),
                duration_weeks=int(duration_weeks),
                custom_focus=custom_focus,
            )
            return Response(
                WorkoutPlanSerializer(plan).data, status=status.HTTP_201_CREATED
            )
        except Exception as exc:
            return Response(
                {"error": str(exc)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class ActivateWorkoutPlanAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk: int):
        plan = get_object_or_404(WorkoutPlan, pk=pk, user=request.user)
        WorkoutPlan.objects.filter(user=request.user, is_active=True).update(
            is_active=False
        )
        plan.is_active = True
        plan.save(update_fields=["is_active", "updated_at"])
        return Response(WorkoutPlanSerializer(plan).data)


class WorkoutLogListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        logs = WorkoutLog.objects.filter(user=request.user)[:50]
        return Response(WorkoutLogSerializer(logs, many=True).data)

    def post(self, request):
        serializer = WorkoutLogSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        log = serializer.save(user=request.user)
        return Response(WorkoutLogSerializer(log).data, status=status.HTTP_201_CREATED)


class WorkoutLogDeleteAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk: int):
        log = get_object_or_404(WorkoutLog, pk=pk, user=request.user)
        log.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MealPlanListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        plans = MealPlan.objects.filter(user=request.user).prefetch_related("meals")
        return Response(MealPlanSerializer(plans, many=True).data)


class GenerateMealPlanAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        days_count = request.data.get("days_count", 3)
        custom_notes = str(request.data.get("custom_notes", "")).strip()
        try:
            plan = generate_meal_plan_for_user(
                request.user,
                days_count=int(days_count),
                custom_notes=custom_notes,
            )
            return Response(
                MealPlanSerializer(plan).data, status=status.HTTP_201_CREATED
            )
        except Exception as exc:
            return Response(
                {"error": str(exc)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class ActivateMealPlanAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk: int):
        plan = get_object_or_404(MealPlan, pk=pk, user=request.user)
        MealPlan.objects.filter(user=request.user, is_active=True).update(
            is_active=False
        )
        plan.is_active = True
        plan.save(update_fields=["is_active", "updated_at"])
        return Response(MealPlanSerializer(plan).data)


class FoodLogListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        logs = FoodLog.objects.filter(user=request.user)[:50]
        return Response(FoodLogSerializer(logs, many=True).data)

    def post(self, request):
        serializer = FoodLogSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        entry = serializer.save(user=request.user)
        return Response(FoodLogSerializer(entry).data, status=status.HTTP_201_CREATED)


class FoodLogDeleteAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk: int):
        entry = get_object_or_404(FoodLog, pk=pk, user=request.user)
        entry.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class WeightRecordListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        records = WeightRecord.objects.filter(user=request.user)[:50]
        return Response(WeightRecordSerializer(records, many=True).data)

    def post(self, request):
        serializer = WeightRecordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        record = serializer.save(user=request.user)

        profile = FitnessProfile.objects.filter(user=request.user).first()
        if profile:
            profile.weight_kg = record.weight_kg
            targets = compute_nutrition_targets(
                age=profile.age,
                height_cm=profile.height_cm,
                weight_kg=record.weight_kg,
                gender=profile.gender,
                activity_level=profile.activity_level,
                fitness_goal=profile.fitness_goal,
            )
            profile.daily_calorie_target = targets["daily_calorie_target"]
            profile.protein_target_g = targets["protein_target_g"]
            profile.carbs_target_g = targets["carbs_target_g"]
            profile.fat_target_g = targets["fat_target_g"]
            profile.save()

        return Response(
            WeightRecordSerializer(record).data, status=status.HTTP_201_CREATED
        )


class WeightRecordDeleteAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk: int):
        record = get_object_or_404(WeightRecord, pk=pk, user=request.user)
        record.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProgressAnalyticsAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            days = int(request.query_params.get("days", 7))
        except ValueError:
            days = 7
        days = max(1, min(90, days))
        return Response(build_user_analytics(request.user, days=days))


class ProgressReportListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        reports = ProgressReport.objects.filter(user=request.user)[:20]
        return Response(ProgressReportSerializer(reports, many=True).data)

    def post(self, request):
        days = max(1, min(90, int(request.data.get("days", 7))))
        analytics = build_user_analytics(request.user, days=days)
        today = timezone.localdate()
        start_date = today - timedelta(days=days - 1)
        summary_data = analytics["period_summary"]

        summary_text = (
            f"Over the {days}-day window ({start_date} to {today}), you logged "
            f"{summary_data['workouts_completed']} exercises totaling "
            f"{summary_data['total_minutes']} active minutes and {summary_data['total_burned']} kcal burned. "
            f"Average daily intake on logged days was {summary_data['avg_calories_consumed']} kcal."
        )
        recommendations = (
            "Keep logging workouts and meals consistently. Aim to hit your protein target "
            "and gradually increase training volume or intensity when sessions feel manageable."
        )
        report = ProgressReport.objects.create(
            user=request.user,
            title=f"{days}-Day Progress Report ({today.strftime('%b %d, %Y')})",
            period_start=start_date,
            period_end=today,
            workouts_completed=summary_data["workouts_completed"],
            total_workout_minutes=summary_data["total_minutes"],
            total_calories_burned=summary_data["total_burned"],
            avg_daily_calories_consumed=summary_data["avg_calories_consumed"],
            weight_change_kg=summary_data["weight_change_kg"],
            summary=summary_text,
            recommendations=recommendations,
        )
        return Response(
            ProgressReportSerializer(report).data, status=status.HTTP_201_CREATED
        )


class ConversationListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        convs = ChatConversation.objects.filter(user=request.user).prefetch_related(
            "messages"
        )
        return Response(ChatConversationSerializer(convs, many=True).data)

    def post(self, request):
        title = str(request.data.get("title", "New Fitness Coaching Session")).strip()[
            :200
        ]
        conv = ChatConversation.objects.create(
            user=request.user,
            title=title or "New Fitness Coaching Session",
            adk_session_id=str(uuid.uuid4()),
        )
        return Response(
            ChatConversationSerializer(conv).data, status=status.HTTP_201_CREATED
        )


class ConversationDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk: int):
        conv = get_object_or_404(ChatConversation, pk=pk, user=request.user)
        return Response(ChatConversationSerializer(conv).data)

    def delete(self, request, pk: int):
        conv = get_object_or_404(ChatConversation, pk=pk, user=request.user)
        conv.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AssistantChatAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk: int):
        conv = get_object_or_404(ChatConversation, pk=pk, user=request.user)
        user_text = str(request.data.get("message", "")).strip()
        if not user_text:
            return Response(
                {"error": "Message cannot be empty."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Build short history context in case ADK memory restarted across server reloads
        prior_msgs = list(conv.messages.order_by("-created_at")[:8])[::-1]
        history_context = "\n".join(
            f"{m.role.upper()}: {m.content}" for m in prior_msgs
        )

        user_msg = ChatMessage.objects.create(
            conversation=conv,
            role="user",
            content=user_text,
        )

        if conv.messages.count() == 1 and conv.title in (
            "New Fitness Coaching Session",
            "Fitness Coaching Session",
        ):
            conv.title = user_text[:60] + ("..." if len(user_text) > 60 else "")
            conv.save(update_fields=["title", "updated_at"])

        try:
            reply_text, tool_calls = run_fitgenius_agent(
                user_id=request.user.id,
                adk_session_id=conv.adk_session_id,
                user_message=user_text,
                history_context=history_context,
            )
        except Exception as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        assistant_msg = ChatMessage.objects.create(
            conversation=conv,
            role="assistant",
            content=reply_text,
            tool_calls=tool_calls,
        )
        conv.save(update_fields=["updated_at"])

        return Response(
            {
                "conversation_id": conv.id,
                "conversation_title": conv.title,
                "user_message": ChatMessageSerializer(user_msg).data,
                "assistant_message": ChatMessageSerializer(assistant_msg).data,
                "tool_calls": tool_calls,
            },
            status=status.HTTP_200_OK,
        )
