import os
from datetime import date, datetime, timedelta
from functools import wraps
from io import StringIO
import csv

from flask import Flask, render_template, request, redirect, url_for, flash, session, Response
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import func

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-only-change-this-secret-key")
database_url = os.environ.get("DATABASE_URL", "sqlite:///fittrack.db")
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("COOKIE_SECURE", "false").lower() == "true"

db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    goal = db.Column(db.String(40), default="General fitness")
    age = db.Column(db.Integer, nullable=True)
    height_cm = db.Column(db.Float, nullable=True)
    target_weight = db.Column(db.Float, nullable=True)
    daily_calories = db.Column(db.Integer, default=2000)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Workout(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    workout_date = db.Column(db.Date, nullable=False, default=date.today)
    exercise = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(40), default="Strength")
    sets = db.Column(db.Integer, default=3)
    reps = db.Column(db.Integer, default=10)
    weight = db.Column(db.Float, default=0)
    duration = db.Column(db.Integer, default=0)
    notes = db.Column(db.String(250), default="")

class Meal(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    meal_date = db.Column(db.Date, nullable=False, default=date.today)
    meal_type = db.Column(db.String(30), nullable=False)
    food = db.Column(db.String(150), nullable=False)
    calories = db.Column(db.Integer, nullable=False)
    protein = db.Column(db.Float, default=0)
    carbs = db.Column(db.Float, default=0)
    fat = db.Column(db.Float, default=0)

class WaterLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    log_date = db.Column(db.Date, nullable=False, default=date.today)
    glasses = db.Column(db.Integer, default=0)
    __table_args__ = (db.UniqueConstraint("user_id", "log_date", name="unique_user_water_day"),)

class WeightLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    log_date = db.Column(db.Date, nullable=False, default=date.today)
    weight = db.Column(db.Float, nullable=False)
    note = db.Column(db.String(180), default="")

def current_user():
    uid = session.get("user_id")
    return db.session.get(User, uid) if uid else None

@app.context_processor
def inject_user():
    return {"current_user": current_user(), "today": date.today()}

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped

@app.route("/")
def index():
    return redirect(url_for("dashboard") if current_user() else url_for("login"))

@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user():
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if len(name) < 2 or len(name) > 80:
            flash("Name must be between 2 and 80 characters.", "danger")
        elif "@" not in email or len(email) > 160:
            flash("Enter a valid email address.", "danger")
        elif len(password) < 8:
            flash("Password must contain at least 8 characters.", "danger")
        elif password != confirm:
            flash("Passwords do not match.", "danger")
        elif User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "danger")
        else:
            user = User(name=name, email=email, password_hash=generate_password_hash(password))
            db.session.add(user)
            db.session.commit()
            session.clear()
            session["user_id"] = user.id
            flash("Your account is ready. Welcome to FitTrack Pro!", "success")
            return redirect(url_for("dashboard"))
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user():
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            session.clear()
            session["user_id"] = user.id
            return redirect(url_for("dashboard"))
        flash("Email or password is incorrect.", "danger")
    return render_template("auth.html", mode="login")

@app.post("/logout")
@login_required
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    user = current_user()
    today = date.today()
    meals = Meal.query.filter_by(user_id=user.id, meal_date=today).order_by(Meal.id.desc()).all()
    workouts = Workout.query.filter_by(user_id=user.id, workout_date=today).order_by(Workout.id.desc()).all()
    calories = sum(m.calories for m in meals)
    protein = sum(m.protein or 0 for m in meals)
    water = WaterLog.query.filter_by(user_id=user.id, log_date=today).first()
    weight_logs = WeightLog.query.filter_by(user_id=user.id).order_by(WeightLog.log_date.desc()).limit(7).all()
    workout_count = Workout.query.filter_by(user_id=user.id).count()
    last7 = today - timedelta(days=6)
    week_workouts = Workout.query.filter(Workout.user_id == user.id, Workout.workout_date >= last7).count()
    week_meals = Meal.query.filter(Meal.user_id == user.id, Meal.meal_date >= last7).all()
    weekly_calories = sum(m.calories for m in week_meals)
    return render_template("dashboard.html", meals=meals, workouts=workouts, calories=calories,
        protein=protein, water=water.glasses if water else 0, weight_logs=weight_logs,
        workout_count=workout_count, week_workouts=week_workouts, weekly_calories=weekly_calories)

@app.route("/workouts", methods=["GET", "POST"])
@login_required
def workouts():
    user = current_user()
    if request.method == "POST":
        try:
            exercise = request.form.get("exercise", "").strip()
            sets, reps = int(request.form.get("sets", 3)), int(request.form.get("reps", 10))
            weight = float(request.form.get("weight", 0) or 0)
            duration = int(request.form.get("duration", 0) or 0)
            workout_date = date.fromisoformat(request.form.get("workout_date") or date.today().isoformat())
            if not exercise or len(exercise) > 100 or not (1 <= sets <= 50 and 1 <= reps <= 500 and 0 <= weight <= 1000 and 0 <= duration <= 1440):
                raise ValueError
            db.session.add(Workout(user_id=user.id, workout_date=workout_date, exercise=exercise,
                category=request.form.get("category", "Strength"), sets=sets, reps=reps,
                weight=weight, duration=duration, notes=request.form.get("notes", "").strip()[:250]))
            db.session.commit()
            flash("Workout saved.", "success")
        except (ValueError, TypeError):
            db.session.rollback()
            flash("Please check the workout details and try again.", "danger")
        return redirect(url_for("workouts"))
    rows = Workout.query.filter_by(user_id=user.id).order_by(Workout.workout_date.desc(), Workout.id.desc()).all()
    return render_template("workouts.html", workouts=rows)

