import pymongo


class Database:
    def __init__(self, uri: str = None, db_name: str = None):
        self.uri = uri or "mongodb://192.168.1.11:27017/"
        self.db_name = db_name or "resonance"
        self.client = pymongo.MongoClient(self.uri)
        self.db = self.client[self.db_name]

    def get_collection(self, collection_name: str):
        return self.db[collection_name]
