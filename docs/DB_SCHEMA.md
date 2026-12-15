# Database schema
| Table | Purpose | Key columns |
|---|---|---|
| users | Clinic staff logins | username, password_hash, role |
| patients | Registered patients | name, age, gender, diabetes_type, phone (unique), email |
| visits | Screening log | patient_id, visit_date, dr_severity, doctor_notes, referral_status |
| reminders | Annual screening reminders | patient_id, visit_id, due_date, status (Pending/Sent/Completed), sent_at |
| notification_log | Every SMS/email attempt | channel, recipient, message, status |

Relations: patients 1-N visits, patients 1-N reminders, visits 1-N reminders, patients 1-N notification_log. Deleting a patient removes all linked records (ON DELETE CASCADE).
