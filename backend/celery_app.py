import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)

from celery import Celery
from celery.schedules import crontab

from config import Config

celery = Celery("emp")
celery.conf.update(
    broker_url=Config.REDIS_URL,
    result_backend=Config.REDIS_URL,
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    beat_schedule={
        "daily-reminders": {
            "task": "app.tasks.jobs.send_daily_reminders",
            "schedule": crontab(hour=18, minute=0),
        },
        "monthly-activity-report": {
            "task": "app.tasks.jobs.generate_monthly_report",
            "schedule": crontab(day_of_month=1, hour=8, minute=0),
        },
    },
)

import app.tasks.jobs  # noqa: E402,F401
