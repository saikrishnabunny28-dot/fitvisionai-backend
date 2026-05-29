"""
FitVisionAI — FastAPI Backend (Cloud Ready)
Deploy to Render / Railway / any cloud server.
All logic is self-contained — no dependency on local fitness_tracker folder.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List
import datetime
import json
import os

app = FastAPI(title="FitVisionAI API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory store (use a real DB like PostgreSQL for production)
_log: dict = {"days": {}}

# ─── Models ───────────────────────────────────────────────────────────────────

class UserProfile(BaseModel):
    name: str
    age: int
    weight_kg: float
    height_cm: float
    fitness_level: str
    goal: str

class BodyData(BaseModel):
    bmi: float
    bmi_category: str
    body_shape: str
    posture: str
    flexibility: str
    shoulder_hip_ratio: float = 1.0

class WorkoutLog(BaseModel):
    calories_burned: int
    completed: bool = True

class StepsLog(BaseModel):
    steps: int

# ─── Exercise Library ─────────────────────────────────────────────────────────

EXERCISES = {
    "chest":     { "beginner": ["Push-ups 3x10","Incline Push-ups 3x12","Chest Stretch 2x30s"],
                   "intermediate": ["Bench Press 4x10","Dumbbell Flyes 3x12","Push-ups 3x15"],
                   "advanced": ["Weighted Bench Press 5x8","Cable Flyes 4x12","Dips 4x15"] },
    "back":      { "beginner": ["Superman Hold 3x10","Resistance Band Row 3x12","Cat-Cow 2x10"],
                   "intermediate": ["Pull-ups 3x8","Dumbbell Row 4x10","Lat Pulldown 3x12"],
                   "advanced": ["Weighted Pull-ups 5x6","Barbell Row 4x10","T-Bar Row 4x12"] },
    "legs":      { "beginner": ["Bodyweight Squats 3x15","Lunges 3x10","Calf Raises 3x20"],
                   "intermediate": ["Goblet Squats 4x12","Romanian Deadlift 3x10","Leg Press 3x15"],
                   "advanced": ["Barbell Squats 5x8","Deadlifts 4x6","Bulgarian Split Squats 4x10"] },
    "shoulders": { "beginner": ["Arm Circles 3x20","Lateral Raises 3x12","Shoulder Press 3x10"],
                   "intermediate": ["Dumbbell OHP 4x10","Front Raises 3x12","Face Pulls 3x15"],
                   "advanced": ["Barbell OHP 5x6","Arnold Press 4x10","Upright Rows 4x12"] },
    "arms":      { "beginner": ["Bicep Curls 3x12","Tricep Dips 3x10","Hammer Curls 3x12"],
                   "intermediate": ["Barbell Curls 4x10","Skull Crushers 3x12","Concentration Curls 3x12"],
                   "advanced": ["Weighted Curls 5x8","Close-Grip Bench 4x10","Cable Curls 4x12"] },
    "core":      { "beginner": ["Plank 3x20s","Crunches 3x15","Leg Raises 3x10"],
                   "intermediate": ["Plank 3x45s","Russian Twists 3x20","Bicycle Crunches 3x20"],
                   "advanced": ["Plank 4x60s","Dragon Flag 3x8","Ab Wheel Rollout 4x10"] },
    "cardio":    { "beginner": ["Brisk Walk 20 min","Jumping Jacks 3x30","Step-ups 3x15"],
                   "intermediate": ["Jog 25 min","Jump Rope 3x2min","High Knees 3x30s"],
                   "advanced": ["Run 30 min","HIIT Sprints 8x30s","Burpees 4x15"] },
    "rest":      { "beginner": ["Full Rest Day","Light Stretching 10 min","Deep Breathing 5 min"],
                   "intermediate": ["Active Recovery Walk 15 min","Foam Rolling 10 min","Yoga 15 min"],
                   "advanced": ["Active Recovery Run 20 min","Mobility Work 15 min","Ice Bath optional"] },
}

WEEKLY_SPLIT = {
    "weight_loss":  ["cardio","legs","cardio","core","cardio","chest","rest"],
    "muscle_gain":  ["chest","back","legs","shoulders","arms","core","rest"],
    "maintenance":  ["cardio","chest","legs","core","back","arms","rest"],
}

# ─── Health Check ─────────────────────────────────────────────────────────────

@app.get("/")
def root():
    return {"status": "FitVisionAI API is running", "version": "1.0.0"}

# ─── BMI ──────────────────────────────────────────────────────────────────────

@app.post("/bmi")
def calculate_bmi(profile: UserProfile):
    h = profile.height_cm / 100
    bmi = round(profile.weight_kg / (h ** 2), 1)
    if bmi < 18.5:   cat = "Underweight"
    elif bmi < 25:   cat = "Normal"
    elif bmi < 30:   cat = "Overweight"
    else:            cat = "Obese"
    return {"bmi": bmi, "category": cat}

# ─── Workout Plan ─────────────────────────────────────────────────────────────

@app.post("/workout-plan")
def workout_plan(body: BodyData, goal: str = "weight_loss", level: str = "beginner"):
    day_idx = datetime.date.today().weekday()
    split   = WEEKLY_SPLIT.get(goal, WEEKLY_SPLIT["weight_loss"])
    muscle  = split[day_idx]
    exs     = EXERCISES.get(muscle, EXERCISES["rest"]).get(level, EXERCISES["rest"]["beginner"])

    notes = []
    if body.flexibility == "Low":
        exs = [EXERCISES["core"][level][0]] + exs
        notes.append("⚠️ Low flexibility — added core warm-up.")
    if body.posture == "Needs Improvement":
        exs = [EXERCISES["back"][level][0]] + exs
        notes.append("⚠️ Posture issue — added back exercise.")
    if body.bmi_category in ("Overweight", "Obese"):
        exs = exs + [EXERCISES["cardio"][level][0]]
        notes.append("ℹ️ BMI suggests extra cardio.")

    base_cal = {"beginner": 150, "intermediate": 250, "advanced": 380}
    est_cal  = base_cal.get(level, 200) + len(exs) * 15

    return {
        "date":              str(datetime.date.today()),
        "day":               datetime.date.today().strftime("%A"),
        "muscle_group":      muscle.capitalize(),
        "level":             level.capitalize(),
        "exercises":         exs,
        "notes":             notes,
        "estimated_calories": est_cal,
    }

# ─── Log Workout ──────────────────────────────────────────────────────────────

@app.post("/log-workout")
def log_workout(data: WorkoutLog):
    today = str(datetime.date.today())
    day   = _log["days"].setdefault(today, {})
    day["workout_done"]    = data.completed
    day["calories_burned"] = data.calories_burned
    return {"status": "success", "message": f"Workout logged: {data.calories_burned} kcal"}

# ─── Log Steps ────────────────────────────────────────────────────────────────

@app.post("/log-steps")
def log_steps(data: StepsLog):
    today = str(datetime.date.today())
    _log["days"].setdefault(today, {})["steps"] = data.steps
    return {"status": "success", "steps": data.steps}

# ─── Fitness Score ────────────────────────────────────────────────────────────

@app.get("/fitness-score")
def fitness_score():
    today  = datetime.date.today()
    last_7 = [(today - datetime.timedelta(days=i)).isoformat() for i in range(7)]
    days   = _log.get("days", {})

    workouts = sum(1 for d in last_7 if days.get(d, {}).get("workout_done", False))
    avg_steps = sum(days.get(d, {}).get("steps", 0) for d in last_7) / 7
    avg_cal   = sum(days.get(d, {}).get("calories_burned", 0) for d in last_7) / 7

    c_score = (workouts / 7) * 100
    s_score = min(avg_steps / 10000 * 100, 100)
    k_score = min(avg_cal / 400 * 100, 100)
    total   = round(c_score * 0.4 + s_score * 0.35 + k_score * 0.25, 1)

    grade = ("🏆 Excellent" if total >= 80 else "💪 Good" if total >= 60
             else "📈 Fair" if total >= 40 else "🔰 Needs Work")

    return {
        "fitness_score":        total,
        "grade":                grade,
        "workouts_last_7_days": workouts,
        "avg_daily_steps":      round(avg_steps),
        "avg_calories_burned":  round(avg_cal),
        "consistency_score":    round(c_score, 1),
        "steps_score":          round(s_score, 1),
        "calorie_score":        round(k_score, 1),
    }

# ─── Daily Log ────────────────────────────────────────────────────────────────

@app.get("/daily-log")
def daily_log():
    today = str(datetime.date.today())
    days  = _log.get("days", {})
    result = []
    for i in range(6, -1, -1):
        d     = (datetime.date.today() - datetime.timedelta(days=i)).isoformat()
        entry = days.get(d, {})
        result.append({
            "date":            d,
            "workout_done":    entry.get("workout_done", False),
            "calories_burned": entry.get("calories_burned", 0),
            "steps":           entry.get("steps", 0),
            "is_today":        d == today,
        })
    return {"days": result}

# ─── Reminders ────────────────────────────────────────────────────────────────

@app.get("/reminders")
def reminders():
    return {
        "meal":    {"breakfast": "08:00", "lunch": "13:00", "dinner": "19:00"},
        "water":   ["09:00", "11:00", "15:00", "17:00", "21:00"],
        "workout": "07:00",
        "sleep":   "22:30",
        "inactivity_minutes": 60,
    }
