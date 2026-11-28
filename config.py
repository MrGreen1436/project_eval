import os
from dataclasses import dataclass
from dotenv import load_dotenv
load_dotenv()

@dataclass(frozen=True)
class Settings:
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    a2a_url: str = os.getenv("A2A_URL", "http://127.0.0.1:8765")
    api_url: str = os.getenv("API_URL", "http://127.0.0.1:8000")
    n8n_submission_webhook: str = os.getenv("N8N_SUBMISSION_WEBHOOK", "http://localhost:5678/webhook/proposal-submission")
    n8n_approval_webhook: str = os.getenv("N8N_APPROVAL_WEBHOOK", "http://localhost:5678/webhook/mentor-approved")
    # SQLite persistence (fallback) and Supabase Postgres (recommended for deployment)
    database_path: str = os.getenv("DATABASE_PATH", "data/projecteval.db")
    database_url: str = os.getenv("DATABASE_URL", "")

settings = Settings()
