from celery_app import celery
from app.tasks import run_with_app


@celery.task(name="app.tasks.jobs.ping")
def ping():
    return {"ok": True, "message": "celery-pong"}


@celery.task(name="app.tasks.jobs.send_daily_reminders")
def send_daily_reminders():
    from app.services.reminder_service import send_daily_reminders as _send

    return run_with_app(_send)


@celery.task(name="app.tasks.jobs.generate_monthly_report")
def generate_monthly_report(year=None, month=None):
    from app.services.report_service import write_monthly_report

    result = run_with_app(write_monthly_report, year, month)
    return {"filename": result["filename"], "stats": result["stats"]}


@celery.task(name="app.tasks.jobs.run_csv_export")
def run_csv_export(job_id):
    from app.services.export_service import run_export_job

    job, error = run_with_app(run_export_job, job_id)
    if error and job is None:
        return {"ok": False, "error": error}
    return {
        "ok": job.status == "completed",
        "job_id": job.id,
        "status": job.status,
        "error": job.error_message,
    }
