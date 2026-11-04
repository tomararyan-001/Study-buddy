from flask import Blueprint, request, jsonify, Response
from flask_login import login_required, current_user
import base64
from bson.objectid import ObjectId
from services.llm import ask_stream_with_context, VISION_MODEL
from models.db import classes_col, tests_col

tutor_bp = Blueprint('tutor', __name__)

SUBJECTS = {
    "general": ("General", "#3D5A80", "Everyday academic questions and study tips."),
    "science": ("Science", "#1F9D74", "Physics, Chemistry and Biology."),
    "math":    ("Mathematics", "#2F6FDE", "Solve step by step, show every line of working."),
    "cs":      ("Computer Science", "#7B4FD1", "Use fenced code blocks, explain code line by line.")
}

def system_prompt(subject_id, role="chat", topic="", context="", test_type="written"):
    name, _, style = SUBJECTS.get(subject_id, SUBJECTS["general"])
    base = "You are Study Buddy, a friendly AI tutor. Use plain language and Markdown. Write formulas in LaTeX using $...$ and $$...$$. "
    
    # Strictly limit PDF context extraction to prevent Payload Too Large errors
    safe_context = context[:2500] if context else ""
    
    if role == "tutor":
        prompt = base + f"Teach the topic: '{topic}' for the {name} syllabus. Be engaging, break it down clearly. "
        if safe_context: prompt += f"\n\nReference material:\n{safe_context}"
        return prompt
    elif role == "examiner":
        if test_type == "mcq": return base + f"Based on '{topic}' in {name}, generate a 3-question MCQ test with options A, B, C, D. Output ONLY questions and options, numbered 1 to 3."
        return base + f"Based on '{topic}' in {name}, generate a 3-question written test. Output ONLY questions, numbered 1 to 3."
    elif role == "evaluator":
        return base + f"Evaluate answers for '{topic}'. Give constructive feedback. Give final score out of 3 (format X/3). If score is 2 or 3, end with exactly 'PASSED'. If 1 or 0, end with 'NEEDS REVIEW'."
    return base + f"Section: {name}. {style}"

def get_active_class(subj, class_id=None):
    query = {"user_id": current_user.id, "subject": subj}
    if class_id and class_id != "null":
        try:
            query["_id"] = ObjectId(class_id)
        except:
            query["status"] = "pending"
    else:
        query["status"] = "pending"
    return classes_col.find_one(query, sort=[("time", 1)])

@tutor_bp.post("/teach")
@login_required
def tutor_teach():
    subj = request.form.get("subject")
    active_class = get_active_class(subj, request.form.get("class_id"))
    
    if not active_class: return Response("No classes scheduled yet!", mimetype="text/plain")
        
    messages = [
        {"role": "system", "content": system_prompt(subj, "tutor", active_class["title"], active_class.get("context", ""))},
        {"role": "user", "content": "Please start today's lesson."}
    ]
    return Response(ask_stream_with_context(messages, current_user.id, subj), mimetype="text/plain")

@tutor_bp.post("/test")
@login_required
def tutor_test():
    d = request.get_json()
    subj, test_type = d.get("subject"), d.get("test_type", "written")
    active_class = get_active_class(subj, d.get("class_id"))
    
    if not active_class: return Response("No topics available.", mimetype="text/plain")
    
    messages = [
        {"role": "system", "content": system_prompt(subj, "examiner", active_class["title"], test_type=test_type)},
        {"role": "user", "content": f"Generate the {test_type} test now."}
    ]
    
    user_id = current_user.id
    class_id = active_class["_id"]
    
    def generate():
        full_test = ""
        # FIX: include_history=False prevents the LLM from trying to read the massive lesson history
        for chunk in ask_stream_with_context(messages, user_id, subj, include_history=False):
            full_test += chunk
            yield chunk
        if "System Error" not in full_test:
            classes_col.update_one({"_id": class_id}, {"$set": {"current_test_text": full_test}})
            
    return Response(generate(), mimetype="text/plain")

@tutor_bp.post("/evaluate")
@login_required
def tutor_evaluate():
    d = request.get_json()
    subj, student_answers = d.get("subject"), d.get("answers", "")
    active_class = get_active_class(subj, d.get("class_id"))
    
    if not active_class: return Response("No test to evaluate.", mimetype="text/plain")
    
    prompt = f"Questions:\n{active_class.get('current_test_text', '')}\n\nStudent Answers:\n{student_answers}"
    messages = [
        {"role": "system", "content": system_prompt(subj, "evaluator", active_class["title"])},
        {"role": "user", "content": prompt}
    ]
    
    user_id = current_user.id
    class_id = active_class["_id"]
    topic_title = active_class["title"]
    
    def generate():
        full_eval = ""
        # FIX: include_history=False
        for chunk in ask_stream_with_context(messages, user_id, subj, include_history=False):
            full_eval += chunk
            yield chunk
            
        if "System Error" not in full_eval:
            score_val = "0/3"
            if "3/3" in full_eval: score_val = "3/3"
            elif "2/3" in full_eval: score_val = "2/3"
            elif "1/3" in full_eval: score_val = "1/3"
            
            tests_col.insert_one({"user_id": user_id, "subject": subj, "topic": topic_title, "score": score_val})
            updates = {"score": score_val}
            if "PASSED" in full_eval: updates["status"] = "completed"
            classes_col.update_one({"_id": class_id}, {"$set": updates})
            
    return Response(generate(), mimetype="text/plain")

@tutor_bp.post("/chat")
@login_required
def chat():
    d = request.get_json()
    subj = d.get("subject")
    messages = [{"role": "system", "content": system_prompt(subj)}, {"role": "user", "content": d["message"]}]
    return Response(ask_stream_with_context(messages, current_user.id, subj), mimetype="text/plain")