"""Business logic: validation, reminder scheduling, dashboard stats, monthly report."""
import re
from datetime import date, datetime, timedelta
import config, db

SEVERITIES = ["No DR", "Mild", "Moderate", "Severe", "Proliferative"]
HIGH_RISK = ("Severe", "Proliferative")
REFERRALS = ["Not Needed", "Pending", "Referred", "Completed"]
DIABETES = ["Type 1", "Type 2", "Gestational", "Other"]
SEV_CLASS = {"No DR": "ok", "Mild": "mild", "Moderate": "mod", "Severe": "sev", "Proliferative": "prolif"}

LATEST = """SELECT p.*, v.id AS last_visit_id, v.visit_date AS last_visit,
  v.dr_severity AS severity, v.referral_status AS referral
  FROM patients p LEFT JOIN visits v ON v.id =
  (SELECT id FROM visits WHERE patient_id=p.id ORDER BY visit_date DESC, id DESC LIMIT 1)"""


def parse_date(s):
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime((s or "").strip(), fmt).date()
        except ValueError:
            pass
    return None


def validate_patient(form, exclude_id=None):
    d = {k: (form.get(k) or "").strip() for k in ("name", "age", "gender", "diabetes_type", "phone", "email")}
    errors = []
    if len(d["name"]) < 2:
        errors.append("Name must be at least 2 characters.")
    try:
        d["age"] = int(d["age"])
        if not 0 <= d["age"] <= 120:
            raise ValueError
    except ValueError:
        errors.append("Age must be a number between 0 and 120.")
    if d["diabetes_type"] not in DIABETES:
        errors.append("Please select a valid diabetes type.")
    d["phone"] = re.sub(r"[\s\-()]", "", d["phone"])
    if not re.fullmatch(r"\+?\d{10,15}", d["phone"]):
        errors.append("Phone must have 10-15 digits.")
    if d["email"] and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", d["email"]):
        errors.append("Email address is not valid.")
    if not errors:  # duplicate detection
        ex = exclude_id or 0
        dup = db.query("SELECT id,name FROM patients WHERE phone=? AND id!=?", (d["phone"], ex), one=True)
        if not dup and d["email"]:
            dup = db.query("SELECT id,name FROM patients WHERE lower(email)=lower(?) AND id!=?", (d["email"], ex), one=True)
        if dup:
            errors.append(f"Duplicate patient: '{dup['name']}' (ID {dup['id']}) already uses this phone/email.")
    return d, errors


def validate_screening(form):
    d = {k: (form.get(k) or "").strip() for k in ("visit_date", "dr_severity", "doctor_notes", "referral_status")}
    errors = []
    vd = parse_date(d["visit_date"])
    if not vd:
        errors.append("Invalid screening date. Use a real date (YYYY-MM-DD).")
    elif vd > date.today():
        errors.append("Screening date cannot be in the future.")
    elif vd.year < 1990:
        errors.append("Screening date is too old (before 1990).")
    else:
        d["visit_date"] = vd.isoformat()
    if d["dr_severity"] not in SEVERITIES:
        errors.append("Select a valid DR severity.")
    if d["referral_status"] not in REFERRALS:
        errors.append("Select a valid referral status.")
    if d["dr_severity"] in HIGH_RISK and d["referral_status"] == "Not Needed":
        errors.append("Severe / Proliferative DR needs a referral - set status to Pending, Referred or Completed.")
    return d, errors


def schedule_reminder(patient_id, visit_id):
    """Auto-schedule the next annual screening (only when this is the patient's latest visit)."""
    latest = db.query("SELECT id, visit_date FROM visits WHERE patient_id=? ORDER BY visit_date DESC, id DESC LIMIT 1",
                      (patient_id,), one=True)
    if not latest or latest["id"] != visit_id:
        return
    db.execute("UPDATE reminders SET status='Completed' WHERE patient_id=? AND status IN ('Pending','Sent')", (patient_id,))
    due = parse_date(latest["visit_date"]) + timedelta(days=config.SCREENING_INTERVAL_DAYS)
    db.execute("INSERT INTO reminders(patient_id,visit_id,due_date) VALUES(?,?,?)", (patient_id, visit_id, due.isoformat()))


