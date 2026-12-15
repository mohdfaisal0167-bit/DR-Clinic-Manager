"""Background job: checks due reminders every day (uses the `schedule` library)."""
import threading, time
import config, notifications


def start():
    def loop():
        try:
            import schedule
            schedule.every().day.at(config.REMINDER_TIME).do(notifications.run_due_reminders)
            while True:
                schedule.run_pending()
                time.sleep(30)
        except ImportError:  # fallback if `schedule` is not installed
            while True:
                time.sleep(24 * 3600)
                notifications.run_due_reminders()
    threading.Thread(target=loop, daemon=True).start()
