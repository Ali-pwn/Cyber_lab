from flask import Flask, request, jsonify, send_from_directory, abort, session
import sqlite3
import os
import re
import time
import json
import hmac
import secrets
from contextlib import contextmanager
from collections import defaultdict, deque
from werkzeug.middleware.proxy_fix import ProxyFix

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DB_PATH", os.path.join(BASE_DIR, "instance", "cyber_lab.db"))

def required_secret(name):
    value = os.environ.get(name)
    if not value or not value.strip():
        raise RuntimeError(f"Set the {name} environment variable before starting the app.")
    return value

def norm_text(val):
    if not isinstance(val, str):
        return ""
    return re.sub(r"\s+", " ", val.lower().strip())

def load_answers():
    raw = required_secret("LAB_ANSWERS_JSON")
    try:
        values = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError("LAB_ANSWERS_JSON must be a JSON object of question IDs to answer strings or lists.") from exc

    qids = {
        "t1q1", "t1q2", "t1q3", "t1q4", "t2q1", "t2q2",
        "t3q1", "t3q2", "t3q3", "t4q1", "t4q2", "t4q3",
        "t5q1", "t5q2", "t5q3", "t5q4",
    }
    if not isinstance(values, dict) or set(values) != qids:
        raise RuntimeError("LAB_ANSWERS_JSON must define every lab question ID.")

    answers = {}
    for qid, accepted in values.items():
        if isinstance(accepted, str):
            accepted = [accepted]
        if not isinstance(accepted, list) or not accepted or any(not isinstance(value, str) or not norm_text(value) for value in accepted):
            raise RuntimeError(f"LAB_ANSWERS_JSON has invalid answers for {qid}.")
        answers[qid] = tuple(norm_text(value) for value in accepted)
    return answers

SECRET_KEY = required_secret("FLASK_SECRET_KEY")
if len(SECRET_KEY) < 32:
    raise RuntimeError("FLASK_SECRET_KEY must contain at least 32 characters.")
ANSWERS = load_answers()
SQLI_FLAG = required_secret("SQLI_FLAG")
SOC_FLAG = required_secret("SOC_FLAG")
try:
    TRUSTED_PROXY_COUNT = int(os.environ.get("TRUSTED_PROXY_COUNT", "0"))
except ValueError as exc:
    raise RuntimeError("TRUSTED_PROXY_COUNT must be an integer from 0 to 5.") from exc
if TRUSTED_PROXY_COUNT < 0 or TRUSTED_PROXY_COUNT > 5:
    raise RuntimeError("TRUSTED_PROXY_COUNT must be an integer from 0 to 5.")

app = Flask(__name__, static_folder=None)
app.config.update(
    SECRET_KEY=SECRET_KEY,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE", "true").lower() not in {"0", "false", "no"},
)
if TRUSTED_PROXY_COUNT:
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=TRUSTED_PROXY_COUNT)

_RATE_WINDOW = defaultdict(deque)
_RATE_LIMIT = 60
_RATE_PERIOD = 60.0

BASE_LOGS = [
    f"Dec 05 02:{10+(i>>2):02d}:{(i*7)%60:02d} srv1 sshd[{1000+i}]: " + (
        f"Failed password for root from 198.51.100.23 port {40000+i*7}" if (i >= 20 and i % 2 == 0)
        else "Accepted publickey for deploy from 10.0.0.5 port 50122" if i % 3 == 0
        else "Failed password for ali from 10.0.0.9 port 51334" if i % 5 == 1
        else "pam_unix(sshd:session): session opened for user deploy"
    )
    for i in range(60)
]

@contextmanager
def get_db():
    db_dir = os.path.dirname(os.path.abspath(DB_PATH))
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10.0)
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def init_db():
    with get_db() as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS players ("
            "user_id TEXT PRIMARY KEY, "
            "username TEXT NOT NULL COLLATE NOCASE UNIQUE)"
        )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS player_progress ("
            "user_id TEXT NOT NULL REFERENCES players(user_id) ON DELETE CASCADE, "
            "qid TEXT NOT NULL, "
            "points INTEGER NOT NULL CHECK(points >= 0 AND points <= 100), "
            "updated_at REAL NOT NULL, "
            "PRIMARY KEY (user_id, qid))"
        )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS telemetry_events ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "event_type TEXT NOT NULL, "
            "source_ip TEXT NOT NULL, "
            "detail TEXT NOT NULL, "
            "created_at REAL NOT NULL)"
        )

