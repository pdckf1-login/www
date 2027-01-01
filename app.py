import os
import json
import sqlite3
import secrets
import hashlib
import hmac
from datetime import datetime, timezone
from functools import wraps
from flask import Flask, request, jsonify, render_template, g

app = Flask(__name__)
DB_PATH = os.environ.get("DATABASE_PATH", "formula1_v2.sqlite3")
ADMIN_PHONE = "0758878297"
ADMIN_PASSWORD = "Prince700"
SESSION_HOURS = int(os.environ.get("SESSION_HOURS", "168"))

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

@app.teardown_appcontext
def close_db(_error):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL,
      phone TEXT NOT NULL UNIQUE,
      password_hash TEXT NOT NULL,
      salt TEXT NOT NULL,
      referral TEXT,
      is_admin INTEGER NOT NULL DEFAULT 0,
      created_at TEXT NOT NULL,
      state_json TEXT NOT NULL DEFAULT '{}'
    );
    CREATE TABLE IF NOT EXISTS sessions (
      token_hash TEXT PRIMARY KEY,
      user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      expires_at TEXT NOT NULL
    );
    """)

    salt = secrets.token_hex(16)
    pw_hash = hashlib.pbkdf2_hmac(
        "sha256", ADMIN_PASSWORD.encode(), salt.encode(), 260000
    ).hex()

    existing = conn.execute(
        "SELECT id FROM users WHERE phone=?", (ADMIN_PHONE,)
    ).fetchone()

    if existing:
        conn.execute(
            """UPDATE users
               SET name=?, password_hash=?, salt=?, is_admin=1
               WHERE phone=?""",
            ("Shakila Admin", pw_hash, salt, ADMIN_PHONE)
        )
    else:
        conn.execute(
            """INSERT INTO users
               (name,phone,password_hash,salt,is_admin,created_at)
               VALUES(?,?,?,?,1,?)""",
            ("Shakila Admin", ADMIN_PHONE, pw_hash, salt,
             datetime.now(timezone.utc).isoformat())
        )

    conn.commit()
    conn.close()

def hash_password(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 260000).hex()

def user_payload(row):
    return {"id": row["id"], "name": row["name"], "phone": row["phone"],
            "is_admin": bool(row["is_admin"]), "created_at": row["created_at"][:10]}

def get_current_user():
    auth = request.headers.get("Authorization", "")
    token = auth[7:] if auth.startswith("Bearer ") else ""
    if not token:
        return None
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    row = db().execute("""SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id
                          WHERE s.token_hash=? AND s.expires_at>?""",
                       (token_hash, datetime.now(timezone.utc).isoformat())).fetchone()
    return row

def require_auth(admin=False):
    def decorator(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            user = get_current_user()
            if not user:
                return jsonify(error="Please sign in again."), 401
            if admin and not user["is_admin"]:
                return jsonify(error="Administrator access required."), 403
            g.current_user = user
            return fn(*args, **kwargs)
        return wrapped
    return decorator

@app.get("/")
def home():
    return render_template("index.html")

@app.get("/health")
def health():
    return jsonify(status="ok", service="Formula 1 V2")

@app.post("/api/register")
def register():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    phone = "".join(c for c in str(data.get("phone", "")) if c.isdigit())
    password = str(data.get("password", ""))
    referral = str(data.get("referral", "")).strip()
    if len(name) < 2 or len(phone) < 9 or len(phone) > 12 or len(password) < 8:
        return jsonify(error="Enter your name, a valid phone number, and a password of at least 8 characters."), 400
    if phone == ADMIN_PHONE:
        return jsonify(error="This phone number is reserved for the administrator. Use Login."), 409
    conn = db()
    if conn.execute("SELECT 1 FROM users WHERE phone=?", (phone,)).fetchone():
        return jsonify(error="An account with this phone number already exists. Please log in."), 409
    salt = secrets.token_hex(16)
    pw_hash = hash_password(password, salt)
    initial_state = {"balance": 0, "totalEarned": 0, "totalInvested": 0, "activeInvestments": [],
                     "transactions": [], "depositQueue": [], "withdrawalQueue": [], "disabledPlans": [],
                     "approvedInvites": 0, "claimedVips": [], "lastCheckInDate": None}
    cur = conn.execute("""INSERT INTO users(name,phone,password_hash,salt,referral,is_admin,created_at,state_json)
                          VALUES(?,?,?,?,?,0,?,?)""",
                       (name, phone, pw_hash, salt, referral, datetime.now(timezone.utc).isoformat(),
                        json.dumps(initial_state)))
    conn.commit()
    row = conn.execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone()
    return create_session(row)

@app.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}
    phone = "".join(c for c in str(data.get("phone", "")) if c.isdigit())
    password = str(data.get("password", ""))
    row = db().execute("SELECT * FROM users WHERE phone=?", (phone,)).fetchone()
    if not row or not hmac.compare_digest(hash_password(password, row["salt"]), row["password_hash"]):
        return jsonify(error="Incorrect phone number or password."), 401
    return create_session(row)

def create_session(row):
    token = secrets.token_urlsafe(40)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    from datetime import timedelta
    expiry = (datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS)).isoformat()
    db().execute("INSERT INTO sessions(token_hash,user_id,expires_at) VALUES(?,?,?)",
                 (token_hash, row["id"], expiry))
    db().commit()
    try:
        state_data = json.loads(row["state_json"] or "{}")
    except Exception:
        state_data = {}
    return jsonify(token=token, user=user_payload(row), is_admin=bool(row["is_admin"]), state=state_data)

@app.get("/api/me")
@require_auth()
def me():
    row = g.current_user
    try:
        state_data = json.loads(row["state_json"] or "{}")
    except Exception:
        state_data = {}
    return jsonify(user=user_payload(row), is_admin=bool(row["is_admin"]), state=state_data)

@app.put("/api/state")
@require_auth()
def update_state():
    data = request.get_json(silent=True) or {}
    state_data = data.get("state")
    if not isinstance(state_data, dict):
        return jsonify(error="Invalid account state."), 400
    # Never accept privilege escalation or identity changes from browser state.
    state_data.pop("isAdmin", None)
    state_data.pop("loggedIn", None)
    db().execute("UPDATE users SET state_json=? WHERE id=?",
                 (json.dumps(state_data, separators=(",", ":")), g.current_user["id"]))
    db().commit()
    return jsonify(ok=True)

@app.get("/api/admin/users")
@require_auth(admin=True)
def admin_users():
    rows = db().execute("SELECT id,name,phone,is_admin,created_at FROM users ORDER BY id DESC").fetchall()
    return jsonify(users=[user_payload(r) for r in rows])

@app.get("/api/admin/users/<int:user_id>")
@require_auth(admin=True)
def admin_user_detail(user_id):
    row = db().execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if not row:
        return jsonify(error="User not found."), 404
    try:
        state_data = json.loads(row["state_json"] or "{}")
    except Exception:
        state_data = {}
    return jsonify(user=user_payload(row), state=state_data)

@app.post("/api/logout")
@require_auth()
def logout_api():
    token = request.headers.get("Authorization", "")[7:]
    db().execute("DELETE FROM sessions WHERE token_hash=?", (hashlib.sha256(token.encode()).hexdigest(),))
    db().commit()
    return jsonify(ok=True)

init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")), debug=False)
