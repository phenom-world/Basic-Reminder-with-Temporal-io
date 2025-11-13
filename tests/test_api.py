"""
API tests for the RemindMe application.
Tests all endpoints including happy paths and edge cases.
"""
import pytest
from datetime import datetime, timedelta, timezone
from app.storage import storage


class TestHealthCheck:
    """Test the root/health check endpoint."""
    
    @pytest.mark.asyncio
    async def test_root_endpoint(self, client):
        """Test that the root endpoint returns welcome message."""
        response = await client.get("/")
        assert response.status_code == 200
        assert response.json() == {"message": "Welcome to the RemindMe API!"}


class TestCreateReminder:
    """Test reminder creation endpoint - Happy Path."""
    
    @pytest.mark.asyncio
    async def test_create_reminder_happy_path(self, client, future_time):
        """Happy path: Create a valid reminder."""
        payload = {
            "user_id": "user123",
            "message": "Drink water",
            "run_at": future_time.isoformat(),
            "channel": "log"
        }
        
        response = await client.post("/reminders", json=payload)
        
        assert response.status_code == 201
        data = response.json()
        
        # Verify response structure
        assert "id" in data
        assert data["user_id"] == "user123"
        assert data["message"] == "Drink water"
        assert data["channel"] == "log"
        assert data["status"] == "scheduled"
        assert "created_at" in data
        assert "updated_at" in data
        
        # Verify reminder is stored
        reminder = storage.get(data["id"])
        assert reminder is not None
        assert reminder.message == "Drink water"
    
    @pytest.mark.asyncio
    async def test_create_reminder_with_file_channel(self, client, future_time):
        """Happy path: Create reminder with file channel."""
        payload = {
            "user_id": "user456",
            "message": "Take a break",
            "run_at": future_time.isoformat(),
            "channel": "file"
        }
        
        response = await client.post("/reminders", json=payload)
        
        assert response.status_code == 201
        data = response.json()
        assert data["channel"] == "file"
    
    @pytest.mark.asyncio
    async def test_create_reminder_with_long_message(self, client, future_time):
        """Happy path: Create reminder with 280 character message."""
        long_message = "a" * 280
        payload = {
            "user_id": "user789",
            "message": long_message,
            "run_at": future_time.isoformat(),
            "channel": "log"
        }
        
        response = await client.post("/reminders", json=payload)
        
        assert response.status_code == 201
        data = response.json()
        assert data["message"] == long_message
    
    @pytest.mark.asyncio
    async def test_create_reminder_invalid_channel(self, client, future_time):
        """Validation: Invalid channel should fail."""
        payload = {
            "user_id": "user123",
            "message": "Test",
            "run_at": future_time.isoformat(),
            "channel": "email"  # Invalid channel
        }
        
        response = await client.post("/reminders", json=payload)
        assert response.status_code == 422
    
    @pytest.mark.asyncio
    async def test_create_reminder_message_too_long(self, client, future_time):
        """Validation: Message exceeding 280 chars should fail."""
        payload = {
            "user_id": "user123",
            "message": "a" * 281,  # Too long
            "run_at": future_time.isoformat(),
            "channel": "log"
        }
        
        response = await client.post("/reminders", json=payload)
        assert response.status_code == 422
    
    @pytest.mark.asyncio
    async def test_create_reminder_empty_message(self, client, future_time):
        """Validation: Empty message should fail."""
        payload = {
            "user_id": "user123",
            "message": "",
            "run_at": future_time.isoformat(),
            "channel": "log"
        }
        
        response = await client.post("/reminders", json=payload)
        assert response.status_code == 422
    
    @pytest.mark.asyncio
    async def test_create_reminder_past_time(self, client):
        """Validation: Past time should fail."""
        past_time = datetime.now(timezone.utc) - timedelta(hours=1)
        payload = {
            "user_id": "user123",
            "message": "Test",
            "run_at": past_time.isoformat(),
            "channel": "log"
        }
        
        response = await client.post("/reminders", json=payload)
        assert response.status_code == 422
    
    @pytest.mark.asyncio
    async def test_create_reminder_too_soon(self, client):
        """Validation: Time less than 1 minute in future should fail."""
        soon_time = datetime.now(timezone.utc) + timedelta(seconds=30)
        payload = {
            "user_id": "user123",
            "message": "Test",
            "run_at": soon_time.isoformat(),
            "channel": "log"
        }
        
        response = await client.post("/reminders", json=payload)
        assert response.status_code == 422