def sanitize_username(val):
    if not isinstance(val, str):
        return ""
    return re.sub(r"[^\w .\-@]", "", val.strip())[:40].strip()

def ensure_player():
    user_id = session.get("user_id")
    if not isinstance(user_id, str) or not re.fullmatch(r"[a-f0-9]{64}", user_id):
        user_id = secrets.token_hex(32)
        session["user_id"] = user_id

    with get_db() as conn:
        row = conn.execute(
            "SELECT username FROM players WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if row:
            return user_id, row[0]

        conn.execute(
            "INSERT INTO players (user_id, username) VALUES (?, ?) "
            "ON CONFLICT(user_id) DO NOTHING",
            (user_id, "Player-" + user_id[:16]),
        )
        row = conn.execute(
            "SELECT username FROM players WHERE user_id = ?",
            (user_id,),
        ).fetchone()
    return user_id, row[0]

def is_rate_limited(ip):
    now = time.monotonic()
    q = _RATE_WINDOW[ip]
    while q and (now - q[0]) > _RATE_PERIOD:
        q.popleft()
    if len(q) >= _RATE_LIMIT:
        return True
    q.append(now)
    return False

def get_all_logs():
    with get_db() as conn:
        rows = conn.execute(
            "SELECT detail FROM telemetry_events ORDER BY id DESC LIMIT 30"
        ).fetchall()
    dynamic_lines = [r[0] for r in reversed(rows)]
    return BASE_LOGS + dynamic_lines

init_db()

@app.before_request
def guard_request():
    ip = request.remote_addr or "unknown"
    if is_rate_limited(ip):
        return jsonify({"ok": False, "msg": "Rate limit exceeded. Slow down."}), 429

@app.after_request
def add_security_headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    return resp

@app.get("/")
def serve_index():
    return send_from_directory(BASE_DIR, "index.html")

@app.get("/<path:filename>")
def serve_static_file(filename):
    allowed = {"index.html", "style.css", "script.js", "logo.png"}
    if filename not in allowed:
        abort(404)
    return send_from_directory(BASE_DIR, filename)

@app.post("/api/check")
def api_check():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"ok": False, "msg": "Invalid JSON payload."}), 400

    qid = str(data.get("qid", "")).strip()
    ans = norm_text(data.get("answer", ""))
    used_hint = bool(data.get("hint", False))

    if qid not in ANSWERS or not ans:
        return jsonify({"ok": False, "msg": "Not correct. Re-check the evidence."}), 200

    if any(hmac.compare_digest(ans.encode("utf-8"), accepted.encode("utf-8")) for accepted in ANSWERS[qid]):
        pts = 70 if used_hint else 100
        now = time.time()
        user_id, _ = ensure_player()
        with get_db() as conn:
            conn.execute(
                "INSERT INTO player_progress (user_id, qid, points, updated_at) "
                "VALUES (?, ?, ?, ?) "
                "ON CONFLICT(user_id, qid) DO NOTHING",
                (user_id, qid, pts, now),
            )
            row = conn.execute(
                "SELECT points FROM player_progress WHERE user_id = ? AND qid = ?",
                (user_id, qid),
            ).fetchone()
            saved_pts = int(row[0]) if row else pts
        return jsonify({"ok": True, "points": saved_pts})

    return jsonify({"ok": False, "msg": "Not correct. Re-check the evidence."})

@app.post("/api/sqli")
def api_sqli():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"output": "Invalid request payload."}), 400

    raw_u = data.get("user", "")
    raw_p = data.get("pass", "")
    if not isinstance(raw_u, str) or not isinstance(raw_p, str):
        return jsonify({"output": "Invalid input types."}), 400

    u = raw_u[:80]
    p = raw_p[:80]
    patched = bool(data.get("patched", False))

    if patched:
        return jsonify({
            "output": (
                "SQL: SELECT id, role FROM users WHERE username = ? AND password_hash = ?\n"
                f"Bound Params: [{u!r}, <redacted>]\n"
                "Result: Login blocked. Input was bound safely as literal data."
            )
        })

    sim_query = f"SELECT * FROM users WHERE user='{u}' AND pass='{p}'"
    bypass = bool(
        re.search(r"'\s*(or|\|\|)\s*('?)(\w+)\2\s*=\s*\2\3\2", u, re.I)
        or re.match(r"^admin'\s*(--|#)", u, re.I)
    )
    if bypass:
        return jsonify({
            "output": f"SQL: {sim_query}\nResult: Authenticated as admin.\nFLAG: {SQLI_FLAG}"
        })
    return jsonify({"output": f"SQL: {sim_query}\nResult: Login failed."})

