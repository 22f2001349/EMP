from datetime import datetime, timedelta, time

from app.models import (
    Booking,
    Course,
    ExamAssignment,
    ExamSlot,
    Examination,
    Rubric,
    User,
    db,
)


def seed_demo_data():
    if Course.query.first():
        return

    maths = Course(code="MAD2001", name="Modern Application Development II", description="Full-stack web application development.")
    dbms = Course(code="DBMS1001", name="Database Management Systems", description="Relational modelling and SQL.")
    db.session.add_all([maths, dbms])
    db.session.flush()

    examiner1 = User(
        email="examiner1@emp.local",
        full_name="Priya Sharma",
        role="examiner",
        phone="9000000001",
        department="Computer Science",
        status="active",
    )
    examiner1.set_password("Examiner@123")
    examiner2 = User(
        email="examiner2@emp.local",
        full_name="Rahul Mehta",
        role="examiner",
        phone="9000000002",
        department="Computer Science",
        status="active",
    )
    examiner2.set_password("Examiner@123")
    student1 = User(
        email="student1@emp.local",
        full_name="Ananya Iyer",
        role="student",
        phone="9111111111",
        status="active",
    )
    student1.set_password("Student@123")
    student2 = User(
        email="student2@emp.local",
        full_name="Karthik Rao",
        role="student",
        phone="9222222222",
        status="active",
    )
    student2.set_password("Student@123")
    db.session.add_all([examiner1, examiner2, student1, student2])
    db.session.flush()

    now = datetime.utcnow()
    exam = Examination(
        course_id=maths.id,
        name="Level 1 Project Viva",
        exam_type="viva",
        duration_minutes=20,
        max_marks=40,
        slot_creation_start=now - timedelta(days=2),
        slot_creation_end=now + timedelta(days=10),
        booking_start=now - timedelta(days=1),
        booking_end=now + timedelta(days=12),
        instructions="Join 5 minutes early. Keep ID card ready.",
        status="booking_open",
        results_published=False,
    )
    exam2 = Examination(
        course_id=dbms.id,
        name="SQL Practical",
        exam_type="practical",
        duration_minutes=60,
        max_marks=50,
        slot_creation_start=now - timedelta(days=1),
        slot_creation_end=now + timedelta(days=5),
        booking_start=now + timedelta(days=6),
        booking_end=now + timedelta(days=14),
        instructions="Use SQLite only.",
        status="slot_creation",
        results_published=False,
    )
    db.session.add_all([exam, exam2])
    db.session.flush()

    db.session.add_all(
        [
            ExamAssignment(examination_id=exam.id, examiner_id=examiner1.id),
            ExamAssignment(examination_id=exam.id, examiner_id=examiner2.id),
            ExamAssignment(examination_id=exam2.id, examiner_id=examiner2.id),
            Rubric(examination_id=exam.id, criterion_name="Understanding", max_marks=20, weightage=1, description="Can explain own code."),
            Rubric(examination_id=exam.id, criterion_name="Implementation", max_marks=20, weightage=1, description="Working features."),
            Rubric(examination_id=exam2.id, criterion_name="Query correctness", max_marks=30, weightage=1, description="SQL accuracy."),
            Rubric(examination_id=exam2.id, criterion_name="Normalisation", max_marks=20, weightage=1, description="Schema quality."),
        ]
    )

    slot = ExamSlot(
        examination_id=exam.id,
        examiner_id=examiner1.id,
        slot_date=(now + timedelta(days=3)).date(),
        start_time=time(10, 0),
        end_time=time(10, 20),
        max_capacity=2,
        available_seats=2,
        status="available",
        meeting_link="https://meet.example.com/viva-1",
    )
    slot2 = ExamSlot(
        examination_id=exam.id,
        examiner_id=examiner2.id,
        slot_date=(now + timedelta(days=4)).date(),
        start_time=time(11, 0),
        end_time=time(11, 20),
        max_capacity=1,
        available_seats=1,
        status="available",
        meeting_link="",
    )
    db.session.add_all([slot, slot2])
    db.session.commit()
