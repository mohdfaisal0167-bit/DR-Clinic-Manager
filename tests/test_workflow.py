"""End-to-end test of the Week-4 workflow. Run:  python -m unittest discover tests -v"""
import os, sys, tempfile, unittest
from datetime import date, timedelta

_tmp = tempfile.mkdtemp()
os.environ.update(DATABASE_PATH=os.path.join(_tmp, "t.db"), SEED_DEMO="0")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app as clinic_app, db  # noqa: E402


class Workflow(unittest.TestCase):
    def setUp(self):
        self.c = clinic_app.app.test_client()
        self.c.post("/login", data={"username": "admin", "password": "admin123"})

    def patient(self, **kw):
        d = dict(name="Test Patient", age="50", gender="Male", diabetes_type="Type 2", phone="9000000001", email="t@example.com")
        d.update(kw)
        return self.c.post("/patients/new", data=d, follow_redirects=True)

    def test_01_login_required(self):
        r = clinic_app.app.test_client().get("/patients")
        self.assertEqual(r.status_code, 302)

    def test_02_register_duplicate_and_validation(self):
        self.assertIn(b"Test Patient", self.patient().data)
        self.assertIn(b"Duplicate patient", self.patient().data)
        self.assertIn(b"Phone must have", self.patient(phone="123").data)
        self.assertIn(b"Age must be", self.patient(phone="9000000002", age="200").data)

    def test_03_screening_and_reminder(self):
        pid = db.query("SELECT id FROM patients WHERE phone='9000000001'", one=True)["id"]
        bad = self.c.post(f"/patients/{pid}/screening/new", data=dict(visit_date="2999-01-01", dr_severity="Mild", referral_status="Not Needed"))
        self.assertIn(b"cannot be in the future", bad.data)
        bad = self.c.post(f"/patients/{pid}/screening/new", data=dict(visit_date="31-02-2025", dr_severity="Mild", referral_status="Not Needed"))
        self.assertIn(b"Invalid screening date", bad.data)
        bad = self.c.post(f"/patients/{pid}/screening/new", data=dict(visit_date=date.today().isoformat(), dr_severity="Severe", referral_status="Not Needed"))
        self.assertIn(b"needs a referral", bad.data)
        vd = (date.today() - timedelta(days=360)).isoformat()
        self.c.post(f"/patients/{pid}/screening/new", data=dict(visit_date=vd, dr_severity="Severe", referral_status="Pending", doctor_notes="x"))
        rem = db.query("SELECT * FROM reminders WHERE patient_id=?", (pid,), one=True)
        self.assertEqual(rem["due_date"], (date.today() + timedelta(days=5)).isoformat())
        n = clinic_app.notifications.run_due_reminders()
        self.assertEqual(n, 1)
        self.assertEqual(db.query("SELECT status FROM reminders WHERE id=?", (rem["id"],), one=True)["status"], "Sent")
        self.assertGreaterEqual(len(db.query("SELECT * FROM notification_log")), 2)

    def test_04_pages_and_reports(self):
        for url in ["/dashboard", "/patients", "/patients?q=Test&risk=high", "/screenings", "/reminders", "/reports"]:
            self.assertEqual(self.c.get(url).status_code, 200, url)
        self.assertIn(b"Metric", self.c.get("/reports/monthly.csv").data)
        self.assertEqual(self.c.get("/reports/monthly.pdf").data[:4], b"%PDF")
        self.assertEqual(self.c.get("/patients/99999").status_code, 404)


if __name__ == "__main__":
    unittest.main()
