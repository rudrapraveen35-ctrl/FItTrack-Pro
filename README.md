# FitTrack Pro — Gym Tracker & Diet Planner

A responsive Flask fitness dashboard with account registration/login and per-user data storage.

## Included features
- Secure password hashing and individual user accounts
- Dashboard with today's meals, workouts, calorie and protein totals
- Workout journal: date, exercise, category, sets, reps, weight, duration and notes
- Nutrition diary: meal type, calories, protein, carbs and fat
- Daily hydration tracker
- Weight history and BMI estimate (requires height in profile)
- Profile settings, fitness goal and calorie target
- CSV export of workout and meal records
- SQLite for local use; PostgreSQL-compatible deployment configuration
- Responsive dark interface

## Run locally on macOS
Open Terminal in this folder and run:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

Visit http://127.0.0.1:5000

For Deployed Version Visit Our primary URL https://fittrack-pro-6x7z.onrender.com

## Deploy on Render
1. Create a GitHub repository and upload the **contents** of this folder (app.py, templates/, static/, requirements.txt, render.yaml, Procfile, README.md).
2. Sign in to Render and choose **New + → Blueprint**.
3. Connect your GitHub repository. Render reads `render.yaml`, creates the web service and PostgreSQL database, and sets `SECRET_KEY` automatically.
4. Wait for deployment, then open the `onrender.com` URL and register your account.

The Blueprint uses a managed PostgreSQL database so user records are not lost when the web service restarts. Check Render's current database pricing/availability before deploying; a paid database may be required.

## Important
- Never commit passwords, `.env` files, or production secrets.
- The local fallback database is SQLite (`fittrack.db`). For persistent production data, configure `DATABASE_URL` to a PostgreSQL connection string.
- Set `SECRET_KEY` to a long random value in production. `render.yaml` generates one for Render.
- The BMI value is a basic screening calculation, not a medical diagnosis. Calorie targets and nutrition data are user-entered estimates; this app is not medical advice.
- This starter is designed for a single-user account per person, not a clinical or regulated health-record system.
