"""DR-Clinic Manager - Flask app.  Run:  python app.py   ->  http://127.0.0.1:5000"""
import os
import sqlite3
from datetime import date
from functools import wraps

from flask import (Flask, Response, abort, flash, redirect, render_template, request, session, url_for)
from werkzeug.security import check_password_hash

import config, db, notifications, reports, scheduler
import services as sv

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
db.init_db()


def login_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if "user" not in session:
            return redirect(url_for("login", next=request.path))
        return f(*a, **kw)
    return wrapper


@app.context_processor
def inject():
    return dict(clinic=config.CLINIC_NAME, SEVERITIES=sv.SEVERITIES, REFERRALS=sv.REFERRALS,
                DIABETES=sv.DIABETES, sev_class=lambda s: sv.SEV_CLASS.get(s, "none"),
                today=date.today().isoformat(), endpoint=request.endpoint)


# ---------- auth ----------
@app.route("/")
def index():
    return redirect(url_for("dashboard"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = db.query("SELECT * FROM users WHERE username=?", (request.form.get("username", "").strip(),), one=True)
        if u and check_password_hash(u["password_hash"], request.form.get("password", "")):
            session["user"] = {"id": u["id"], "name": u["full_name"], "role": u["role"]}
            nxt = request.args.get("next", "")
            return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else url_for("dashboard"))
        flash("Invalid username or password.", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "ok")
    return redirect(url_for("login"))


# ---------- dashboard ----------
@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", s=sv.dashboard(), window=config.REMIND_BEFORE_DAYS)


# ---------- patients ----------
@app.route("/patients")
@login_required
def patients():
    q, dtype, risk = request.args.get("q", "").strip(), request.args.get("type", ""), request.args.get("risk", "")
    sql, args = sv.LATEST + " WHERE 1=1", []
    if q:
        sql += " AND (p.name LIKE ? OR p.phone LIKE ? OR p.email LIKE ? OR CAST(p.id AS TEXT)=?)"
        args += [f"%{q}%"] * 3 + [q]
    if dtype in sv.DIABETES:
        sql += " AND p.diabetes_type=?"; args.append(dtype)
    if risk == "high":
        sql += " AND v.dr_severity IN ('Severe','Proliferative')"
    elif risk == "never":
        sql += " AND v.id IS NULL"
    rows = db.query(sql + " ORDER BY p.name", args)
    return render_template("patients.html", rows=rows, q=q, dtype=dtype, risk=risk)


def _save_patient(pid=None):
    data, errors = sv.validate_patient(request.form, pid)
    if not errors:
        try:
            vals = (data["name"], data["age"], data["gender"], data["diabetes_type"], data["phone"], data["email"])
            if pid:
                db.execute("UPDATE patients SET name=?,age=?,gender=?,diabetes_type=?,phone=?,email=? WHERE id=?", vals + (pid,))
            else:
                pid = db.execute("INSERT INTO patients(name,age,gender,diabetes_type,phone,email) VALUES(?,?,?,?,?,?)", vals)
            return pid, data, []
        except sqlite3.IntegrityError:
            errors.append("Duplicate patient: this phone number is already registered.")
    return None, request.form.to_dict(), errors


@app.route("/patients/new", methods=["GET", "POST"])
@login_required
def patient_new():
    f, errors = {}, []
    if request.method == "POST":
        pid, f, errors = _save_patient()
        if pid:
            flash("Patient registered. Now log their first screening.", "ok")
            return redirect(url_for("patient_detail", pid=pid))
    return render_template("patient_form.html", f=f, errors=errors, editing=False)


@app.route("/patients/<int:pid>")
@login_required
def patient_detail(pid):
    p = db.query(sv.LATEST + " WHERE p.id=?", (pid,), one=True) or abort(404)
    visits = db.query("SELECT * FROM visits WHERE patient_id=? ORDER BY visit_date DESC, id DESC", (pid,))
    rems = db.query("SELECT * FROM reminders WHERE patient_id=? ORDER BY due_date DESC", (pid,))
    return render_template("patient_detail.html", p=p, visits=visits, rems=rems)


@app.route("/patients/<int:pid>/edit", methods=["GET", "POST"])
@login_required
def patient_edit(pid):
    p = db.query("SELECT * FROM patients WHERE id=?", (pid,), one=True) or abort(404)
    f, errors = dict(p), []
    if request.method == "POST":
        ok, f, errors = _save_patient(pid)
        if ok:
            flash("Patient updated.", "ok")
            return redirect(url_for("patient_detail", pid=pid))
    return render_template("patient_form.html", f=f, errors=errors, editing=True, pid=pid)


@app.route("/patients/<int:pid>/delete", methods=["POST"])
@login_required
def patient_delete(pid):
    db.execute("DELETE FROM patients WHERE id=?", (pid,))
    flash("Patient and related records deleted.", "ok")
    return redirect(url_for("patients"))


# ---------- screenings ----------
@app.route("/screenings")
@login_required
def screenings():
    sev, ref = request.args.get("severity", ""), request.args.get("referral", "")
    sql, args = ("SELECT v.*, p.name FROM visits v JOIN patients p ON p.id=v.patient_id WHERE 1=1"), []
    if sev in sv.SEVERITIES:
        sql += " AND v.dr_severity=?"; args.append(sev)
    if ref in sv.REFERRALS:
        sql += " AND v.referral_status=?"; args.append(ref)
    rows = db.query(sql + " ORDER BY v.visit_date DESC, v.id DESC", args)
    return render_template("screenings.html", rows=rows, sev=sev, ref=ref)


@app.route("/patients/<int:pid>/screening/new", methods=["GET", "POST"])
@login_required
def screening_new(pid):
    p = db.query("SELECT * FROM patients WHERE id=?", (pid,), one=True) or abort(404)
    f, errors = {"visit_date": date.today().isoformat(), "referral_status": "Not Needed"}, []
    if request.method == "POST":
        f = request.form.to_dict()
        data, errors = sv.validate_screening(request.form)
        if not errors:
            vid = db.execute("INSERT INTO visits(patient_id,visit_date,dr_severity,doctor_notes,referral_status,created_by)"
                             " VALUES(?,?,?,?,?,?)", (pid, data["visit_date"], data["dr_severity"],
                                                     data["doctor_notes"], data["referral_status"], session["user"]["id"]))
            sv.schedule_reminder(pid, vid)
            flash("Screening logged and next annual reminder scheduled.", "ok")
            return redirect(url_for("patient_detail", pid=pid))
    return render_template("screening_form.html", p=p, f=f, errors=errors, editing=False)


@app.route("/screenings/<int:vid>/edit", methods=["GET", "POST"])
@login_required
def screening_edit(vid):
    v = db.query("SELECT * FROM visits WHERE id=?", (vid,), one=True) or abort(404)
    p = db.query("SELECT * FROM patients WHERE id=?", (v["patient_id"],), one=True)
    f, errors = dict(v), []
    if request.method == "POST":
        f = request.form.to_dict()
        data, errors = sv.validate_screening(request.form)
        if not errors:
            db.execute("UPDATE visits SET visit_date=?,dr_severity=?,doctor_notes=?,referral_status=? WHERE id=?",
                       (data["visit_date"], data["dr_severity"], data["doctor_notes"], data["referral_status"], vid))
            sv.refresh_reminder(vid)
            flash("Screening updated.", "ok")
            return redirect(url_for("patient_detail", pid=p["id"]))
    return render_template("screening_form.html", p=p, f=f, errors=errors, editing=True, vid=vid)


# ---------- reminders ----------
@app.route("/reminders")
@login_required
def reminders():
    status = request.args.get("status", "")
    sql = """SELECT r.*, p.name, p.phone, p.email,
             CAST(julianday(r.due_date) - julianday(date('now','localtime')) AS INTEGER) AS days_left
             FROM reminders r JOIN patients p ON p.id=r.patient_id"""
    args = []
    if status in ("Pending", "Sent", "Completed"):
        sql += " WHERE r.status=?"; args.append(status)
    rows = db.query(sql + " ORDER BY r.status='Completed', r.due_date", args)
    log = db.query("SELECT n.*, p.name FROM notification_log n LEFT JOIN patients p ON p.id=n.patient_id "
                   "ORDER BY n.id DESC LIMIT 15")
    live = bool((config.SMTP_HOST and config.SMTP_USER) or config.TWILIO_SID)
    return render_template("reminders.html", rows=rows, log=log, status=status, live=live, window=config.REMIND_BEFORE_DAYS)


@app.route("/reminders/<int:rid>/send", methods=["POST"])
@login_required
def reminder_send(rid):
    if notifications.send_reminder(rid):
        flash("Reminder sent.", "ok")
    else:
        flash("Could not send reminder (see the notification log).", "error")
    return redirect(request.referrer or url_for("reminders"))


@app.route("/reminders/<int:rid>/done", methods=["POST"])
@login_required
def reminder_done(rid):
    db.execute("UPDATE reminders SET status='Completed' WHERE id=?", (rid,))
    flash("Reminder marked as completed.", "ok")
    return redirect(request.referrer or url_for("reminders"))


@app.route("/reminders/run", methods=["POST"])
@login_required
def reminders_run():
    n = notifications.run_due_reminders()
    flash(f"Reminder check complete: {n} notification(s) processed.", "ok")
    return redirect(request.referrer or url_for("reminders"))


# ---------- reports ----------
@app.route("/reports")
@login_required
def report_page():
    return render_template("reports.html", rep=sv.monthly_report(request.args.get("month", "")))


@app.route("/reports/monthly.csv")
@login_required
def report_csv():
    rep = sv.monthly_report(request.args.get("month", ""))
    return Response(reports.to_csv(rep), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=report_{rep['ym']}.csv"})


@app.route("/reports/monthly.pdf")
@login_required
def report_pdf():
    rep = sv.monthly_report(request.args.get("month", ""))
    return Response(reports.to_pdf(rep), mimetype="application/pdf",
                    headers={"Content-Disposition": f"attachment; filename=report_{rep['ym']}.pdf"})


# ---------- errors ----------
@app.errorhandler(404)
def not_found(e):
    return render_template("error.html", code=404, msg="The page or record you are looking for does not exist."), 404


@app.errorhandler(500)
def server_error(e):
    return render_template("error.html", code=500, msg="Something went wrong on our side. Please try again."), 500


if __name__ == "__main__":
    if os.environ.get("WERKZEUG_RUN_MAIN") == "true" or not app.debug:
        scheduler.start()
    app.run(debug=False, host="127.0.0.1", port=5000)
