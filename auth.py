import hashlib, hmac, os, sqlite3, uuid
from database import get_connection, PG_INTEGRITY_ERROR

INTEGRITY_ERRORS = (sqlite3.IntegrityError, PG_INTEGRITY_ERROR) if PG_INTEGRITY_ERROR else (sqlite3.IntegrityError,)

def _hash(password, salt=None):
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 180000)
    return salt.hex() + "$" + digest.hex()

def _verify(password, stored):
    try:
        salt_hex, digest_hex = stored.split("$", 1)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), 180000)
        return hmac.compare_digest(actual.hex(), digest_hex)
    except Exception:
        return False

def ensure_admin():
    con = get_connection()
    row = con.execute("SELECT id FROM users WHERE username='admin'").fetchone()
    if not row:
        con.execute("INSERT INTO users(id,name,username,email,password_hash,role) VALUES(?,?,?,?,?,?)",
                    (str(uuid.uuid4()),"Project Admin","admin","admin@projecteval.local",_hash("Admin@123"),"admin"))
        con.commit()
    con.close()

def authenticate(username, password):
    con = get_connection()
    row = con.execute("SELECT * FROM users WHERE LOWER(username)=LOWER(?)", (username,)).fetchone()
    con.close()
    if row and _verify(password, row["password_hash"]):
        return {"id":row["id"],"name":row["name"],"username":row["username"],"email":row["email"],"role":row["role"]}
    return None

def register_user(name, username, email, password):
    con = get_connection()
    try:
        con.execute("INSERT INTO users(id,name,username,email,password_hash,role) VALUES(?,?,?,?,?,?)",
                    (str(uuid.uuid4()),name,username,email,_hash(password),"user"))
        con.commit()
        return True, "Account created. Sign in to continue."
    except INTEGRITY_ERRORS:
        return False, "Username or email is already registered."
    finally:
        con.close()

def change_password(user_id, old_password, new_password):
    if len(new_password) < 8:
        return False, "New password must contain at least 8 characters."
    con = get_connection()
    row = con.execute("SELECT password_hash FROM users WHERE id=?", (user_id,)).fetchone()
    if not row or not _verify(old_password, row["password_hash"]):
        con.close()
        return False, "Current password is incorrect."
    con.execute("UPDATE users SET password_hash=? WHERE id=?", (_hash(new_password),user_id))
    con.commit()
    con.close()
    return True, "Password updated."
