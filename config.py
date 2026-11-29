import os
from dataclasses import dataclass
from dotenv import load_dotenv
load_dotenv()


def _get_config(key: str, default: str = "") -> str:
    val = os.getenv(key, "").strip()
    if not val:
        try:
            import streamlit as st
            if key in st.secrets:
                val = str(st.secrets[key]).strip()
                if val:
                    os.environ.setdefault(key, val)
        except Exception:
            pass
    return val or default


_db_path = _get_config("DATABASE_PATH", "data/projecteval.db")
_db_url = _get_config("DATABASE_URL", "")
if not _db_url and _db_path.startswith(("postgres://", "postgresql://")):
    _db_url = _db_path
    _db_path = "data/projecteval.db"


DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
RETIRED_GEMINI_MODELS = {
    "gemini-1.5-flash",
    "gemini-1.5-pro",
    "gemini-2.0-flash",
    "gemini-2.0-flash-exp",
    "gemini-2.0-flash-lite",
    "gemini-2.5-flash",
}

_model = _get_config("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
if _model in RETIRED_GEMINI_MODELS:
    _model = DEFAULT_GEMINI_MODEL
    os.environ["GEMINI_MODEL"] = _model


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str = _get_config("GEMINI_API_KEY", "")
    gemini_model: str = _model
    a2a_url: str = _get_config("A2A_URL", "http://127.0.0.1:8765")
    api_url: str = _get_config("API_URL", "http://127.0.0.1:8000")
    n8n_submission_webhook: str = _get_config("N8N_SUBMISSION_WEBHOOK", "http://localhost:5678/webhook/proposal-submission")
    n8n_approval_webhook: str = _get_config("N8N_APPROVAL_WEBHOOK", "http://localhost:5678/webhook/mentor-approved")
    # SQLite persistence (fallback) and Supabase Postgres (recommended for deployment)
    database_path: str = _db_path
    database_url: str = _db_url

settings = Settings()
