"""Central configuration. Override anything via environment variables or a .env file."""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Tiny .env loader (no extra dependency)
_env = os.path.join(BASE_DIR, ".env")
if os.path.exists(_env):
    for line in open(_env, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

g = os.environ.get
CLINIC_NAME = g("CLINIC_NAME", "DR-Clinic Manager")
SECRET_KEY = g("SECRET_KEY", "change-this-secret-key")
DATABASE = g("DATABASE_PATH", os.path.join(BASE_DIR, "clinic.db"))
SEED_DEMO = g("SEED_DEMO", "1") == "1"          # load sample patients on first run
SCREENING_INTERVAL_DAYS = 365                    # annual screening
REMIND_BEFORE_DAYS = int(g("REMIND_BEFORE_DAYS", "14"))
REMINDER_TIME = g("REMINDER_TIME", "09:00")      # daily auto-check time

# Email (SMTP, e.g. Gmail App Password). Leave blank => notifications are simulated + logged.
SMTP_HOST = g("SMTP_HOST", "")
SMTP_PORT = int(g("SMTP_PORT", "587"))
SMTP_USER = g("SMTP_USER", "")
SMTP_PASSWORD = g("SMTP_PASSWORD", "")
SMTP_FROM = g("SMTP_FROM", g("SMTP_USER", ""))

# SMS (Twilio trial). Leave blank => simulated + logged.
TWILIO_SID = g("TWILIO_SID", "")
TWILIO_TOKEN = g("TWILIO_TOKEN", "")
TWILIO_FROM = g("TWILIO_FROM", "")
DEFAULT_COUNTRY_CODE = g("DEFAULT_COUNTRY_CODE", "+91")
