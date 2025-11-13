"""
Workflow tests for the RemindMe application.
Tests Temporal workflow execution, signals, and activity behavior.
"""
import pytest
from datetime import datetime, timedelta, timezone
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker
from workflows.reminder_workflow import ReminderWorkflow
from workflows.activities import send_activity
import asyncio


class TestReminderWorkflow:
    """Test the reminder workflow execution."""
    
    @pytest.mark.asyncio
    async def test_workflow_sends_reminder_happy_path(self, workflow_env):
        """Happy path: Workflow successfully sends a reminder after delay."""
        async with Worker(
            workflow_env.client,
            task_queue="test-remindme",
            workflows=[ReminderWorkflow],
            activities=[send_activity],
        ):
            # Schedule reminder 10 seconds in the future (workflow time)
            run_at = workflow_env.get_current_time() + timedelta(seconds=10)
            
            handle = await workflow_env.client.start_workflow(
                ReminderWorkflow.run,
                args=["test-id", run_at, "Test message", "log"],
                id="test-workflow-happy-path",
                task_queue="test-remindme",
            )
            
            # Fast-forward time
            await workflow_env.sleep(11)
            
            # Workflow should complete with "sent" status
            result = await handle.result()
            assert result == "sent"
    
    @pytest.mark.asyncio
    async def test_workflow_handles_immediate_execution(self, workflow_env):
        """Edge case: Workflow handles time that has already passed."""
        async with Worker(
            workflow_env.client,
            task_queue="test-remindme",
            workflows=[ReminderWorkflow],
            activities=[send_activity],
        ):
            # Schedule reminder in the past
            run_at = workflow_env.get_current_time() - timedelta(seconds=5)
            
            handle = await workflow_env.client.start_workflow(
                ReminderWorkflow.run,
                args=["test-id", run_at, "Past message", "log"],
                id="test-workflow-past-time",
                task_queue="test-remindme",
            )
            
            # Should execute immediately
            result = await asyncio.wait_for(handle.result(), timeout=5)
            assert result == "sent"
    
    @pytest.mark.asyncio
    async def test_workflow_cancel_signal(self, workflow_env):
        """Happy path: Cancel signal stops workflow execution."""
        async with Worker(
            workflow_env.client,
            task_queue="test-remindme",
            workflows=[ReminderWorkflow],
            activities=[send_activity],
        ):
            # Schedule reminder far in the future
            run_at = workflow_env.get_current_time() + timedelta(hours=1)
            
            handle = await workflow_env.client.start_workflow(
                ReminderWorkflow.run,
                args=["test-id", run_at, "Cancel me", "log"],
                id="test-workflow-cancel",
                task_queue="test-remindme",
            )
            
            # Send cancel signal
            await handle.signal(ReminderWorkflow.cancel)
            
            # Wait a bit for signal to be processed
            await workflow_env.sleep(1)
            
            # Workflow should complete with "canceled" status
            result = await handle.result()
            assert result == "canceled"
    
    @pytest.mark.asyncio
    async def test_workflow_reschedule_signal(self, workflow_env):
        """Happy path: Reschedule signal updates execution time."""
        async with Worker(
            workflow_env.client,
            task_queue="test-remindme",
            workflows=[ReminderWorkflow],
            activities=[send_activity],
        ):
            # Schedule reminder 1 hour in the future
            original_time = workflow_env.get_current_time() + timedelta(hours=1)
            
            handle = await workflow_env.client.start_workflow(
                ReminderWorkflow.run,
                args=["test-id", original_time, "Reschedule me", "log"],
                id="test-workflow-reschedule",
                task_queue="test-remindme",
            )
            
            # Wait a bit
            await workflow_env.sleep(5)
            
            # Reschedule to 10 seconds from now
            new_time = workflow_env.get_current_time() + timedelta(seconds=10)
            await handle.signal(ReminderWorkflow.reschedule, new_time)
            
            # Fast-forward to new time
            await workflow_env.sleep(15)
            
            # Workflow should complete with "sent" status
            result = await handle.result()
            assert result == "sent"
    
    @pytest.mark.asyncio
    async def test_workflow_multiple_reschedules(self, workflow_env):
        """Edge case: Multiple reschedule signals."""
        async with Worker(
            workflow_env.client,
            task_queue="test-remindme",
            workflows=[ReminderWorkflow],
            activities=[send_activity],
        ):
            # Schedule reminder far in the future
            original_time = workflow_env.get_current_time() + timedelta(hours=2)
            
            handle = await workflow_env.client.start_workflow(
                ReminderWorkflow.run,
                args=["test-id", original_time, "Multi reschedule", "log"],
                id="test-workflow-multi-reschedule",
                task_queue="test-remindme",
            )
            
            # First reschedule
            await workflow_env.sleep(1)
            first_reschedule = workflow_env.get_current_time() + timedelta(hours=1)
            await handle.signal(ReminderWorkflow.reschedule, first_reschedule)
            
            # Second reschedule (sooner)
            await workflow_env.sleep(1)
            second_reschedule = workflow_env.get_current_time() + timedelta(seconds=10)
            await handle.signal(ReminderWorkflow.reschedule, second_reschedule)
            
            # Fast-forward to second reschedule time
            await workflow_env.sleep(15)
            
            # Workflow should complete with "sent" status
            result = await handle.result()
            assert result == "sent"
    
    @pytest.mark.asyncio
    async def test_workflow_cancel_after_reschedule(self, workflow_env):
        """Edge case: Cancel after reschedule should still cancel."""
        async with Worker(
            workflow_env.client,
            task_queue="test-remindme",
            workflows=[ReminderWorkflow],
            activities=[send_activity],
        ):
            # Schedule reminder
            original_time = workflow_env.get_current_time() + timedelta(hours=1)
            
            handle = await workflow_env.client.start_workflow(
                ReminderWorkflow.run,
                args=["test-id", original_time, "Reschedule then cancel", "log"],
                id="test-workflow-reschedule-cancel",
                task_queue="test-remindme",
            )
            
            # Reschedule
            await workflow_env.sleep(1)
            new_time = workflow_env.get_current_time() + timedelta(minutes=30)
            await handle.signal(ReminderWorkflow.reschedule, new_time)
            
            await workflow_env.sleep(1)
            
            # Cancel
            await handle.signal(ReminderWorkflow.cancel)
            
            await workflow_env.sleep(1)
            
            # Workflow should complete with "canceled" status
            result = await handle.result()
            assert result == "canceled"
    
    @pytest.mark.asyncio
    async def test_workflow_with_file_channel(self, workflow_env):
        """Happy path: Workflow sends reminder to file channel."""
        async with Worker(
            workflow_env.client,
            task_queue="test-remindme",
            workflows=[ReminderWorkflow],
            activities=[send_activity],
        ):
            run_at = workflow_env.get_current_time() + timedelta(seconds=5)
            
            handle = await workflow_env.client.start_workflow(
                ReminderWorkflow.run,
                args=["test-id", run_at, "File test", "file"],
                id="test-workflow-file-channel",
                task_queue="test-remindme",
            )
            
            await workflow_env.sleep(10)
            
            result = await handle.result()
            assert result == "sent"


