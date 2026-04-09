from pymongo import MongoClient
from config import MONGO_URI, DB_NAME

client = MongoClient(MONGO_URI)
db = client[DB_NAME]

raw_signals = db["raw_signals"]
themes = db["themes"]
content_ideas = db["content_ideas"]
content_strategy = db["content_strategy"]