def refresh_reminder(visit_id):
    """After editing a screening date, move its open reminder."""
    v = db.query("SELECT visit_date FROM visits WHERE id=?", (visit_id,), one=True)
    if v:
        due = parse_date(v["visit_date"]) + timedelta(days=config.SCREENING_INTERVAL_DAYS)
        db.execute("UPDATE reminders SET due_date=? WHERE visit_id=? AND status IN ('Pending','Sent')",
                   (due.isoformat(), visit_id))


def dashboard():
    q = db.query
    month = date.today().strftime("%Y-%m")
    latest = q(LATEST)
    s = {
        "total": len(latest),
        "month_screenings": q("SELECT COUNT(*) c FROM visits WHERE substr(visit_date,1,7)=?", (month,), one=True)["c"],
        "dr_cases": sum(1 for r in latest if r["severity"] and r["severity"] != "No DR"),
        "never": sum(1 for r in latest if not r["severity"]),
        "high_risk": [r for r in latest if r["severity"] in HIGH_RISK],
        "referrals": [r for r in latest if r["referral"] in ("Pending", "Referred")],
        "dist": {sv: sum(1 for r in latest if r["severity"] == sv) for sv in SEVERITIES},
    }
    s["pending"] = pending_reminders()
    s["overdue"] = sum(1 for r in s["pending"] if r["days_left"] < 0)
    return s


def pending_reminders():
    rows = db.query("""SELECT r.*, p.name, p.phone,
        CAST(julianday(r.due_date) - julianday(date('now','localtime')) AS INTEGER) AS days_left
        FROM reminders r JOIN patients p ON p.id=r.patient_id
        WHERE r.status IN ('Pending','Sent') AND r.due_date <= date('now','localtime', ?)
        ORDER BY r.due_date""", (f"+{config.REMIND_BEFORE_DAYS} days",))
    return rows


def monthly_report(ym):
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", ym or ""):
        ym = date.today().strftime("%Y-%m")
    y, m = map(int, ym.split("-"))
    start, end = f"{ym}-01", date(y + (m == 12), m % 12 + 1, 1).isoformat()
    rows = [dict(r) for r in db.query(
        """SELECT v.visit_date, p.name, p.age, p.diabetes_type, v.dr_severity, v.referral_status, v.doctor_notes
           FROM visits v JOIN patients p ON p.id=v.patient_id
           WHERE v.visit_date >= ? AND v.visit_date < ? ORDER BY v.visit_date""", (start, end))]
    one = lambda sql, a: db.query(sql, a, one=True)["c"]
    summary = [
        ("Total registered patients", one("SELECT COUNT(*) c FROM patients WHERE date(created_at) < ?", (end,))),
        ("New patients this month", one("SELECT COUNT(*) c FROM patients WHERE date(created_at) >= ? AND date(created_at) < ?", (start, end))),
        ("Screenings done", len(rows)),
        ("DR cases found", sum(1 for r in rows if r["dr_severity"] != "No DR")),
        ("High-risk (Severe/Proliferative)", sum(1 for r in rows if r["dr_severity"] in HIGH_RISK)),
        ("Referrals", sum(1 for r in rows if r["referral_status"] != "Not Needed")),
        ("Reminders sent", one("SELECT COUNT(*) c FROM reminders WHERE sent_at >= ? AND sent_at < ?", (start, end))),
    ]
    dist = {sv: sum(1 for r in rows if r["dr_severity"] == sv) for sv in SEVERITIES}
    label = datetime(y, m, 1).strftime("%B %Y")
    return {"ym": ym, "label": label, "summary": summary, "dist": dist, "rows": rows}
