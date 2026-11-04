from flask import Blueprint, request, jsonify, render_template, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import login_user, logout_user, login_required, current_user
from models.db import users_col, User

auth_bp = Blueprint('auth', __name__)

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET": return render_template("login.html")
    data = request.json
    user_dict = users_col.find_one({"email": data.get("email")})
    if user_dict and check_password_hash(user_dict["password"], data.get("password")):
        login_user(User(user_dict))
        return jsonify(success=True)
    return jsonify(error="Invalid credentials"), 401

@auth_bp.post("/register")
def register():
    data = request.json
    if users_col.find_one({"email": data.get("email")}): return jsonify(error="Email already exists"), 400
    user_id = users_col.insert_one({
        "name": data.get("name"),
        "email": data.get("email"),
        "course": data.get("course"),
        "age": data.get("age"),
        "password": generate_password_hash(data.get("password"))
    }).inserted_id
    login_user(User(users_col.find_one({"_id": user_id})))
    return jsonify(success=True)

@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for('auth.login'))