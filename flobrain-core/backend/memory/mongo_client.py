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


def _ms(name, default):
    try:
        return max(1, int(os.environ.get(name, default)))
    except ValueError:
        return default


# Fail fast when Mongo is unreachable. PyMongo's defaults wait 30 seconds to
# find a server and never time out a socket, which ties up a web worker per
# request (and /api/dashboard/health/ is public). Override with env vars.
client = MongoClient(
    f"mongodb://{auth}{host}:{port}/",
    serverSelectionTimeoutMS=_ms("MONGO_SERVER_SELECTION_TIMEOUT_MS", 2000),
    connectTimeoutMS=_ms("MONGO_CONNECT_TIMEOUT_MS", 2000),
    socketTimeoutMS=_ms("MONGO_SOCKET_TIMEOUT_MS", 15000),
)
db = client["flobrain"]