class TestActivityFailureAndRetry:
    """Test activity failure handling and retry behavior."""
    
    @pytest.mark.asyncio
    async def test_activity_failure_with_retry(self, workflow_env):
        """Test that activities with failures are retried."""
        async with Worker(
            workflow_env.client,
            task_queue="test-remindme",
            workflows=[ReminderWorkflow],
            activities=[send_activity],
        ):
            # Use "FAIL" keyword to trigger failure
            run_at = workflow_env.get_current_time() + timedelta(seconds=5)
            
            handle = await workflow_env.client.start_workflow(
                ReminderWorkflow.run,
                args=["test-id", run_at, "FAIL - test failure", "log"],
                id="test-workflow-failure",
                task_queue="test-remindme",
            )
            
            # Fast-forward through retries
            await workflow_env.sleep(300)  # Allow time for all retry attempts
            
            # Should eventually fail after exhausting retries
            result = await handle.result()
            assert result == "failed"
    
    @pytest.mark.asyncio
    async def test_activity_success_after_no_failure(self, workflow_env):
        """Test normal activity execution without failures."""
        async with Worker(
            workflow_env.client,
            task_queue="test-remindme",
            workflows=[ReminderWorkflow],
            activities=[send_activity],
        ):
            run_at = workflow_env.get_current_time() + timedelta(seconds=5)
            
            handle = await workflow_env.client.start_workflow(
                ReminderWorkflow.run,
                args=["test-id", run_at, "Normal message", "log"],
                id="test-workflow-normal",
                task_queue="test-remindme",
            )
            
            await workflow_env.sleep(10)
            
            result = await handle.result()
            assert result == "sent"


