import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
import os

async def test_mongo():
    uri = "mongodb://localhost:27017"
    print(f"Testing connection to {uri}")
    try:
        client = AsyncIOMotorClient(uri, serverSelectionTimeoutMS=2000)
        await client.admin.command("ping")
        print("MongoDB connection SUCCESS!")
    except Exception as e:
        print(f"MongoDB connection FAILED: {e}")

if __name__ == "__main__":
    asyncio.run(test_mongo())
