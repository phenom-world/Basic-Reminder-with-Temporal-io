# RemindMe

A reminder API built with FastAPI, Pydantic, and Temporal. Users can create reminder jobs that execute at scheduled times with support for cancellation, rescheduling, and automatic retries.

## Features

- **Create reminders** with validation (message, scheduled time, delivery channel)
- **Cancel reminders** before they execute
- **Reschedule reminders** to a new time
- **Automatic retries** on delivery failure (5 attempts with exponential backoff)
- **Multiple channels**: log output or file append
- **Pagination** on list endpoint with filtering
- **Comprehensive test coverage** for API and workflows
- **In-memory storage** for simplicity

## Architecture

- **FastAPI**: HTTP API with Pydantic validation
- **Temporal**: Workflow orchestration with durable timers
- **Activities**: Reminder delivery with configurable retry policies

## Setup

### Prerequisites

1. Python 3.11 or higher
2. Temporal server running locally

### Install Temporal

Option 1 - Temporal CLI (recommended):

```bash
temporal server start-dev
```

Option 2 - Docker:

```bash
docker run --rm -p 7233:7233 -p 8233:8233 temporalio/temporal server start-dev --ip 0.0.0.0
```

This will start:

- Temporal Server on port 7233
- Temporal UI on http://localhost:8233

### Install Dependencies

```bash
pip install -e .
```

## Running the Application

Use the development script to start all services:

```bash
./scripts/dev.sh
```

This starts:

- FastAPI server on http://localhost:8000
- Temporal worker listening on queue "remindme"

API documentation available at http://localhost:8000/docs

## API Endpoints

### Create Reminder

```bash
POST /reminders
Content-Type: application/json

{
  "user_id": "user123",
  "message": "Drink water",
  "run_at": "2025-11-11T15:00:00Z",
  "channel": "log"
}
```

**Validations:**

- `message`: 1-280 characters
- `run_at`: Must be at least 1 minute in the future
- `channel`: "log" or "file"

### Get Reminder

```bash
GET /reminders/{id}
```

Returns reminder with current status: `scheduled`, `sent`, `canceled`, or `failed`.

### Cancel Reminder

```bash
POST /reminders/{id}/cancel
```

Sends cancel signal to workflow. Only works for scheduled reminders.

### Reschedule Reminder

```bash
POST /reminders/{id}/reschedule
Content-Type: application/json

{
  "run_at": "2025-11-11T16:00:00Z"
}
```

Updates scheduled time. Only works for scheduled reminders.

### List Reminders

```bash
GET /reminders?user_id=user123&status=scheduled&limit=10&offset=0
```

Query parameters (optional):

- `user_id`: Filter by user
- `status`: Filter by status
- `limit`: Number of results per page (1-1000, default: 100)
- `offset`: Number of results to skip (default: 0)

Response includes pagination metadata:

```json
{
  "reminders": [...],
  "total": 42,
  "limit": 10,
  "offset": 0
}
```

## How It Works

### Workflow Execution

1. API receives reminder request and validates input
2. Reminder stored in memory with "scheduled" status
3. Temporal workflow started with unique ID
4. Workflow sleeps until scheduled time
5. Activity executes to deliver reminder
6. Status updated to "sent" on success

### Failure Handling

If the activity fails (e.g., message contains "FAIL"):

- Automatic retry with exponential backoff
- Initial interval: 5s
- Maximum interval: 60s
- Maximum attempts: 5
- Status set to "failed" if all retries exhausted

### Cancellation

Send cancel signal → workflow terminates gracefully → status set to "canceled"

### Rescheduling

Send reschedule signal with new time → workflow updates timer → continues execution

## Delivery Channels

- **log**: Prints reminder to console with timestamp
- **file**: Appends reminder to `sent_reminders.log`

## Testing

### Running Automated Tests

The project includes comprehensive test coverage for both API endpoints and Temporal workflows.

**Quick Start - Run API tests (no dependencies):**

```bash
pytest tests/test_api.py -v
```

**Run all tests (24 API tests + 12 workflow tests):**

```bash
pytest tests/ -v
```

**Note:** Workflow tests require network access to download the Temporal test server on first run. If you're running in a sandboxed environment or want to run tests quickly, use `pytest tests/test_api.py` to run only the API tests.

Run tests with verbose output:

```bash
pytest tests/ -v
```

Run tests with coverage:

```bash
pytest tests/ --cov=app --cov=workflows --cov-report=html
```

Run specific test files:

```bash
# API tests only (24 tests, no external dependencies)
pytest tests/test_api.py -v

# Workflow tests only (12 tests, requires network for Temporal test server)
pytest tests/test_workflow.py -v
```

Run specific test classes:

```bash
# Happy path integration tests
pytest tests/test_api.py::TestHappyPathIntegration -v

# Workflow lifecycle tests  (requires network)
pytest tests/test_workflow.py::TestWorkflowIntegration -v
```

Run a single test:

```bash
# Run just the happy path integration test
pytest tests/test_api.py::TestHappyPathIntegration::test_complete_happy_path -v
```

### Test Coverage

**API Tests (`tests/test_api.py`)**:

- ✅ Health check endpoint
- ✅ Create reminder (happy path + validation)
- ✅ Get reminder (success + 404)
- ✅ Cancel reminder
- ✅ Reschedule reminder
- ✅ List reminders with pagination
- ✅ Filter by user_id and status
- ✅ Complete integration flow

**Workflow Tests (`tests/test_workflow.py`)**:

- ✅ Workflow execution and timing
- ✅ Cancel signal handling
- ✅ Reschedule signal handling
- ✅ Multiple reschedules
- ✅ Activity failure and retry
- ✅ Different delivery channels
- ✅ Timezone handling
- ✅ Complete workflow lifecycle

### Manual Testing

Manual testing example:

```bash
# Create a reminder 2 minutes in future
curl -X POST http://localhost:8000/reminders \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "test-user",
    "message": "Test reminder",
    "run_at": "2025-11-11T14:05:00Z",
    "channel": "log"
  }'

# Get reminder status
curl http://localhost:8000/reminders/{id}

# List reminders with pagination
curl "http://localhost:8000/reminders?limit=10&offset=0"

# Filter reminders by user and status
curl "http://localhost:8000/reminders?user_id=test-user&status=scheduled"

# Reschedule reminder
curl -X POST http://localhost:8000/reminders/{id}/reschedule \
  -H "Content-Type: application/json" \
  -d '{
    "run_at": "2025-11-11T15:00:00Z"
  }'

# Cancel reminder
curl -X POST http://localhost:8000/reminders/{id}/cancel

# Test failure simulation (message with "FAIL" keyword)
curl -X POST http://localhost:8000/reminders \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "test-user",
    "message": "FAIL - This will fail",
    "run_at": "2025-11-11T14:05:00Z",
    "channel": "log"
  }'
```

## Project Structure

```
remindme/
├── app/
│   ├── main.py          # FastAPI application and routes
│   ├── models.py        # Pydantic schemas
│   └── storage.py       # In-memory storage
├── workflows/
│   ├── reminder_workflow.py  # Temporal workflow with signals
│   ├── activities.py         # Delivery activity
│   └── worker.py            # Temporal worker
├── tests/
│   ├── test_api.py
│   └── test_workflow.py
├── scripts/
│   └── dev.sh          # Development startup script
├── pyproject.toml
└── README.md
```

## Development Notes

- Temporal UI available at http://localhost:8233 for workflow inspection
- Reminders stored in memory (cleared on restart)
- Worker must be running for workflows to execute
- API validates all inputs with Pydantic before workflow creation