class TestGetReminder:
    """Test get reminder endpoint."""
    
    @pytest.mark.asyncio
    async def test_get_reminder_happy_path(self, client, future_time):
        """Happy path: Get an existing reminder."""
        # Create a reminder first
        payload = {
            "user_id": "user123",
            "message": "Test reminder",
            "run_at": future_time.isoformat(),
            "channel": "log"
        }
        create_response = await client.post("/reminders", json=payload)
        reminder_id = create_response.json()["id"]
        
        # Get the reminder
        response = await client.get(f"/reminders/{reminder_id}")
        
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == reminder_id
        assert data["message"] == "Test reminder"
        assert data["status"] == "scheduled"
    
    @pytest.mark.asyncio
    async def test_get_nonexistent_reminder(self, client):
        """Error case: Get non-existent reminder should return 404."""
        response = await client.get("/reminders/nonexistent-id")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()


class TestCancelReminder:
    """Test cancel reminder endpoint."""
    
    @pytest.mark.asyncio
    async def test_cancel_reminder_validation(self, client, future_time):
        """Test cancel endpoint returns expected error without Temporal."""
        # Create a reminder
        payload = {
            "user_id": "user123",
            "message": "Cancel me",
            "run_at": future_time.isoformat(),
            "channel": "log"
        }
        create_response = await client.post("/reminders", json=payload)
        reminder_id = create_response.json()["id"]
        
        # Try to cancel (will fail without Temporal connection)
        response = await client.post(f"/reminders/{reminder_id}/cancel")
        
        # We expect either 503 (Temporal not available) or success
        assert response.status_code in [200, 503]
    
    @pytest.mark.asyncio
    async def test_cancel_nonexistent_reminder(self, client):
        """Error case: Cancel non-existent reminder should return 404."""
        response = await client.post("/reminders/nonexistent-id/cancel")
        assert response.status_code == 404


class TestRescheduleReminder:
    """Test reschedule reminder endpoint."""
    
    @pytest.mark.asyncio
    async def test_reschedule_validation(self, client, future_time, far_future_time):
        """Test reschedule endpoint validation."""
        # Create a reminder
        payload = {
            "user_id": "user123",
            "message": "Reschedule me",
            "run_at": future_time.isoformat(),
            "channel": "log"
        }
        create_response = await client.post("/reminders", json=payload)
        reminder_id = create_response.json()["id"]
        
        # Try to reschedule
        reschedule_payload = {
            "run_at": far_future_time.isoformat()
        }
        response = await client.post(
            f"/reminders/{reminder_id}/reschedule",
            json=reschedule_payload
        )
        
        # We expect either 200 (success) or 503 (Temporal not available)
        assert response.status_code in [200, 503]
    
    @pytest.mark.asyncio
    async def test_reschedule_to_past_time(self, client, future_time):
        """Validation: Reschedule to past time should fail."""
        # Create a reminder
        payload = {
            "user_id": "user123",
            "message": "Test",
            "run_at": future_time.isoformat(),
            "channel": "log"
        }
        create_response = await client.post("/reminders", json=payload)
        reminder_id = create_response.json()["id"]
        
        # Try to reschedule to past
        past_time = datetime.now(timezone.utc) - timedelta(hours=1)
        reschedule_payload = {
            "run_at": past_time.isoformat()
        }
        response = await client.post(
            f"/reminders/{reminder_id}/reschedule",
            json=reschedule_payload
        )
        
        assert response.status_code == 422
    
    @pytest.mark.asyncio
    async def test_reschedule_nonexistent_reminder(self, client, future_time):
        """Error case: Reschedule non-existent reminder should return 404."""
        reschedule_payload = {
            "run_at": future_time.isoformat()
        }
        response = await client.post(
            "/reminders/nonexistent-id/reschedule",
            json=reschedule_payload
        )
        assert response.status_code == 404


