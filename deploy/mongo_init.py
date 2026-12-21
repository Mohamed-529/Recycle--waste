"""Initialize the Compose replica set and a database-scoped application actor."""

import os
import time
from pathlib import Path

from pymongo import MongoClient
from pymongo.errors import OperationFailure, PyMongoError


def initialize() -> None:
    root = Path("/run/secrets/mongo_admin").read_text().strip()
    password = Path("/run/secrets/mongo_app_password").read_text().strip()
    name = os.environ["WASTE_MONGO_DATABASE"]
    with MongoClient("mongo:27017", username="loopline_admin", password=root,
                     authSource="admin", directConnection=True, serverSelectionTimeoutMS=1500) as mongo:
        for _ in range(75):
            try:
                hello = mongo.admin.command("hello")
                if not hello.get("setName"):
                    try:
                        mongo.admin.command("replSetInitiate", {
                            "_id": "loopline", "members": [{"_id": 0, "host": "mongo:27017"}],
                        })
                    except OperationFailure as error:
                        if error.code != 23:
                            raise
                elif hello.get("isWritablePrimary"):
                    database = mongo[name]
                    if not database.command("usersInfo", "loopline_api")["users"]:
                        database.command("createUser", "loopline_api", pwd=password,
                                         roles=[{"role": "readWrite", "db": name}])
                    print("Replica set and application principal ready.")
                    return
            except PyMongoError:
                pass
            time.sleep(2)
    raise SystemExit("Mongo bootstrap failed. Check the server and runtime secret configuration.")


if __name__ == "__main__":
    initialize()
