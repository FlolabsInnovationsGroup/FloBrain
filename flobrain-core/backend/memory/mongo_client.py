import os
from urllib.parse import quote_plus

from pymongo import MongoClient

host = os.environ.get("MONGO_HOST", "localhost")
port = os.environ.get("MONGO_PORT", "27017")
username = os.environ.get("MONGO_USERNAME", "")
password = os.environ.get("MONGO_PASSWORD", "")

# Credentials are optional so a local Mongo without auth keeps working; servers
# reachable from a network should require a login (workflow-db compose does).
auth = f"{quote_plus(username)}:{quote_plus(password)}@" if username and password else ""

client = MongoClient(f"mongodb://{auth}{host}:{port}/")
db = client["flobrain"]
