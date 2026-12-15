"""SQLite helpers, schema creation and demo data. `python db.py reset` rebuilds the DB."""
import os, sqlite3, sys
from datetime import date, timedelta
from werkzeug.security import generate_password_hash
import config


def get_conn():
    conn = sqlite3.connect(config.DATABASE, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def query(sql, args=(), one=False):
    conn = get_conn()
    try:
        rows = conn.execute(sql, args).fetchall()
    finally:
        conn.close()
    return (rows[0] if rows else None) if one else rows


def execute(sql, args=()):
    conn = get_conn()
    try:
        cur = conn.execute(sql, args)
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


DEMO = [  # name, age, gender, type, phone, email, [(days_ago, severity, notes, referral)]
    ("Rahul Sharma", 54, "Male", "Type 2", "9810000001", "rahul.sharma@example.com",
     [(400, "Mild", "Few microaneurysms. Advised tight sugar control.", "Not Needed")]),
    ("Sunita Verma", 61, "Female", "Type 2", "9810000002", "sunita.verma@example.com",
     [(730, "No DR", "Normal fundus.", "Not Needed"), (355, "Moderate", "Hard exudates in left eye.", "Not Needed")]),
    ("Amit Khan", 47, "Male", "Type 1", "9810000003", "amit.khan@example.com",
     [(120, "Severe", "Venous beading, IRMA present. Urgent review.", "Referred")]),
    ("Priya Singh", 39, "Female", "Gestational", "9810000004", "priya.singh@example.com",
     [(60, "No DR", "Routine screening, no changes.", "Not Needed")]),
    ("Mohan Lal", 68, "Male", "Type 2", "9810000005", "",
     [(200, "Proliferative", "Neovascularisation seen. Laser needed.", "Pending")]),
    ("Kavita Gupta", 52, "Female", "Type 2", "9810000006", "kavita.gupta@example.com",
     [(370, "Mild", "Follow-up in a year.", "Not Needed")]),
    ("Deepak Yadav", 45, "Male", "Type 2", "9810000007", "deepak.yadav@example.com",
     [(30, "Moderate", "Macular oedema suspected.", "Pending")]),
    ("Fatima Ansari", 58, "Female", "Type 2", "9810000008", "fatima.ansari@example.com",
     [(10, "No DR", "Healthy retina.", "Not Needed")]),
    ("Ramesh Patel", 63, "Male", "Type 1", "9810000009", "ramesh.patel@example.com",
     [(350, "Severe", "Referred to retina specialist, laser done.", "Completed")]),
    ("Neha Joshi", 35, "Female", "Type 1", "9810000010", "neha.joshi@example.com", []),
]


def seed_demo():
    today = date.today()
    for name, age, gender, dtype, phone, email, visits in DEMO:
        pid = execute("INSERT INTO patients(name,age,gender,diabetes_type,phone,email) VALUES(?,?,?,?,?,?)",
                      (name, age, gender, dtype, phone, email))
        vid = None
        for days_ago, sev, notes, ref in visits:
            vd = (today - timedelta(days=days_ago)).isoformat()
            vid = execute("INSERT INTO visits(patient_id,visit_date,dr_severity,doctor_notes,referral_status,created_by) "
                          "VALUES(?,?,?,?,?,1)", (pid, vd, sev, notes, ref))
        if visits:
            due = today - timedelta(days=visits[-1][0]) + timedelta(days=config.SCREENING_INTERVAL_DAYS)
            execute("INSERT INTO reminders(patient_id,visit_id,due_date) VALUES(?,?,?)", (pid, vid, due.isoformat()))


def init_db():
    conn = get_conn()
    conn.executescript(open(os.path.join(config.BASE_DIR, "schema.sql"), encoding="utf-8").read())
    conn.commit()
    conn.close()
    if not query("SELECT id FROM users LIMIT 1"):
        execute("INSERT INTO users(username,password_hash,full_name,role) VALUES(?,?,?,?)",
                ("admin", generate_password_hash("admin123"), "Clinic Admin", "admin"))
        execute("INSERT INTO users(username,password_hash,full_name,role) VALUES(?,?,?,?)",
                ("staff", generate_password_hash("staff123"), "Front Desk Staff", "staff"))
        if config.SEED_DEMO:
            seed_demo()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "reset":
        if os.path.exists(config.DATABASE):
            os.remove(config.DATABASE)
        init_db()
        print("Database reset:", config.DATABASE)
    else:
        init_db()
        print("Database ready:", config.DATABASE)
