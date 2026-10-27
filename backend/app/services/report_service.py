from calendar import monthrange
from datetime import datetime
from statistics import mean

from app.models import Booking, Course, Evaluation, Examination, User
from config import Config


def _month_bounds(year, month):
    start = datetime(year, month, 1)
    last = monthrange(year, month)[1]
    end = datetime(year, month, last, 23, 59, 59)
    return start, end


def collect_monthly_stats(year=None, month=None):
    now = datetime.utcnow()
    if year is None or month is None:
        if now.day == 1:
            month = 12 if now.month == 1 else now.month - 1
            year = now.year - 1 if now.month == 1 else now.year
        else:
            year, month = now.year, now.month
    start, end = _month_bounds(year, month)

    exams = Examination.query.all()
    bookings = Booking.query.filter(Booking.booked_at >= start, Booking.booked_at <= end).all()
    evaluations = Evaluation.query.filter(
        Evaluation.evaluated_at >= start, Evaluation.evaluated_at <= end
    ).all()

    scores = [ev.total_marks for ev in evaluations if ev.total_marks is not None]
    exam_rows = []
    for exam in exams:
        related_bookings = [b for b in bookings if b.slot and b.slot.examination_id == exam.id]
        related_evals = [
            ev
            for ev in evaluations
            if ev.booking and ev.booking.slot and ev.booking.slot.examination_id == exam.id
        ]
        exam_scores = [ev.total_marks for ev in related_evals]
        exam_rows.append(
            {
                "id": exam.id,
                "name": exam.name,
                "type": exam.exam_type,
                "status": exam.status,
                "bookings": len(related_bookings),
                "evaluations": len(related_evals),
                "average": round(mean(exam_scores), 2) if exam_scores else None,
            }
        )

    ranking = []
    student_scores = {}
    for ev in evaluations:
        student_scores.setdefault(ev.student_id, []).append(ev.total_marks)
    for student_id, values in student_scores.items():
        student = User.query.get(student_id)
        ranking.append(
            {
                "student_id": student_id,
                "name": student.full_name if student else str(student_id),
                "email": student.email if student else "",
                "attempts": len(values),
                "average": round(mean(values), 2),
                "total": round(sum(values), 2),
            }
        )
    ranking.sort(key=lambda row: row["average"], reverse=True)
    for index, row in enumerate(ranking, start=1):
        row["rank"] = index

    return {
        "year": year,
        "month": month,
        "generated_at": now.isoformat(),
        "totals": {
            "courses": Course.query.count(),
            "examinations": len(exams),
            "students": User.query.filter_by(role="student").count(),
            "bookings_in_period": len(bookings),
            "cancellations_in_period": sum(1 for b in bookings if b.status == "cancelled"),
            "evaluations_in_period": len(evaluations),
            "average_score": round(mean(scores), 2) if scores else None,
        },
        "examinations": exam_rows,
        "ranking": ranking[:20],
    }


def render_monthly_html(stats):
    rows = "".join(
        f"<tr><td>{e['id']}</td><td>{e['name']}</td><td>{e['type']}</td>"
        f"<td>{e['bookings']}</td><td>{e['evaluations']}</td><td>{e['average']}</td></tr>"
        for e in stats["examinations"]
    )
    ranks = "".join(
        f"<tr><td>{r['rank']}</td><td>{r['name']}</td><td>{r['email']}</td>"
        f"<td>{r['attempts']}</td><td>{r['average']}</td><td>{r['total']}</td></tr>"
        for r in stats["ranking"]
    )
    t = stats["totals"]
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>EMP monthly report</title>
<style>body{{font-family:sans-serif;margin:24px}} table{{border-collapse:collapse;width:100%}}
td,th{{border:1px solid #ccc;padding:6px;text-align:left}}</style></head>
<body>
<h1>Examination Management Portal — Monthly activity report</h1>
<p>Period: {stats['year']}-{stats['month']:02d}. Generated at {stats['generated_at']}.</p>
<ul>
<li>Courses: {t['courses']}</li>
<li>Examinations: {t['examinations']}</li>
<li>Students: {t['students']}</li>
<li>Bookings in period: {t['bookings_in_period']}</li>
<li>Cancellations in period: {t['cancellations_in_period']}</li>
<li>Evaluations in period: {t['evaluations_in_period']}</li>
<li>Average score: {t['average_score']}</li>
</ul>
<h2>Examination activity</h2>
<table><thead><tr><th>ID</th><th>Name</th><th>Type</th><th>Bookings</th><th>Evaluations</th><th>Average</th></tr></thead>
<tbody>{rows}</tbody></table>
<h2>Student ranking (by average marks)</h2>
<table><thead><tr><th>Rank</th><th>Name</th><th>Email</th><th>Attempts</th><th>Average</th><th>Total</th></tr></thead>
<tbody>{ranks}</tbody></table>
</body></html>
"""


def write_monthly_report(year=None, month=None):
    stats = collect_monthly_stats(year, month)
    Config.REPORT_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"monthly-{stats['year']:04d}-{stats['month']:02d}.html"
    path = Config.REPORT_DIR / filename
    path.write_text(render_monthly_html(stats), encoding="utf-8")
    return {"path": str(path), "filename": filename, "stats": stats}
