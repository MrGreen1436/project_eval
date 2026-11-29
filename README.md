# ProjectEval — Student Project Proposal Advisor
**Multi-Agent Systems with RAG**

A role-based multi-agent application for evaluating student project proposals against a departmental rubric, resource catalogue, and project guidelines. Students submit proposals and view feedback; mentors/admins inspect retrieved evidence, individual agent reports, conflict escalations, and revised proposal recommendations before approving or requesting revisions.

---

## Agent Roles & Collaboration
1. **Proposal Analyst** (`agents.py` — CrewAI): Identifies project requirements and scores problem clarity, relevance, innovation, and deliverables against `documents/rubric.md` and `documents/departmental_guidelines.md`, citing source filename and section.
2. **Feasibility & Budget Reviewer** (`agents.py` — CrewAI sequential, receives Proposal Analyst output): Evaluates constraints against `documents/resources.md` (2–4 students, 8–12 weeks, INR 15,000 cap, itemized costs, open-source preference, paid-service contingency) and separates explicit violations from missing information.
3. **Review Agent / Technical Reviewer** (`a2a_server.py` — separate FastAPI A2A JSON-RPC service): Receives the proposal, retrieved RAG evidence, and both prior agent reports (`prior_reviews`). Verifies prior agent claims against the evidence, **corrects or escalates any unsupported or contradictory claims**, checks technical feasibility and testing strategy, and suggests revisions.
4. **Conflict Synthesis & Revised Proposal Node** (`workflow.py` — LangGraph `combine_node`): Runs deterministic policy checks, surfaces conflicts/escalations, generates an evidence-backed **evaluation summary** and **revised proposal recommendations**, and gates final decisions behind **human mentor review**.

See [workflow_diagram.md](workflow_diagram.md) for the end-to-end orchestration flow.

---

## RAG Pipeline (`rag.py`)
1. **Indexing & Chunking:** Loads Markdown policy documents in `documents/` (`rubric.md`, `resources.md`, `departmental_guidelines.md`) and splits each document by Markdown headings (`#`, `##`, `###`) while preserving `(source, section)` metadata.
2. **Retrieval:** Uses TF-IDF (`ngram_range=(1, 2)`, English stop-words, sublinear TF) and cosine similarity to retrieve the top-`k` (`k=5`) relevant passages per proposal.
3. **Grounded Generation & Citations:** Retrieved passages are formatted as `[filename | section] text` and passed to all three agents, which are instructed to cite `filename + section` and state missing/absent evidence rather than inventing facts.
4. **Fallback Escalation:** If RAG returns no supporting passages (`citations` empty), `combine_node` flags `"RAG found no relevant supporting passages. Human review is required."`

---

## Sample Documents & Demonstration Evidence
- `documents/rubric.md` — Departmental scoring criteria (0–5) and verdict guideline.
- `documents/resources.md` — Team size (2–4), duration (8–12 weeks), and INR 15,000 budget cap.
- `documents/departmental_guidelines.md` — Engineering depth, testing, privacy, and mentor sign-off rules.
- `documents/sample_proposal.txt` — Compliant proposal (`Campus Lost-and-Found Tracker`, 10 weeks, team of 3, INR 2,000).
- `documents/sample_conflict_proposal.txt` — Conflict/failure test case (`Autonomous Campus Drone Delivery Fleet`, INR 107,000 > INR 15,000 cap, missing team size/duration/contingency/testing) that triggers agent escalation, deterministic budget/guideline flags, revised proposal recommendations, and mandatory mentor review.

Run automated verification tests:
```powershell
.venv\Scripts\python.exe -m pytest tests/test_rag.py
```

---

## Configuration (`.env`)
Copy `.env.example` to `.env` (never commit `.env` or API keys):
- `GEMINI_API_KEY` — Google AI Studio Gemini API key.
- `GEMINI_MODEL` — Default `gemini-3.8-flash` (current free-tier Gemini model).
- `DATABASE_URL` — Optional Supabase Postgres connection URI (`?sslmode=require`) for persistent cloud storage; falls back to local SQLite (`DATABASE_PATH=data/projecteval.db`) when unset.
- `A2A_URL` — Default `http://127.0.0.1:8765`.
- `API_URL` — Default `http://127.0.0.1:8000`.

---

## Setup & Run Locally (Python)
1. Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and set `GEMINI_API_KEY` (and optionally `DATABASE_URL`).
3. Start the three processes (or run `streamlit run app.py` alone, which auto-starts `a2a_server.py` if not already running):
   ```powershell
   python a2a_server.py
   uvicorn api:app --host 0.0.0.0 --port 8000
   streamlit run app.py
   ```
4. Open `http://localhost:8501`. Default admin login: `admin` / `Admin@123` (change password from the sidebar).

---

## Docker Build & Run
A multi-process container setup is provided in `Dockerfile`, `start.sh`, and `docker-compose.yml` (includes `n8n` on port `5678`):
```powershell
docker compose up --build
```
Or build and run the app image directly:
```powershell
docker build -t projecteval .
docker run -p 8501:8501 -p 8000:8000 --env-file .env projecteval
```

---

## Free Cloud Deployment (Streamlit Community Cloud + Supabase)
1. Create a Supabase project and copy the Postgres pooler URI (`DATABASE_URL`).
2. Push this repository to GitHub (credentials stay out via `.gitignore`).
3. On [share.streamlit.io](https://share.streamlit.io), create an app pointing to `app.py` on `main`.
4. Add `GEMINI_API_KEY`, `GEMINI_MODEL`, and `DATABASE_URL` in **App Settings → Secrets**.
5. Deploy — `app.py` automatically launches `a2a_server.py` in the background and persists all data in Supabase.
