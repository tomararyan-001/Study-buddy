import os
from pymongo import MongoClient
from flask_login import UserMixin
from bson.objectid import ObjectId

client = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017/"))
db = client.study_buddy

users_col = db.users
classes_col = db.classes
messages_col = db.messages
tests_col = db.tests

class User(UserMixin):
    def __init__(self, user_dict):
        self.id = str(user_dict["_id"])
        self.email = user_dict["email"]
        self.name = user_dict.get("name", "")

def get_user_by_id(user_id):
    user_dict = users_col.find_one({"_id": ObjectId(user_id)})
    if user_dict: return User(user_dict)
    return None
