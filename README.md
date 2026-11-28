# ProjectEval — Student Project Proposal Evaluator
**Project 5 | Multi-Agent Systems with RAG**

A role-based application for evaluating student project proposals against a supplied rubric, resource limits and departmental guidelines. Students submit proposals and track progress. Admin/mentors inspect evidence and agent reports, then approve or request revisions.

## Features
- Separate **Student** and **Admin** dashboards with role-based access.
- Student registration, sign-in, password change and proposal history.
- Upload PDF/TXT proposals or paste proposal text.
- Google Gemini API for agent reasoning.
- Three specialist roles: Proposal Analyst, Budget Reviewer and Technical Reviewer.
- CrewAI sequential collaboration for Proposal Analyst and Budget Reviewer.
- LangGraph shared-state workflow and ordered orchestration.
- RAG retrieval from the supplied sample documents, with filename, section and relevance citations.
- A2A JSON-RPC `message/send` request to a separate FastAPI process; agent card at `/.well-known/agent.json`.
- Deterministic checks for the demo budget cap, team size, duration and evidence gaps.
- Human-in-the-loop mentor approval or rejection.
- SQLite persistence for users, submissions, evaluations and audit trail.
- FastAPI endpoints and exported n8n workflow for submission trigger, logging and approved email.
- `.env.example`; secrets are excluded from Git.

## Architecture
Student/Admin UI (Streamlit) → LangGraph workflow → TF-IDF RAG → CrewAI Proposal Analyst + Budget Reviewer → A2A JSON-RPC → separate Gemini Technical Reviewer process → conflict synthesis → mentor approval → n8n logging/email.

## Requirements
- Python 3.10–3.12 recommended.
- Google AI Studio Gemini API key.
- n8n (local or cloud) for the automation/email evidence.
- SMTP test account configured inside n8n for actual email delivery.

## Setup on Windows / VS Code
1. Extract the ZIP and open the project folder in VS Code.
2. Open a terminal in the project folder.
3. Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .venv\Scripts\activate
   ```
4. Install dependencies:
   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```
5. Copy `.env.example` to `.env`.
6. Get a Gemini key from Google AI Studio and paste it as `GEMINI_API_KEY=...` in `.env`. Do not add quotes and do not share/commit the key.
7. Open three terminals, all in the project folder, with the virtual environment activated.

### Terminal 1 — A2A specialist (separate process)
```powershell
python a2a_server.py
```
Check `http://127.0.0.1:8765/health` and `http://127.0.0.1:8765/.well-known/agent.json`.

### Terminal 2 — FastAPI service (for n8n)
```powershell
uvicorn api:app --host 0.0.0.0 --port 8000
```
Check `http://127.0.0.1:8000/health` and API docs at `http://127.0.0.1:8000/docs`.

### Terminal 3 — Streamlit application
```powershell
streamlit run app.py
```
Open the local URL displayed by Streamlit, usually `http://localhost:8501`.

## First login
- Admin username: `admin`
- Temporary admin password: `Admin@123`
- Change the password from the sidebar after signing in.
- Students create their own accounts using **Create student account**.

## How to use
1. Sign in as a student and submit a proposal.
2. Sign out and sign in as admin.
3. Select the submitted proposal and click **Run AI evaluation**.
4. Inspect the retrieved evidence and all three agent reviews.
5. Record a mentor approval or rejection with notes.
6. Sign in as the student to view the status and mentor feedback.
7. Configure/import the n8n workflow to log submissions and send the approved evaluation to a test inbox.

## n8n
See `n8n/README.md` and import `n8n/workflow.json`. Configure the API host and SMTP credentials. The workflow export is a template; external credentials and real inbox verification must be completed in your environment.

## API
- `GET /health`
- `POST /evaluate` — JSON: `{ "user_id": "...", "title": "...", "proposal_text": "..." }`
- `POST /approval` — JSON: `{ "evaluation_id": "...", "decision": "approve|reject", "mentor": "...", "notes": "..." }`
- `POST /n8n/log` — receives an automation log callback.

Interactive API docs: `http://127.0.0.1:8000/docs`.

## Evidence for assignment submission
Capture screenshots/logs of:
- RAG passages and source/section citations.
- CrewAI analyst and budget reviews.
- A2A agent card and a successful `/rpc` exchange from the separate process.
- A proposal that triggers a conflict/constraint flag.
- Mentor approval and mentor rejection paths.
- Actual approved-result email received in the configured test inbox.
- n8n execution history.

## Important limitations
- The supplied rubric, resource limits and guidelines are **demo documents**. Replace them with approved departmental documents before treating results as policy.
- TF-IDF is a lightweight local retriever, not a vector database.
- The A2A service uses an A2A-style JSON-RPC message contract and agent card; for strict interoperability with a specific A2A SDK/version, adapt it to that version's full task lifecycle.
- No real email can be sent until SMTP credentials and recipient are configured in n8n. Verify delivery in the inbox.
- AI scores and comments are advisory; the mentor is the final decision-maker.
