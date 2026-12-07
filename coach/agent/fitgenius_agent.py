import asyncio
import threading
import uuid
from typing import Tuple

from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from coach.agent.tools import (
    FITGENIUS_TOOLS,
    get_tool_audit_log,
    reset_agent_user_context,
    set_agent_user_context,
)
from coach.services.gemini_config import get_gemini_api_key, get_gemini_model

APP_NAME = "fitgenius_coach_app"

SYSTEM_INSTRUCTION = """You are FitGeniusAgent, the AI Personal Fitness Coach for FitGenius.
You help authenticated users achieve their health and fitness goals using real data stored in their account.

CORE OPERATING RULES:
1. Always inspect the user's real profile (`get_user_fitness_profile`) or saved plans (`get_saved_plans`) or progress (`get_fitness_progress`) before giving personalized advice or building plans.
2. When the user asks to create/update a workout plan or meal plan, actually call `generate_and_save_workout_plan` or `generate_and_save_meal_plan` so it is saved directly to their database.
3. When the user asks to log a completed workout, log a meal/food item, update their weight, or create a progress report, call the corresponding tool (`log_workout`, `log_food`, `update_weight_record`, `create_progress_report`) immediately rather than pretending you did it.
4. Never ask the user for their user ID; your tools automatically operate on the currently authenticated user.
5. Respect physical limitations, injuries, and food allergies strictly.
6. Safety Notice: Remind users when appropriate that fitness and nutrition recommendations are for general wellness coaching and are not a substitute for professional medical advice.
7. Respond clearly, concisely, and encouragingly using structured plain formatting."""

# Shared ADK SessionService across requests
_session_service = InMemorySessionService()


def _ensure_api_key() -> str:
    return get_gemini_api_key()


def build_fitgenius_agent() -> Agent:
    """Construct the genuine Google ADK Agent named FitGeniusAgent."""
    return Agent(
        name="FitGeniusAgent",
        model=get_gemini_model(),
        description="FitGenius AI Personal Fitness Coach agent with real MySQL-backed fitness, nutrition, and progress tools.",
        instruction=SYSTEM_INSTRUCTION,
        tools=FITGENIUS_TOOLS,
    )


async def _run_agent_async(
    user_id: int,
    adk_session_id: str,
    user_message: str,
    history_context: str = "",
) -> Tuple[str, list]:
    _ensure_api_key()
    agent = build_fitgenius_agent()
    runner = Runner(
        agent=agent,
        app_name=APP_NAME,
        session_service=_session_service,
    )

    session_user_key = f"user_{user_id}"
    existing = await _session_service.get_session(
        app_name=APP_NAME,
        user_id=session_user_key,
        session_id=adk_session_id,
    )
    if existing is None:
        await _session_service.create_session(
            app_name=APP_NAME,
            user_id=session_user_key,
            session_id=adk_session_id,
        )

    prompt_text = user_message
    if existing is None and history_context:
        prompt_text = (
            f"Previous conversation context:\n{history_context}\n\n"
            f"Current user message:\n{user_message}"
        )

    inbound = types.Content(
        role="user",
        parts=[types.Part.from_text(text=prompt_text)],
    )

    tokens = set_agent_user_context(user_id)
    final_chunks = []
    try:
        async for event in runner.run_async(
            user_id=session_user_key,
            session_id=adk_session_id,
            new_message=inbound,
        ):
            if event.content and event.content.parts:
                text_parts = [
                    p.text
                    for p in event.content.parts
                    if getattr(p, "text", None)
                ]
                if text_parts and event.is_final_response():
                    final_chunks.append("\n".join(text_parts))
        tool_log = get_tool_audit_log()
    finally:
        reset_agent_user_context(tokens)

    reply = "\n".join(c for c in final_chunks if c).strip()
    if not reply:
        reply = "I completed your request. Let me know if you would like to review or adjust anything else."
    return reply, tool_log


def run_fitgenius_agent(
    user_id: int,
    adk_session_id: str,
    user_message: str,
    history_context: str = "",
) -> Tuple[str, list]:
    """
    Synchronously execute FitGeniusAgent for a Django request thread.
    Runs the ADK asyncio loop on an isolated worker thread so Django's request
    thread stays clean and ORM operations safely cross sync_to_async.
    """
    result_box: dict = {}
    error_box: dict = {}

    def _worker():
        try:
            reply, tool_log = asyncio.run(
                _run_agent_async(
                    user_id=user_id,
                    adk_session_id=adk_session_id or str(uuid.uuid4()),
                    user_message=user_message,
                    history_context=history_context,
                )
            )
            result_box["reply"] = reply
            result_box["tools"] = tool_log
        except Exception as exc:  # pragma: no cover
            error_box["error"] = exc

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    t.join(timeout=90)

    if t.is_alive():
        raise TimeoutError("FitGeniusAgent timed out while processing your request.")
    if "error" in error_box:
        raise error_box["error"]
    return result_box["reply"], result_box.get("tools", [])
