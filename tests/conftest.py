import pytest
import pytest_asyncio
from datetime import datetime, timedelta, timezone
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, MagicMock
from app import main
from app.main import app
from app.storage import storage
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker
from workflows.reminder_workflow import ReminderWorkflow
from workflows.activities import send_activity


@pytest.fixture(autouse=True)
def clear_storage():
    """Clear storage before each test."""
    storage._reminders.clear()
    yield
    storage._reminders.clear()


@pytest.fixture(autouse=True)
def mock_temporal_client():
    """Mock the Temporal client for all tests."""
    # Create a mock client
    mock_client = AsyncMock()
    mock_client.start_workflow = AsyncMock(return_value=MagicMock())
    mock_handle = MagicMock()
    mock_handle.signal = AsyncMock()
    mock_client.get_workflow_handle = MagicMock(return_value=mock_handle)
    
    # Replace the global temporal_client
    original_client = main.temporal_client
    main.temporal_client = mock_client
    
    yield mock_client
    
    # Restore original client
    main.temporal_client = original_client


@pytest_asyncio.fixture
async def client():
    """Create an async HTTP client for testing."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def future_time():
    """Return a datetime 2 minutes in the future."""
    return datetime.now(timezone.utc) + timedelta(minutes=2)


@pytest.fixture
def far_future_time():
    """Return a datetime 1 hour in the future."""
    return datetime.now(timezone.utc) + timedelta(hours=1)


@pytest_asyncio.fixture
async def workflow_env():
    """Create a Temporal workflow test environment."""
    async with await WorkflowEnvironment.start_time_skipping() as env:
        yield env


@pytest_asyncio.fixture
async def worker(workflow_env):
    """Create a Temporal worker for testing."""
    worker = Worker(
        workflow_env.client,
        task_queue="test-remindme",
        workflows=[ReminderWorkflow],
        activities=[send_activity],
    )
    return worker

