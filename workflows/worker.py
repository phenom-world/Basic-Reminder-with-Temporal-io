import asyncio
import logging
from temporalio.client import Client
from temporalio.worker import Worker
from workflows.reminder_workflow import ReminderWorkflow
from workflows.activities import send_activity

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)


async def main():
    client = await Client.connect("localhost:7233")

    logger.info("Connected to Temporal server")

    worker = Worker(
        client,
        task_queue="remindme",
        workflows=[ReminderWorkflow],
        activities=[send_activity],
    )

    logger.info("Worker started, listening on task queue 'remindme'")
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
