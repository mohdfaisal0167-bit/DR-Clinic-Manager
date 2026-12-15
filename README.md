# DR-Clinic Manager
Patient Management System with Screening Reminders for Diabetic Retinopathy (DR) clinics.
Built with **Python + Flask + SQLite** (MySQL schema also included).

## Run in VS Code (Windows / Mac / Linux)
1. Install Python 3.9+ and open this folder in VS Code (`File > Open Folder`).
2. Open the terminal (`Ctrl + ~`) and run:
   ```
   python -m venv venv
   venv\Scripts\activate          # Mac/Linux: source venv/bin/activate
   pip install -r requirements.txt
   python app.py
   ```
3. Open **http://127.0.0.1:5000** and log in with `admin / admin123` (or `staff / staff123`).

The database (`clinic.db`) is created automatically on first run, with 10 demo patients.
Want an empty database? Set `SEED_DEMO=0` in a `.env` file, then run `python db.py reset`.

## What is built (week-wise, as per the project brief)
| Week | Task in brief | Where in the project |
|---|---|---|
| 1 | Features: registration, screening log, reminders, reports | all modules below |
| 1 | Install Python, Flask, DB, schedule library | `requirements.txt`, `scheduler.py` |
| 1 | DB schema: patients, visits, reminders tables | `schema.sql` (SQLite), `schema_mysql.sql` (MySQL), `db.py` |
| 2 | Patient registration form (name, age, diabetes type, phone, email) | `/patients/new` |
| 2 | Screening log: date, DR severity, doctor notes, referral status | `/patients/<id>/screening/new`, `/screenings` |
| 2 | Patient search + edit | `/patients` (search & filters), `/patients/<id>/edit` |
| 2 | Login / auth for clinic staff | `/login` (hashed passwords, session) |
| 3 | Auto-schedule annual screening | `services.schedule_reminder()` (screening date + 365 days) |
| 3 | SMS / Email notifications | `notifications.py` (Twilio SMS + SMTP email) |
| 3 | Dashboard: pending screenings, high-risk, referrals | `/dashboard` |
| 3 | Monthly report CSV / PDF | `/reports` |
| 4 | Test full workflow | `tests/test_workflow.py` |
| 4 | Error handling: duplicate patients, invalid dates | `services.validate_*()`, error pages |
| 4 | User manual + training guide | `docs/USER_MANUAL.md`, `docs/TRAINING_GUIDE.md` |
| 4 | Demo presentation | `docs/DEMO_SCRIPT.md` (talking points; record the video yourself) |

## Real SMS / Email (optional)
Copy `.env.example` to `.env` and fill the values. Without them the app runs in **demo mode**:
notifications are simulated and recorded in the Notification log on the Reminders page.

## Run tests
```
python -m unittest discover tests -v
```

## Project structure
```
app.py            routes (Flask)          services.py     validation, reminders, stats
db.py             DB helpers + demo data  notifications.py SMS / email
scheduler.py      daily reminder job      reports.py      CSV / PDF export
schema.sql / schema_mysql.sql             templates/ static/ docs/ tests/
```
> Note: this is a college project demo. For real patient data add HTTPS, CSRF protection and a strong `SECRET_KEY`.