class TestWorkflowTimingBehavior:
    """Test workflow timing and scheduling behavior."""
    
    @pytest.mark.asyncio
    async def test_workflow_waits_for_scheduled_time(self, workflow_env):
        """Test that workflow waits until scheduled time before executing."""
        async with Worker(
            workflow_env.client,
            task_queue="test-remindme",
            workflows=[ReminderWorkflow],
            activities=[send_activity],
        ):
            # Schedule 30 seconds in the future
            run_at = workflow_env.get_current_time() + timedelta(seconds=30)
            
            handle = await workflow_env.client.start_workflow(
                ReminderWorkflow.run,
                args=["test-id", run_at, "Wait test", "log"],
                id="test-workflow-wait",
                task_queue="test-remindme",
            )
            
            # Advance only 20 seconds
            await workflow_env.sleep(20)
            
            # Workflow should still be running
            describe = await handle.describe()
            assert describe.status.name == "RUNNING"
            
            # Advance past scheduled time
            await workflow_env.sleep(15)
            
            # Now it should complete
            result = await handle.result()
            assert result == "sent"
    
    @pytest.mark.asyncio
    async def test_workflow_with_timezone_aware_datetime(self, workflow_env):
        """Test workflow handles timezone-aware datetime correctly."""
        async with Worker(
            workflow_env.client,
            task_queue="test-remindme",
            workflows=[ReminderWorkflow],
            activities=[send_activity],
        ):
            # Use timezone-aware datetime
            run_at = datetime.now(timezone.utc) + timedelta(seconds=5)
            
            handle = await workflow_env.client.start_workflow(
                ReminderWorkflow.run,
                args=["test-id", run_at, "Timezone test", "log"],
                id="test-workflow-timezone",
                task_queue="test-remindme",
            )
            
            await workflow_env.sleep(10)
            
            result = await handle.result()
            assert result == "sent"


class TestWorkflowIntegration:
    """Integration tests for complete workflow scenarios."""
    
    @pytest.mark.asyncio
    async def test_complete_workflow_lifecycle(self, workflow_env):
        """
        Complete workflow lifecycle test:
        1. Start workflow with scheduled time
        2. Reschedule to sooner time
        3. Verify execution at new time
        """
        async with Worker(
            workflow_env.client,
            task_queue="test-remindme",
            workflows=[ReminderWorkflow],
            activities=[send_activity],
        ):
            # Start with distant future time
            original_time = workflow_env.get_current_time() + timedelta(hours=1)
            
            handle = await workflow_env.client.start_workflow(
                ReminderWorkflow.run,
                args=["integration-test", original_time, "Integration message", "log"],
                id="test-workflow-integration",
                task_queue="test-remindme",
            )
            
            # Verify workflow is running
            describe = await handle.describe()
            assert describe.status.name == "RUNNING"
            
            # Reschedule to much sooner
            await workflow_env.sleep(1)
            new_time = workflow_env.get_current_time() + timedelta(seconds=10)
            await handle.signal(ReminderWorkflow.reschedule, new_time)
            
            # Wait for execution
            await workflow_env.sleep(15)
            
            # Verify completion
            result = await handle.result()
            assert result == "sent"
            
            describe = await handle.describe()
            assert describe.status.name == "COMPLETED"

