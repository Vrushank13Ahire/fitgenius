from django.core.management.base import BaseCommand
from django.db import connections

from coach.services.gemini_config import get_gemini_api_key, get_gemini_model


class Command(BaseCommand):
    help = "Verify MySQL connectivity and Gemini API key configuration for FitGenius."

    def handle(self, *args, **options):
        # 1. Verify MySQL database connection
        try:
            with connections["default"].cursor() as cursor:
                cursor.execute("SELECT 1")
            self.stdout.write(self.style.SUCCESS("MySQL connection: OK"))
        except Exception as exc:
            self.stderr.write(self.style.ERROR(f"MySQL connection failed: {exc}"))

        # 2. Verify Gemini key & model setup
        model = get_gemini_model()
        try:
            get_gemini_api_key()
            self.stdout.write(
                self.style.SUCCESS(
                    f"Gemini API key: configured (model: {model})"
                )
            )
        except RuntimeError as exc:
            self.stderr.write(self.style.WARNING(f"Gemini API key: {exc}"))