@app.post("/workouts/<int:item_id>/delete")
@login_required
def delete_workout(item_id):
    row = Workout.query.filter_by(id=item_id, user_id=current_user().id).first_or_404()
    db.session.delete(row); db.session.commit()
    flash("Workout removed.", "success")
    return redirect(url_for("workouts"))

@app.route("/nutrition", methods=["GET", "POST"])
@login_required
def nutrition():
    user = current_user()
    if request.method == "POST":
        try:
            food = request.form.get("food", "").strip()
            calories = int(request.form.get("calories", 0))
            protein, carbs, fat = (float(request.form.get(k, 0) or 0) for k in ("protein", "carbs", "fat"))
            meal_date = date.fromisoformat(request.form.get("meal_date") or date.today().isoformat())
            meal_type = request.form.get("meal_type", "Breakfast")
            if not food or len(food) > 150 or not (0 <= calories <= 10000 and all(0 <= x <= 1000 for x in (protein, carbs, fat))):
                raise ValueError
            db.session.add(Meal(user_id=user.id, meal_date=meal_date, meal_type=meal_type,
                food=food, calories=calories, protein=protein, carbs=carbs, fat=fat))
            db.session.commit(); flash("Meal added to your food diary.", "success")
        except (ValueError, TypeError):
            db.session.rollback(); flash("Please enter valid nutrition values.", "danger")
        return redirect(url_for("nutrition"))
    rows = Meal.query.filter_by(user_id=user.id).order_by(Meal.meal_date.desc(), Meal.id.desc()).all()
    return render_template("nutrition.html", meals=rows)

@app.post("/nutrition/<int:item_id>/delete")
@login_required
def delete_meal(item_id):
    row = Meal.query.filter_by(id=item_id, user_id=current_user().id).first_or_404()
    db.session.delete(row); db.session.commit()
    flash("Meal removed.", "success")
    return redirect(url_for("nutrition"))

@app.post("/water")
@login_required
def update_water():
    try:
        glasses = int(request.form.get("glasses", 0))
        if not 0 <= glasses <= 30: raise ValueError
        row = WaterLog.query.filter_by(user_id=current_user().id, log_date=date.today()).first()
        if row: row.glasses = glasses
        else: db.session.add(WaterLog(user_id=current_user().id, log_date=date.today(), glasses=glasses))
        db.session.commit(); flash("Hydration updated.", "success")
    except ValueError:
        flash("Enter a number from 0 to 30.", "danger")
    return redirect(url_for("dashboard"))

@app.route("/progress", methods=["GET", "POST"])
@login_required
def progress():
    user = current_user()
    if request.method == "POST":
        try:
            weight = float(request.form.get("weight", 0))
            log_date = date.fromisoformat(request.form.get("log_date") or date.today().isoformat())
            if not 20 <= weight <= 400: raise ValueError
            db.session.add(WeightLog(user_id=user.id, weight=weight, log_date=log_date,
                note=request.form.get("note", "").strip()[:180]))
            db.session.commit(); flash("Weight entry saved.", "success")
        except (ValueError, TypeError):
            db.session.rollback(); flash("Enter a valid weight between 20 and 400 kg.", "danger")
        return redirect(url_for("progress"))
    logs = WeightLog.query.filter_by(user_id=user.id).order_by(WeightLog.log_date.desc(), WeightLog.id.desc()).all()
    latest = logs[0].weight if logs else None
    bmi = round(latest / ((user.height_cm / 100) ** 2), 1) if latest and user.height_cm else None
    return render_template("progress.html", logs=logs, latest=latest, bmi=bmi)

@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    user = current_user()
    if request.method == "POST":
        try:
            age = request.form.get("age", "").strip()
            height = request.form.get("height_cm", "").strip()
            target_weight = request.form.get("target_weight", "").strip()
            calories = int(request.form.get("daily_calories", 2000))
            user.name = request.form.get("name", "").strip()[:80] or user.name
            user.goal = request.form.get("goal", "General fitness")
            user.age = int(age) if age else None
            user.height_cm = float(height) if height else None
            user.target_weight = float(target_weight) if target_weight else None
            if user.age is not None and not 13 <= user.age <= 100: raise ValueError
            if user.height_cm is not None and not 80 <= user.height_cm <= 250: raise ValueError
            if user.target_weight is not None and not 20 <= user.target_weight <= 400: raise ValueError
            if not 500 <= calories <= 10000: raise ValueError
            user.daily_calories = calories
            db.session.commit(); flash("Your profile has been updated.", "success")
        except (ValueError, TypeError):
            db.session.rollback(); flash("Please review your profile values.", "danger")
        return redirect(url_for("settings"))
    return render_template("settings.html", user=user)

@app.route("/export")
@login_required
def export_data():
    user = current_user()
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["Record Type", "Date", "Name / Food", "Category", "Sets", "Reps", "Weight kg", "Duration min", "Calories", "Protein g", "Carbs g", "Fat g"])
    for w in Workout.query.filter_by(user_id=user.id).order_by(Workout.workout_date.desc()).all():
        writer.writerow(["Workout", w.workout_date, w.exercise, w.category, w.sets, w.reps, w.weight, w.duration, "", "", "", ""])
    for m in Meal.query.filter_by(user_id=user.id).order_by(Meal.meal_date.desc()).all():
        writer.writerow(["Meal", m.meal_date, m.food, m.meal_type, "", "", "", "", m.calories, m.protein, m.carbs, m.fat])
    return Response(output.getvalue(), mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=fittrack-data.csv"})

@app.errorhandler(404)
def not_found(_):
    return render_template("error.html", code=404, message="We couldn't find that page."), 404

@app.errorhandler(500)
def server_error(_):
    db.session.rollback()
    return render_template("error.html", code=500, message="Something went wrong. Please try again."), 500

with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG", "false").lower() == "true")
