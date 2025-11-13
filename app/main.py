from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
from typing import Optional, List
from temporalio.client import Client
from app.models import ReminderCreate, Reminder, ReminderReschedule, ReminderListResponse
from app.storage import storage
from workflows.reminder_workflow import ReminderWorkflow
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)

temporal_client: Optional[Client] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global temporal_client
    temporal_client = await Client.connect("localhost:7233")
    logger.info("Connected to Temporal server")
    yield


app = FastAPI(
    title="RemindMe API",
    description="Reminder API with FastAPI and Temporal",
    version="0.1.0",
    lifespan=lifespan
)

@app.get("/")
async def root():
    """Root endpoint returning API information."""
    return {"message": "Welcome to the RemindMe API!"}

@app.post("/reminders", response_model=Reminder, status_code=201)
async def create_reminder(reminder_create: ReminderCreate):
    if not temporal_client:
        raise HTTPException(status_code=503, detail="Temporal client not available")

    reminder = storage.create(
        user_id=reminder_create.user_id,
        message=reminder_create.message,
        run_at=reminder_create.run_at,
        channel=reminder_create.channel,
    )

    try:
        await temporal_client.start_workflow(
            ReminderWorkflow.run,
            args=[reminder.id, reminder.run_at, reminder.message, reminder.channel],
            id=f"reminder-{reminder.id}",
            task_queue="remindme",
        )
        logger.info(f"Started workflow for reminder {reminder.id}")
    except Exception as e:
        logger.error(f"Failed to start workflow: {e}")
        raise HTTPException(status_code=500, detail="Failed to schedule reminder")

    return reminder


@app.get("/reminders/{reminder_id}", response_model=Reminder)
async def get_reminder(reminder_id: str):
    reminder = storage.get(reminder_id)
    if not reminder:
        raise HTTPException(status_code=404, detail="Reminder not found")

    if not temporal_client:
        return reminder

    try:
        handle = temporal_client.get_workflow_handle(f"reminder-{reminder_id}")
        describe = await handle.describe()

        if describe.status.name == "COMPLETED":
            result = await handle.result()
            if result in ["sent", "failed", "canceled"] and reminder.status != result:
                updated = storage.update_status(reminder_id, result)
                if updated:
                    reminder = updated
    except Exception as e:
        logger.warning(f"Could not get workflow status: {e}")

    return reminder


@app.post("/reminders/{reminder_id}/cancel", response_model=Reminder)
async def cancel_reminder(reminder_id: str):
    reminder = storage.get(reminder_id)
    if not reminder:
        raise HTTPException(status_code=404, detail="Reminder not found")

    if reminder.status != "scheduled":
        raise HTTPException(status_code=400, detail="Can only cancel scheduled reminders")

    if not temporal_client:
        raise HTTPException(status_code=503, detail="Temporal client not available")

    try:
        handle = temporal_client.get_workflow_handle(f"reminder-{reminder_id}")
        await handle.signal(ReminderWorkflow.cancel)
        logger.info(f"Sent cancel signal to reminder {reminder_id}")
    except Exception as e:
        logger.error(f"Failed to cancel workflow: {e}")
        raise HTTPException(status_code=500, detail="Failed to cancel reminder")

    updated = storage.update_status(reminder_id, "canceled")
    return updated if updated else reminder


@app.post("/reminders/{reminder_id}/reschedule", response_model=Reminder)
async def reschedule_reminder(reminder_id: str, reschedule: ReminderReschedule):
    reminder = storage.get(reminder_id)
    if not reminder:
        raise HTTPException(status_code=404, detail="Reminder not found")

    if reminder.status != "scheduled":
        raise HTTPException(status_code=400, detail="Can only reschedule scheduled reminders")

    if not temporal_client:
        raise HTTPException(status_code=503, detail="Temporal client not available")

    try:
        handle = temporal_client.get_workflow_handle(f"reminder-{reminder_id}")
        await handle.signal(ReminderWorkflow.reschedule, reschedule.run_at)
        logger.info(f"Sent reschedule signal to reminder {reminder_id}")
    except Exception as e:
        logger.error(f"Failed to reschedule workflow: {e}")
        raise HTTPException(status_code=500, detail="Failed to reschedule reminder")

    updated = storage.update_run_at(reminder_id, reschedule.run_at)
    return updated if updated else reminder


@app.get("/reminders", response_model=ReminderListResponse)
async def list_reminders(
    user_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0)
):
    reminders, total = storage.list(
        user_id=user_id,
        status=status,
        limit=limit,
        offset=offset
    )
    return ReminderListResponse(
        reminders=reminders,
        total=total,
        limit=limit,
        offset=offset
    )


@app.exception_handler(ValueError)
async def value_error_handler(request, exc):
    return JSONResponse(
        status_code=422,
        content={"detail": str(exc)}
    )
