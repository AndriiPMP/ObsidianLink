import os
from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.server_api import ServerApi

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI")
MONGODB_DB = os.getenv("MONGODB_DB", "obsidian_base")
MONGODB_COLLECTION = os.getenv("MONGODB_COLLECTION", "obsidian_base")
MONGODB_VECTOR_INDEX = os.getenv("MONGODB_VECTOR_INDEX", "obsidian_vector_index")
MONGODB_VECTOR_DIMENSIONS = int(os.getenv("MONGODB_VECTOR_DIMENSIONS", "4096"))

mongo_client = MongoClient(MONGODB_URI, server_api=ServerApi("1"))
