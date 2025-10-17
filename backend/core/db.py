from pymongo import MongoClient
import os
from dotenv import load_dotenv

load_dotenv()  # .env dosyasından URI alır

client = MongoClient(os.getenv("MONGO_URI"))
db = client[os.getenv("MONGO_DBNAME", "llm-testing")]

def get_db():
    return db
