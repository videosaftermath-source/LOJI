import os

from dotenv import load_dotenv
from pymongo import AsyncMongoClient

load_dotenv()

MONGO_URL = os.getenv("MONGO_URL")
ENVIRONMENT = os.getenv("ENVIRONMENT")

if not MONGO_URL:
    raise RuntimeError("MONGO_URL not set")

DB_NAME = "BETA" if ENVIRONMENT and ENVIRONMENT.lower() == "development" else "astro"

# Moving to a new cluster: with NEW_MONGO_URL set, the data is copied once at startup and the bot switches
# to it (see core/dbmove.py). Without it, nothing changes.
if os.getenv("NEW_MONGO_URL"):
    from core.dbmove import Resolve

    MONGO_URL = Resolve(MONGO_URL, os.getenv("NEW_MONGO_URL"), DB_NAME)

# Reads go to a secondary when the primary can't be reached (Atlas's free tier sometimes leaves one node
# unreachable from the host): the bot keeps reading tickets, config, etc. Writes still need the primary;
# a URL that sets readPreference itself wins. Transactions ask for the primary explicitly (economy).
client = AsyncMongoClient(
    MONGO_URL,
    maxIdleTimeMS=60000,
    minPoolSize=0,
    readPreference="primaryPreferred",
    serverSelectionTimeoutMS=15000,
)

db = client[DB_NAME]
