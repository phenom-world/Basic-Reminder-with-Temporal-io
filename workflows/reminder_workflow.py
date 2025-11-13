from temporalio import workflow
from temporalio.common import RetryPolicy
from datetime import datetime, timedelta, timezone
from workflows.activities import send_activity
import logging

logger = logging.getLogger(__name__)


@workflow.defn
class ReminderWorkflow:
    def __init__(self):
        self._canceled = False
        self._new_run_at: datetime | None = None

    @workflow.run
    async def run(self, reminder_id: str, run_at: datetime, message: str, channel: str) -> str:
        workflow.logger.info(f"ReminderWorkflow started for {reminder_id}, scheduled for {run_at}")

        current_run_at = run_at

        while True:
            if self._canceled:
                workflow.logger.info(f"Reminder {reminder_id} canceled")
                return "canceled"

            if self._new_run_at:
                current_run_at = self._new_run_at
                self._new_run_at = None
                workflow.logger.info(f"Reminder {reminder_id} rescheduled to {current_run_at}")

            now = workflow.now()
            if current_run_at.tzinfo is None:
                current_run_at = current_run_at.replace(tzinfo=timezone.utc)

            if now.tzinfo is None:
                now = now.replace(tzinfo=timezone.utc)

            delay = (current_run_at - now).total_seconds()

            if delay > 0:
                try:
                    await workflow.wait_condition(
                        lambda: self._canceled or self._new_run_at is not None,
                        timeout=timedelta(seconds=delay)
                    )
                except TimeoutError:
                    pass

                if self._canceled:
                    workflow.logger.info(f"Reminder {reminder_id} canceled during wait")
                    return "canceled"

                if self._new_run_at:
                    continue

            try:
                await workflow.execute_activity(
                    send_activity,
                    args=[message, channel],
                    start_to_close_timeout=timedelta(seconds=30),
                    retry_policy=RetryPolicy(
                        initial_interval=timedelta(seconds=5),
                        maximum_interval=timedelta(seconds=60),
                        maximum_attempts=5,
                    ),
                )
                workflow.logger.info(f"Reminder {reminder_id} sent successfully")
                return "sent"
            except Exception as e:
                workflow.logger.error(f"Reminder {reminder_id} failed after retries: {e}")
                return "failed"

    @workflow.signal
    async def cancel(self):
        self._canceled = True

    @workflow.signal
    async def reschedule(self, new_run_at: datetime):
        self._new_run_at = new_run_at
