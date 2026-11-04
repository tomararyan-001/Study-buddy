from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
import pdfplumber
from bson.objectid import ObjectId
from models.db import classes_col
from services.gcal import schedule_calendar_event

schedule_bp = Blueprint('schedule', __name__)

@schedule_bp.get("/<subject_id>")
@login_required
def get_syllabus(subject_id):
    classes = list(classes_col.find({"user_id": current_user.id, "subject": subject_id}).sort("time", 1))
    display_topics = []
    for c in classes:
        display_topics.append({
            "id": str(c["_id"]), "title": c["title"],
            "time": c["time"].replace('T', ' ') if c.get("time") else "",
            "score": c.get("score"), "status": c.get("status", "pending")
        })
    return jsonify({"topics": display_topics})

@schedule_bp.post("/")
@login_required
def schedule_class():
    subj = request.form.get("subject")
    topic_title = request.form.get("topic")
    sched_time = request.form.get("time")
    f = request.files.get("file")
    
    text_context = ""
    if f:
        if f.filename.lower().endswith(".pdf"):
            with pdfplumber.open(f.stream) as pdf:
                text_context = "\n".join(page.extract_text() or "" for page in pdf.pages)[:12000]
        else:
            text_context = f.read().decode("utf-8")[:12000]
            
    classes_col.insert_one({
        "user_id": current_user.id, "subject": subj, "title": topic_title,
        "context": text_context, "time": sched_time, "score": None, "status": "pending"
    })
    if sched_time: schedule_calendar_event(current_user.email, topic_title, sched_time)
    return jsonify(success=True)

@schedule_bp.post("/delete")
@login_required
def delete_class():
    class_id = request.form.get("id")
    if class_id: classes_col.delete_one({"_id": ObjectId(class_id), "user_id": current_user.id})
    return jsonify(success=True)