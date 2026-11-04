from datetime import datetime

from app.models import Evaluation, EvaluationItem, Rubric, db


def calculate_total(items, rubrics_by_id):
    total = 0.0
    for item in items:
        rubric = rubrics_by_id[item["rubric_id"]]
        weight = float(rubric.weightage if rubric.weightage is not None else 1)
        total += float(item["marks_awarded"]) * weight
    return round(total, 2)


def submit_evaluation(booking, examiner, payload):
    if booking.slot.examiner_id != examiner.id:
        return None, "You can evaluate only students booked into your slots."
    if booking.status == "cancelled":
        return None, "Cancelled bookings cannot be evaluated."

    scheduled_end = datetime.combine(
        booking.slot.slot_date,
        booking.slot.end_time
    )
    if datetime.utcnow() < scheduled_end:
        return None, (
            "Evaluation cannot be submitted before "
            "the scheduled examination slot ends."
        )

    exam = booking.slot.examination
    evaluation = Evaluation.query.filter_by(booking_id=booking.id).first()

    if exam.results_published:
        if evaluation is not None:
            return None, "Published evaluations cannot be modified."
        return None, "Evaluations cannot be submitted after results are published."

    rubrics = Rubric.query.filter_by(examination_id=exam.id).all()
    if not rubrics:
        return None, "This examination has no rubric. Ask admin to add criteria first."

    submitted_items = payload.get("items") or []
    marks_by_rubric = {}
    for item in submitted_items:
        rubric_id = item.get("rubric_id")
        marks = item.get("marks_awarded")
        if rubric_id is None or marks is None:
            return None, "Each rubric item needs rubric_id and marks_awarded."
        marks_by_rubric[int(rubric_id)] = marks

    scored_items = []
    rubrics_by_id = {rubric.id: rubric for rubric in rubrics}
    for rubric in rubrics:
        if rubric.id not in marks_by_rubric:
            return None, f"Marks missing for criterion: {rubric.criterion_name}."
        try:
            awarded = float(marks_by_rubric[rubric.id])
        except (TypeError, ValueError):
            return None, "Marks must be numbers."
        if awarded < 0 or awarded > rubric.max_marks:
            return None, (
                f"Marks for {rubric.criterion_name} must be between 0 and {rubric.max_marks}."
            )
        scored_items.append({"rubric_id": rubric.id, "marks_awarded": awarded})

    total = calculate_total(scored_items, rubrics_by_id)
    if total > exam.max_marks:
        return None, f"Total marks cannot exceed examination maximum of {exam.max_marks}."

    if evaluation is None:
        evaluation = Evaluation(
            booking_id=booking.id,
            student_id=booking.student_id,
            examiner_id=examiner.id,
        )
        db.session.add(evaluation)
        db.session.flush()
    else:
        EvaluationItem.query.filter_by(evaluation_id=evaluation.id).delete()

    evaluation.total_marks = total
    evaluation.remarks = (payload.get("remarks") or "").strip()
    evaluation.evaluated_at = datetime.utcnow()
    evaluation.status = "submitted"
    evaluation.examiner_id = examiner.id

    for item in scored_items:
        db.session.add(
            EvaluationItem(
                evaluation_id=evaluation.id,
                rubric_id=item["rubric_id"],
                marks_awarded=item["marks_awarded"],
            )
        )

    if booking.status == "booked":
        booking.status = "completed"
    db.session.commit()
    return evaluation, None
