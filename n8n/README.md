# n8n workflow setup

Import `workflow.json` into n8n. It contains two webhook paths:

1. `proposal-submission`: accepts `{ "user_id": "...", "title": "...", "proposal_text": "..." }`, calls `POST http://host.docker.internal:8000/evaluate`, and returns the evaluation. Change the host URL if n8n is not running in Docker Desktop.
2. `mentor-approved`: accepts `{ "evaluation_id": "...", "decision": "approve", "mentor": "...", "notes": "...", "email": "test-inbox@example.com" }`. It records the mentor decision through the API and routes approved decisions to the email node.

## Required configuration
- Start the FastAPI service on port 8000.
- Set the HTTP Request node URL to the reachable API host.
- Configure SMTP credentials on the Send Approved Evaluation Email node. Use a test inbox you control; credentials are not included.
- Replace the placeholder recipient with your test inbox or pass `email` in the webhook body.
- Activate both webhook workflows and use their production URLs.
- Verify the actual message in the test inbox. A successful n8n node status alone is not proof of receipt.

The app's admin dashboard records mentor decisions in SQLite. To invoke the n8n email path after approval, POST to the `mentor-approved` webhook with the proposal ID, decision, mentor, notes and recipient email. Never commit SMTP credentials or API keys.
