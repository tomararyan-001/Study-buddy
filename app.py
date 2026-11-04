import os
from dotenv import load_dotenv

# 1. LOAD ENV FIRST
load_dotenv(override=True)

# 2. THEN IMPORT MODULES
from flask import Flask, render_template
from flask_login import LoginManager, login_required, current_user
from models.db import get_user_by_id, tests_col
from routers.auth import auth_bp
from routers.schedule import schedule_bp
from routers.tutor import tutor_bp
from routers.tutor import SUBJECTS

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "super-secret-key-change-in-production")
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "auth.login"

@login_manager.user_loader
def load_user(user_id): return get_user_by_id(user_id)

app.register_blueprint(auth_bp, url_prefix="/auth")
app.register_blueprint(schedule_bp, url_prefix="/schedule")
app.register_blueprint(tutor_bp, url_prefix="/tutor")

@app.get("/subjects")
def get_subjects():
    return [{"id": k, "name": v[0], "accent": v[1]} for k, v in SUBJECTS.items()]

@app.get("/")
@login_required
def index():
    return render_template("index.html", user=current_user)

@app.get("/profile")
@login_required
def profile():
    return render_template("profile.html", user=current_user)

@app.get("/analytics")
@login_required
def analytics():
    user_tests = list(tests_col.find({"user_id": current_user.id}))
    total_tests = len(user_tests)
    passed_tests = sum(1 for t in user_tests if t["score"] in ["2/3", "3/3"])
    
    subj_scores = {"cs":0, "math":0, "science":0, "general":0}
    subj_counts = {"cs":0, "math":0, "science":0, "general":0}
    
    for t in user_tests:
        s = t["subject"]
        score = int(t["score"].split("/")[0])
        subj_scores[s] += score
        subj_counts[s] += 3 
        
    radar_data = []
    for s in ["cs", "math", "science", "general"]:
        if subj_counts[s] > 0:
            radar_data.append(round((subj_scores[s] / subj_counts[s]) * 100))
        else:
            radar_data.append(0)

    return render_template("analytics.html", total=total_tests, passed=passed_tests, user=current_user, radar=radar_data)

if __name__ == "__main__":
    app.run(debug=True, port=5000)