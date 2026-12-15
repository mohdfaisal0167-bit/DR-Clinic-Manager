"""Email (SMTP) + SMS (Twilio REST) reminders. Without credentials they are simulated and logged."""
import base64, smtplib, urllib.parse, urllib.request
from email.message import EmailMessage
import config, db


def send_email(to, subject, body):
    if not (config.SMTP_HOST and config.SMTP_USER):
        return "simulated"
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = config.SMTP_FROM, to, subject
    msg.set_content(body)
    with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as s:
        s.starttls()
        s.login(config.SMTP_USER, config.SMTP_PASSWORD)
        s.send_message(msg)
    return "sent"


def send_sms(to, body):
    if not (config.TWILIO_SID and config.TWILIO_TOKEN and config.TWILIO_FROM):
        return "simulated"
    number = to if to.startswith("+") else config.DEFAULT_COUNTRY_CODE + to.lstrip("0")
    url = f"https://api.twilio.com/2010-04-01/Accounts/{config.TWILIO_SID}/Messages.json"
    data = urllib.parse.urlencode({"To": number, "From": config.TWILIO_FROM, "Body": body}).encode()
    req = urllib.request.Request(url, data=data)
    token = base64.b64encode(f"{config.TWILIO_SID}:{config.TWILIO_TOKEN}".encode()).decode()
    req.add_header("Authorization", "Basic " + token)
    urllib.request.urlopen(req, timeout=20).read()
    return "sent"


def _attempt(patient_id, channel, recipient, fn, *args):
    try:
        status = fn(recipient, *args)
    except Exception as exc:  # network/auth errors must never crash the app
        status = f"failed: {str(exc)[:120]}"
    db.execute("INSERT INTO notification_log(patient_id,channel,recipient,message,status) VALUES(?,?,?,?,?)",
               (patient_id, channel, recipient, args[-1], status))
    return status


def send_reminder(reminder_id):
    r = db.query("""SELECT r.*, p.name, p.phone, p.email FROM reminders r
                    JOIN patients p ON p.id=r.patient_id WHERE r.id=?""", (reminder_id,), one=True)
    if not r:
        return False
    text = (f"Dear {r['name']}, your annual diabetic retinopathy eye screening at {config.CLINIC_NAME} "
            f"is due on {r['due_date']}. Please contact the clinic to book your appointment.")
    results = [_attempt(r["patient_id"], "sms", r["phone"], send_sms, text)]
    if r["email"]:
        results.append(_attempt(r["patient_id"], "email", r["email"], send_email, "Eye screening reminder", text))
    ok = any(not x.startswith("failed") for x in results)
    if ok:
        db.execute("UPDATE reminders SET status='Sent', sent_at=datetime('now','localtime') WHERE id=?", (reminder_id,))
    return ok


def run_due_reminders():
    rows = db.query("""SELECT id FROM reminders WHERE status='Pending'
                       AND due_date <= date('now','localtime', ?)""", (f"+{config.REMIND_BEFORE_DAYS} days",))
    return sum(1 for r in rows if send_reminder(r["id"]))