class TestListReminders:
    """Test list reminders endpoint with pagination."""
    
    @pytest.mark.asyncio
    async def test_list_reminders_empty(self, client):
        """Happy path: List reminders when none exist."""
        response = await client.get("/reminders")
        
        assert response.status_code == 200
        data = response.json()
        assert data["reminders"] == []
        assert data["total"] == 0
        assert data["limit"] == 100
        assert data["offset"] == 0
    
    @pytest.mark.asyncio
    async def test_list_reminders_happy_path(self, client, future_time):
        """Happy path: List multiple reminders."""
        # Create multiple reminders
        for i in range(3):
            payload = {
                "user_id": f"user{i}",
                "message": f"Reminder {i}",
                "run_at": future_time.isoformat(),
                "channel": "log"
            }
            await client.post("/reminders", json=payload)
        
        # List all reminders
        response = await client.get("/reminders")
        
        assert response.status_code == 200
        data = response.json()
        assert len(data["reminders"]) == 3
        assert data["total"] == 3
    
    @pytest.mark.asyncio
    async def test_list_reminders_filter_by_user(self, client, future_time):
        """Happy path: Filter reminders by user_id."""
        # Create reminders for different users
        for user_id in ["user1", "user1", "user2"]:
            payload = {
                "user_id": user_id,
                "message": f"Reminder for {user_id}",
                "run_at": future_time.isoformat(),
                "channel": "log"
            }
            await client.post("/reminders", json=payload)
        
        # Filter by user1
        response = await client.get("/reminders?user_id=user1")
        
        assert response.status_code == 200
        data = response.json()
        assert len(data["reminders"]) == 2
        assert data["total"] == 2
        assert all(r["user_id"] == "user1" for r in data["reminders"])
    
    @pytest.mark.asyncio
    async def test_list_reminders_filter_by_status(self, client, future_time):
        """Happy path: Filter reminders by status."""
        # Create reminders
        reminder_ids = []
        for i in range(3):
            payload = {
                "user_id": "user123",
                "message": f"Reminder {i}",
                "run_at": future_time.isoformat(),
                "channel": "log"
            }
            response = await client.post("/reminders", json=payload)
            reminder_ids.append(response.json()["id"])
        
        # Manually update status of one reminder
        storage.update_status(reminder_ids[0], "sent")
        
        # Filter by scheduled status
        response = await client.get("/reminders?status=scheduled")
        
        assert response.status_code == 200
        data = response.json()
        assert len(data["reminders"]) == 2
        assert all(r["status"] == "scheduled" for r in data["reminders"])
        
        # Filter by sent status
        response = await client.get("/reminders?status=sent")
        data = response.json()
        assert len(data["reminders"]) == 1
        assert data["reminders"][0]["status"] == "sent"
    
    @pytest.mark.asyncio
    async def test_list_reminders_pagination(self, client, future_time):
        """Happy path: Test pagination with limit and offset."""
        # Create 5 reminders
        for i in range(5):
            payload = {
                "user_id": "user123",
                "message": f"Reminder {i}",
                "run_at": future_time.isoformat(),
                "channel": "log"
            }
            await client.post("/reminders", json=payload)
        
        # Get first page (limit 2)
        response = await client.get("/reminders?limit=2&offset=0")
        
        assert response.status_code == 200
        data = response.json()
        assert len(data["reminders"]) == 2
        assert data["total"] == 5
        assert data["limit"] == 2
        assert data["offset"] == 0
        
        # Get second page
        response = await client.get("/reminders?limit=2&offset=2")
        data = response.json()
        assert len(data["reminders"]) == 2
        assert data["total"] == 5
        assert data["offset"] == 2
        
        # Get third page
        response = await client.get("/reminders?limit=2&offset=4")
        data = response.json()
        assert len(data["reminders"]) == 1
        assert data["total"] == 5
    
    @pytest.mark.asyncio
    async def test_list_reminders_pagination_bounds(self, client, future_time):
        """Edge case: Test pagination boundary validation."""
        # Create one reminder
        payload = {
            "user_id": "user123",
            "message": "Test",
            "run_at": future_time.isoformat(),
            "channel": "log"
        }
        await client.post("/reminders", json=payload)
        
        # Test invalid limit (too high)
        response = await client.get("/reminders?limit=2000")
        assert response.status_code == 422
        
        # Test invalid limit (zero or negative)
        response = await client.get("/reminders?limit=0")
        assert response.status_code == 422
        
        # Test negative offset
        response = await client.get("/reminders?offset=-1")
        assert response.status_code == 422
        
        # Test valid high offset (beyond data)
        response = await client.get("/reminders?offset=100")
        assert response.status_code == 200
        data = response.json()
        assert len(data["reminders"]) == 0
        assert data["total"] == 1
    
    @pytest.mark.asyncio
    async def test_list_reminders_combined_filters(self, client, future_time):
        """Happy path: Combine user filter, status filter, and pagination."""
        # Create diverse reminders
        for user in ["user1", "user2"]:
            for i in range(3):
                payload = {
                    "user_id": user,
                    "message": f"Reminder {i}",
                    "run_at": future_time.isoformat(),
                    "channel": "log"
                }
                await client.post("/reminders", json=payload)
        
        # Filter by user and paginate
        response = await client.get("/reminders?user_id=user1&limit=2&offset=0")
        
        assert response.status_code == 200
        data = response.json()
        assert len(data["reminders"]) == 2
        assert data["total"] == 3
        assert all(r["user_id"] == "user1" for r in data["reminders"])