@app.post("/api/soc")
def api_soc():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"output": "Invalid command payload."}), 400

    cmd = str(data.get("cmd", "")).strip().lower()
    arg = str(data.get("arg", "")).strip()[:64]
    all_logs = get_all_logs()

    if cmd == "logs":
        return jsonify({"lines": all_logs[-15:]})

    if cmd == "grep":
        matches = [line for line in all_logs if arg.lower() in line.lower()][:25]
        return jsonify({"lines": matches if matches else ["no match"]})

    if cmd == "pulse":
        ts = time.strftime("%b %d %H:%M:%S", time.gmtime())
        port = 45000 + (int(time.time()) % 900)
        event_line = f"{ts} srv1 sshd[2401]: Failed password for root from 198.51.100.23 port {port}"
        with get_db() as conn:
            conn.execute(
                "INSERT INTO telemetry_events (event_type, source_ip, detail, created_at) VALUES (?, ?, ?, ?)",
                ("ssh_brute_pulse", "198.51.100.23", event_line, time.time()),
            )
        return jsonify({"lines": [f"[LIVE TELEMETRY] {event_line}"]})

    if cmd == "block":
        if not re.match(r"^\d{1,3}(\.\d{1,3}){3}$", arg):
            return jsonify({"output": "usage: block <ip>"})
        if arg == "198.51.100.23":
            with get_db() as conn:
                conn.execute(
                    "INSERT INTO telemetry_events (event_type, source_ip, detail, created_at) VALUES (?, ?, ?, ?)",
                    ("firewall_drop", arg, f"srv1 kernel: FIREWALL DROP src={arg} action=blocked", time.time()),
                )
            return jsonify({"output": f"DROP rule added for {arg}. Attack stopped.\nFLAG: {SOC_FLAG}"})
        return jsonify({"output": f"Blocked {arg}, but the attack continues. Wrong IP."})

    return jsonify({"output": "unknown command"})

@app.get("/api/progress")
def api_progress():
    user_id, username = ensure_player()
    with get_db() as conn:
        rows = conn.execute(
            "SELECT qid, points FROM player_progress WHERE user_id = ?",
            (user_id,),
        ).fetchall()
    return jsonify({"username": username, "ok": {r[0]: int(r[1]) for r in rows}})

@app.post("/api/profile")
def api_profile():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"ok": False, "msg": "Invalid JSON payload."}), 400
    username = sanitize_username(data.get("username"))
    if not username:
        return jsonify({"ok": False, "msg": "Enter a valid player name."}), 400

    user_id, _ = ensure_player()
    try:
        with get_db() as conn:
            conn.execute(
                "UPDATE players SET username = ? WHERE user_id = ?",
                (username, user_id),
            )
    except sqlite3.IntegrityError:
        return jsonify({"ok": False, "msg": "That player name is already in use."}), 409
    return jsonify({"ok": True, "username": username})

@app.post("/api/reset")
def api_reset():
    user_id, _ = ensure_player()
    with get_db() as conn:
        conn.execute("DELETE FROM player_progress WHERE user_id = ?", (user_id,))
    return jsonify({"ok": True})

@app.get("/api/leaderboard")
def api_leaderboard():
    with get_db() as conn:
        rows = conn.execute(
            "SELECT players.username, SUM(player_progress.points) AS total "
            "FROM player_progress "
            "JOIN players ON players.user_id = player_progress.user_id "
            "GROUP BY players.user_id, players.username "
            "ORDER BY total DESC, players.username ASC "
            "LIMIT 10"
        ).fetchall()
    return jsonify([{"username": r[0], "score": int(r[1])} for r in rows])

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=port, debug=False)
