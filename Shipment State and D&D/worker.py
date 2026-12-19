import asyncio
import os
import logging
import asyncpg
from temporalio.client import Client
from temporalio.worker import Worker
from activities import ShipmentActivities
from workflow import ShipmentLifecycleWorkflow

logging.basicConfig(level=logging.INFO)

async def start_worker():
    db_url = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/logistics")
    temporal_host = os.getenv("TEMPORAL_ADDRESS", "localhost:7233")
    
    print("Connecting to Database...")
    db_pool = await asyncpg.create_pool(dsn=db_url)
    
    print("Connecting to Temporal...")
    client = await Client.connect(temporal_host)
    
    activities = ShipmentActivities(db_pool)

    worker = Worker(
        client,
        task_queue="shipment-queue",
        workflows=[ShipmentLifecycleWorkflow],
        activities=[activities.evaluate_dd_and_audit]
    )

    print("Worker is listening for tasks...")
    try:
        await worker.run()
    finally:
        await db_pool.close()

if __name__ == "__main__":
    asyncio.run(start_worker())