import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, List
from datetime import datetime
import asyncpg
from temporalio.client import Client
from activities import MilestoneEvent
from workflow import ShipmentLifecycleWorkflow

app = FastAPI(title="Logistics API")

# Setup configuration variables
TEMPORAL_HOST = os.getenv("TEMPORAL_ADDRESS", "localhost:7233")
DB_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/logistics")

# Basic data models
class MilestoneRequest(BaseModel):
    event_id: str
    container_id: str
    milestone: str
    occurred_at_iso: datetime
    carrier_scac: str
    port_unlocode: str

# Connect to DB and Temporal when server starts
@app.on_event("startup")
async def startup_event():
    app.state.temporal = await Client.connect(TEMPORAL_HOST)
    app.state.db_pool = await asyncpg.create_pool(dsn=DB_URL)

@app.on_event("shutdown")
async def shutdown_event():
    await app.state.db_pool.close()

@app.post("/v1/milestones")
async def ingest_milestone(payload: MilestoneRequest):
    # Convert Pydantic request to Temporal event
    event = MilestoneEvent(
        event_id=payload.event_id,
        container_id=payload.container_id.upper(),
        milestone=payload.milestone.upper(),
        occurred_at_iso=payload.occurred_at_iso.isoformat(),
        carrier_scac=payload.carrier_scac.upper(),
        port_unlocode=payload.port_unlocode.upper()
    )
    
    workflow_id = f"shipment-{event.container_id}"

    try:
        # Start the workflow if it doesn't exist, otherwise just send the signal
        handle = await app.state.temporal.start_workflow(
            ShipmentLifecycleWorkflow.run,
            event.container_id,
            id=workflow_id,
            task_queue="shipment-queue",
            start_signal="ingest_milestone",
            start_signal_args=[event]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return {"status": "SUCCESS", "workflow_id": workflow_id}

@app.get("/v1/shipments/{container_id}")
async def get_shipment(container_id: str):
    query = "SELECT * FROM shipments WHERE container_id = $1"
    async with app.state.db_pool.acquire() as conn:
        row = await conn.fetchrow(query, container_id.upper())
        
    if row is None:
        raise HTTPException(status_code=404, detail="Not Found")
        
    return dict(row)