import json, sqlite3, uuid
from datetime import datetime, timezone
from pathlib import Path
from config import settings

try:
    import psycopg2
    import psycopg2.extras
    PG_INTEGRITY_ERROR = psycopg2.IntegrityError
except ImportError:
    psycopg2 = None
    PG_INTEGRITY_ERROR = ()


class _PgConnection:
    """Thin wrapper around psycopg2 connection to match sqlite3's ? placeholder and execute() API."""
    def __init__(self, dsn: str):
        kwargs = {"connect_timeout": 10}
        if "sslmode=" not in dsn:
            kwargs["sslmode"] = "require"
        self._con = psycopg2.connect(dsn, **kwargs)

    def execute(self, sql: str, params=()):
        cur = self._con.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(sql.replace("?", "%s"), params)
        return cur

    def executescript(self, sql: str):
        cur = self._con.cursor()
        for stmt in sql.split(";"):
            stmt = stmt.strip()
            if stmt:
                cur.execute(stmt)
        cur.close()

    def commit(self):
        self._con.commit()

    def close(self):
        self._con.close()


def get_connection():
    if settings.database_url:
        if psycopg2 is None:
            raise RuntimeError("psycopg2-binary is required when DATABASE_URL is set.")
        return _PgConnection(settings.database_url)
    Path(settings.database_path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(settings.database_path, timeout=20)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con

def init_db():
    con=get_connection()
    con.executescript("""
    CREATE TABLE IF NOT EXISTS users(
      id TEXT PRIMARY KEY, name TEXT NOT NULL, username TEXT NOT NULL UNIQUE,
      email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'user',
      created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS proposals(
      id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id),
      title TEXT NOT NULL, content TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'submitted',
      evaluation_json TEXT, mentor TEXT, decision_notes TEXT, created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS audit_log(
      id TEXT PRIMARY KEY, proposal_id TEXT, actor TEXT, action TEXT, details TEXT, created_at TEXT
    );
    """)
    con.commit(); con.close()

def _now(): return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

def create_proposal(user_id,title,content):
    pid=str(uuid.uuid4()); now=_now()
    con=get_connection()
    con.execute("INSERT INTO proposals(id,user_id,title,content,status,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
                (pid,user_id,title,content,"submitted",now,now))
    con.commit(); con.close()
    return pid

def _proposal_dict(row):
    d=dict(row)
    d["evaluation"]=json.loads(d.pop("evaluation_json")) if d.get("evaluation_json") else None
    return d

def list_user_proposals(user_id):
    con=get_connection()
    rows=con.execute("""SELECT p.*,u.name student_name FROM proposals p JOIN users u ON u.id=p.user_id
                        WHERE p.user_id=? ORDER BY p.created_at DESC""",(user_id,)).fetchall()
    con.close(); return [_proposal_dict(r) for r in rows]

def list_all_proposals():
    con=get_connection()
    rows=con.execute("""SELECT p.*,u.name student_name FROM proposals p JOIN users u ON u.id=p.user_id
                        ORDER BY CASE p.status WHEN 'evaluated' THEN 0 WHEN 'submitted' THEN 1 ELSE 2 END,p.created_at DESC""").fetchall()
    con.close(); return [_proposal_dict(r) for r in rows]

def get_proposal(pid):
    con=get_connection()
    row=con.execute("""SELECT p.*,u.name student_name,u.email student_email FROM proposals p JOIN users u ON u.id=p.user_id WHERE p.id=?""",(pid,)).fetchone()
    con.close(); return _proposal_dict(row) if row else None

def save_evaluation(pid,result):
    con=get_connection(); now=_now()
    con.execute("UPDATE proposals SET evaluation_json=?,status='evaluated',updated_at=? WHERE id=?",
                (json.dumps(result,ensure_ascii=False),now,pid))
    con.execute("INSERT INTO audit_log VALUES(?,?,?,?,?,?)",(str(uuid.uuid4()),pid,"system","AI_EVALUATION", "Evaluation generated",now))
    con.commit(); con.close()

def decide_proposal(pid,decision,mentor,notes):
    if decision not in ("approved","rejected"): raise ValueError("Invalid decision")
    con=get_connection(); now=_now()
    con.execute("UPDATE proposals SET status=?,mentor=?,decision_notes=?,updated_at=? WHERE id=?",
                (decision,mentor,notes,now,pid))
    con.execute("INSERT INTO audit_log VALUES(?,?,?,?,?,?)",(str(uuid.uuid4()),pid,mentor,decision.upper(),notes,now))
    con.commit(); con.close()

def dashboard_stats():
    con=get_connection()
    total=con.execute("SELECT COUNT(*) n FROM proposals").fetchone()["n"]
    counts={r["status"]:r["n"] for r in con.execute("SELECT status,COUNT(*) n FROM proposals GROUP BY status").fetchall()}
    con.close()
    return {"total":total,"pending":counts.get("submitted",0)+counts.get("evaluated",0),
            "approved":counts.get("approved",0),"rejected":counts.get("rejected",0)}