class TestHappyPathIntegration:
    """Integration test for the complete happy path flow."""
    
    @pytest.mark.asyncio
    async def test_complete_happy_path(self, client, future_time, far_future_time):
        """
        Complete happy path test:
        1. Create a reminder
        2. Get the reminder
        3. List reminders
        4. Reschedule the reminder
        5. Cancel the reminder
        """
        # Step 1: Create a reminder
        create_payload = {
            "user_id": "integration-user",
            "message": "Integration test reminder",
            "run_at": future_time.isoformat(),
            "channel": "log"
        }
        create_response = await client.post("/reminders", json=create_payload)
        assert create_response.status_code == 201
        
        reminder_data = create_response.json()
        reminder_id = reminder_data["id"]
        assert reminder_data["status"] == "scheduled"
        
        # Step 2: Get the reminder
        get_response = await client.get(f"/reminders/{reminder_id}")
        assert get_response.status_code == 200
        assert get_response.json()["id"] == reminder_id
        
        # Step 3: List reminders and verify it appears
        list_response = await client.get("/reminders?user_id=integration-user")
        assert list_response.status_code == 200
        list_data = list_response.json()
        assert list_data["total"] == 1
        assert list_data["reminders"][0]["id"] == reminder_id
        
        # Step 4: Reschedule the reminder (may fail without Temporal)
        reschedule_payload = {
            "run_at": far_future_time.isoformat()
        }
        reschedule_response = await client.post(
            f"/reminders/{reminder_id}/reschedule",
            json=reschedule_payload
        )
        # Accept both success and Temporal unavailable
        assert reschedule_response.status_code in [200, 503]
        
        # Step 5: Cancel the reminder (may fail without Temporal)
        cancel_response = await client.post(f"/reminders/{reminder_id}/cancel")
        # Accept both success and Temporal unavailable
        assert cancel_response.status_code in [200, 503]

