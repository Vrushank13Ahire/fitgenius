# FitGenius – Your AI Personal Fitness Coach

FitGenius is a full-stack AI-powered fitness coaching web application built with **Django**, **Django REST Framework**, **MySQL**, **Google ADK (Agent Development Kit)**, **Gemini**, **HTML5/CSS3/Vanilla JavaScript**, and **Chart.js**.

## Key Features

- **User Authentication & Onboarding**: Registration, sign-in (username or email), sign-out, CSRF protection, and personalized fitness onboarding (age, height, weight, target weight, optional gender, goals, experience, activity level, equipment, dietary preferences, allergies, and physical limitations).
- **Personalized Dashboard**: Real-time calorie and macro targets (Mifflin-St Jeor BMR/TDEE), daily workout & meal plan previews, KPIs, and weekly Chart.js activity and calorie balance charts.
- **AI Workout & Meal Plans**: Structured multi-day workout splits (exercises, sets, reps, rest seconds, instructions) and personalized meal plans (calories, protein, carbs, fat, ingredients) generated via Gemini and persisted in MySQL.
- **Workout, Food & Weight Tracking**: Log completed exercises, daily meals/calories, and weight check-ins with automatic target recalculation and progress reports.
- **FitGeniusAgent (Google ADK)**: Tool-calling AI fitness coach powered by Google ADK (`Agent`, `Runner`, `InMemorySessionService`) that reads your real profile, generates and saves plans, logs workouts/food/weight, and creates progress reports in MySQL—strictly scoped to the authenticated backend user.
- **Light & Dark Mode**: Persistent theme toggle backed by CSS variables and `localStorage`, synchronized with Chart.js charts without flash of wrong theme.
- **Left-Sidebar Desktop Layout**: Fixed/sticky left navigation rail with right-side main dashboard and top header, plus responsive mobile drawer navigation.

## Project Structure

```
fitgenius/              # Django project settings, URLs, WSGI/ASGI
coach/                  # Main application
  ├── models.py         # 13 MySQL ORM models (User, FitnessProfile, WorkoutPlan, etc.)
  ├── views.py          # Authenticated Django template views
  ├── api_views.py      # DRF REST API endpoints
  ├── serializers.py    # DRF serializers
  ├── agent/            # Google ADK FitGeniusAgent + authenticated ORM tools
  ├── services/         # Nutrition math, analytics, and Gemini plan generators
  ├── templates/coach/  # Django HTML5 templates
  └── static/coach/     # CSS3 design system, Vanilla JS, theme manager, Chart.js
```

## Local Setup Instructions

### 1. Prerequisites
- Python 3.11+
- MySQL 8.0+ or MariaDB 10.6+
- `default-libmysqlclient-dev` and `pkg-config` (Linux) for `mysqlclient`
- A Gemini API key (`GEMINI_API_KEY`)

### 2. Create Virtual Environment & Install Dependencies
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Configure Environment Variables
Copy `.env.example` to `.env` and fill in your credentials:
```bash
cp .env.example .env
```
Required variables:
- `GEMINI_API_KEY` (required for Gemini plan generation and Google ADK `FitGeniusAgent`)
- `GEMINI_MODEL` (defaults to `gemini-4-hydrogen`)
- `DJANGO_SECRET_KEY`
- `DB_NAME=fitgenius_db`
- `DB_USER=fitgenius_user`
- `DB_PASSWORD=your_password`
- `DB_HOST=localhost`
- `DB_PORT=3306`

### 4. Gemini API Key Setup
1. Generate a Gemini API key in [Google AI Studio](https://aistudio.google.com/apikey).
2. Add it to your local `.env` file (or configure `GEMINI_API_KEY` in **Settings > Secrets** when running in AI Studio):
   ```env
   GEMINI_API_KEY="your-actual-gemini-api-key"
   GEMINI_MODEL="gemini-4-hydrogen"
   ```
3. Django automatically reads `GEMINI_API_KEY` in `fitgenius/settings.py` and synchronizes `GOOGLE_API_KEY` on the server for Google ADK. Never expose this key in client-side JavaScript or commit `.env` to version control.

### 5. Create the MySQL Database
```sql
CREATE DATABASE fitgenius_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'fitgenius_user'@'localhost' IDENTIFIED BY 'your_password';
GRANT ALL PRIVILEGES ON fitgenius_db.* TO 'fitgenius_user'@'localhost';
FLUSH PRIVILEGES;
```

### 6. Run Migrations, Verify Configuration & Start Server
```bash
python manage.py makemigrations
python manage.py migrate
python manage.py check_gemini
python manage.py runserver 0.0.0.0:3000
```
Open `http://localhost:3000` in your browser.

## Safety Disclaimer

FitGenius provides general wellness, workout, and nutrition planning for educational purposes only and does not constitute medical advice. Consult a healthcare professional before starting any new fitness or dietary program.
