"""All SQLite code lives here."""
import random
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

DB_PATH = Path(__file__).parent / "data" / "schoolsys.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    gender TEXT NOT NULL CHECK (gender IN ('Male', 'Female')),
    class_name TEXT NOT NULL,
    age INTEGER,
    section TEXT,
    email TEXT,
    phone TEXT
);
CREATE TABLE IF NOT EXISTS attendance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES students(id),
    day TEXT NOT NULL,
    present INTEGER NOT NULL CHECK (present IN (0, 1)),
    UNIQUE (student_id, day)
);
CREATE TABLE IF NOT EXISTS examinations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    class_name TEXT NOT NULL,
    exam_date TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS subjects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exam_id INTEGER NOT NULL REFERENCES examinations(id),
    name TEXT NOT NULL COLLATE NOCASE,
    max_marks INTEGER NOT NULL CHECK (max_marks > 0),
    UNIQUE (exam_id, name)
);
CREATE TABLE IF NOT EXISTS marks (
    student_id INTEGER NOT NULL REFERENCES students(id),
    subject_id INTEGER NOT NULL REFERENCES subjects(id),
    marks REAL NOT NULL CHECK (marks >= 0),
    UNIQUE (student_id, subject_id)
);
"""


def connect():
    DB_PATH.parent.mkdir(exist_ok=True)
    return sqlite3.connect(DB_PATH)


def init_db():
    """Create the tables, and add demo data the first time only."""
    with closing(connect()) as conn:
        conn.executescript(SCHEMA)
        add_missing_columns(conn)
        # "with conn" saves everything together, or nothing if an error occurs
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            if conn.execute("SELECT 1 FROM sqlite_sequence WHERE name = 'students'").fetchone() is None:
                add_demo_data(conn)


def add_missing_columns(conn):
    """Upgrade a database created by the first version, keeping its data."""
    existing = [row[1] for row in conn.execute("PRAGMA table_info(students)")]
    for column, kind in [("age", "INTEGER"), ("section", "TEXT"),
                         ("email", "TEXT"), ("phone", "TEXT")]:
        if column not in existing:
            conn.execute(f"ALTER TABLE students ADD COLUMN {column} {kind}")


def add_demo_data(conn):
    rng = random.Random(42)  # same demo data on every computer
    classes = ["Class 6", "Class 7", "Class 8", "Class 9", "Class 10"]

    for number in range(1, 121):
        conn.execute(
            "INSERT INTO students (name, gender, class_name) VALUES (?, ?, ?)",
            (f"Student {number:03}", rng.choice(["Male", "Female"]), rng.choice(classes)),
        )

    # The last 14 days, skipping Sundays
    days = [date.today() - timedelta(days=n) for n in range(14, 0, -1)]
    student_ids = [row[0] for row in conn.execute("SELECT id FROM students")]
    for day in days:
        if day.weekday() == 6:
            continue
        for student_id in student_ids:
            conn.execute(
                "INSERT INTO attendance (student_id, day, present) VALUES (?, ?, ?)",
                (student_id, day.isoformat(), int(rng.random() < 0.9)),
            )

    for class_name in classes:
        for title, offset in [("Unit Test", -30), ("Half Yearly", 20)]:
            conn.execute(
                "INSERT INTO examinations (title, class_name, exam_date) VALUES (?, ?, ?)",
                (title, class_name, (date.today() + timedelta(days=offset)).isoformat()),
            )


def query(sql):
    """Run a SELECT and return the result as a pandas DataFrame."""
    with closing(connect()) as conn:
        return pd.read_sql_query(sql, conn)


def get_summary():
    sql = """
    SELECT
        (SELECT COUNT(*) FROM students) AS total,
        (SELECT COUNT(*) FROM students WHERE gender = 'Male') AS male,
        (SELECT COUNT(*) FROM students WHERE gender = 'Female') AS female,
        (SELECT AVG(present) * 100 FROM attendance) AS attendance,
        (SELECT COUNT(*) FROM examinations) AS exams
    """
    return query(sql).iloc[0]


def get_class_counts():
    return query("""
        SELECT class_name, gender, COUNT(*) AS students
        FROM students GROUP BY class_name, gender
    """)


def get_attendance_trend():
    return query("""
        SELECT day, AVG(present) * 100 AS attendance
        FROM attendance GROUP BY day ORDER BY day
    """)


def get_upcoming_exams():
    return query("""
        SELECT title AS Exam, class_name AS Class, exam_date AS Date
        FROM examinations WHERE exam_date >= date('now', 'localtime')
        ORDER BY exam_date, id
    """)


# ---------- Students ----------
# The "?" placeholders keep typed text from being run as SQL.

def student_code(student_id):
    """1 becomes STU0001. The database never reuses an id, so codes stay unique."""
    return f"STU{student_id:04d}"


def get_students():
    students = query("""
        SELECT id, name, age, gender, class_name, section, email, phone
        FROM students ORDER BY id
    """)
    students.insert(1, "student_id", [student_code(i) for i in students["id"]])
    students["age"] = students["age"].astype("Int64")  # whole numbers, blanks allowed
    return students


def add_student(name, age, gender, class_name, section, email, phone):
    """Save a new student and return the new student ID."""
    with closing(connect()) as conn, conn:
        cursor = conn.execute(
            """INSERT INTO students (name, age, gender, class_name, section, email, phone)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (name, age, gender, class_name, section, email, phone),
        )
        return student_code(cursor.lastrowid)


def update_student(student_id, name, age, gender, class_name, section, email, phone):
    with closing(connect()) as conn, conn:
        conn.execute(
            """UPDATE students SET name = ?, age = ?, gender = ?, class_name = ?,
               section = ?, email = ?, phone = ? WHERE id = ?""",
            (name, age, gender, class_name, section, email, phone, student_id),
        )


def delete_student(student_id):
    """Delete a student together with their attendance and marks."""
    with closing(connect()) as conn, conn:
        conn.execute("DELETE FROM attendance WHERE student_id = ?", (student_id,))
        conn.execute("DELETE FROM marks WHERE student_id = ?", (student_id,))
        conn.execute("DELETE FROM students WHERE id = ?", (student_id,))


# ---------- Attendance ----------
# The table has UNIQUE (student_id, day), so a student has one record per date.

def get_class_attendance(class_name, day):
    """Students of a class with their status on that date (empty if not saved)."""
    with closing(connect()) as conn:
        return pd.read_sql_query(
            """SELECT s.id, s.name, s.section, a.present
               FROM students s
               LEFT JOIN attendance a ON a.student_id = s.id AND a.day = ?
               WHERE s.class_name = ?
               ORDER BY s.section, s.name, s.id""",
            conn, params=(day.isoformat(), class_name),
        )


def save_attendance(day, records):
    """records maps student id to True (present) or False (absent).
    Saving the same date again updates the old record instead of adding one."""
    with closing(connect()) as conn, conn:
        conn.executemany(
            """INSERT INTO attendance (student_id, day, present) VALUES (?, ?, ?)
               ON CONFLICT (student_id, day) DO UPDATE SET present = excluded.present""",
            [(i, day.isoformat(), int(present)) for i, present in records.items()],
        )


def get_attendance_history(class_name, start, end):
    with closing(connect()) as conn:
        history = pd.read_sql_query(
            """SELECT a.day, s.id, s.name, s.section,
                      CASE a.present WHEN 1 THEN 'Present' ELSE 'Absent' END AS status
               FROM attendance a JOIN students s ON s.id = a.student_id
               WHERE s.class_name = ? AND a.day BETWEEN ? AND ?
               ORDER BY a.day DESC, s.section, s.name, s.id""",
            conn, params=(class_name, start.isoformat(), end.isoformat()),
        )
    history.insert(1, "student_id", [student_code(i) for i in history.pop("id")])
    return history


def get_attendance_percentages(class_name):
    """Present days divided by recorded days, for each student (all dates)."""
    with closing(connect()) as conn:
        result = pd.read_sql_query(
            """SELECT s.id, s.name, s.section,
                      COUNT(a.id) AS days,
                      COALESCE(SUM(a.present), 0) AS present,
                      AVG(a.present) * 100.0 AS percentage
               FROM students s LEFT JOIN attendance a ON a.student_id = s.id
               WHERE s.class_name = ?
               GROUP BY s.id ORDER BY s.section, s.name, s.id""",
            conn, params=(class_name,),
        )
    result.insert(0, "student_id", [student_code(i) for i in result.pop("id")])
    return result


# ---------- Examinations ----------

def read(sql, params=()):
    """Like query(), for SQL that has "?" placeholders."""
    with closing(connect()) as conn:
        return pd.read_sql_query(sql, conn, params=params)


def get_exams():
    return read("SELECT id, title, class_name, exam_date FROM examinations ORDER BY exam_date DESC, id DESC")


def create_exam(title, class_name, exam_date, subjects):
    """subjects is a list of (name, max_marks). Everything is saved, or nothing."""
    with closing(connect()) as conn, conn:
        exam_id = conn.execute(
            "INSERT INTO examinations (title, class_name, exam_date) VALUES (?, ?, ?)",
            (title, class_name, exam_date.isoformat()),
        ).lastrowid
        conn.executemany(
            "INSERT INTO subjects (exam_id, name, max_marks) VALUES (?, ?, ?)",
            [(exam_id, name, max_marks) for name, max_marks in subjects],
        )
    return exam_id


def add_subject(exam_id, name, max_marks):
    """Raises sqlite3.IntegrityError if the exam already has this subject."""
    with closing(connect()) as conn, conn:
        conn.execute("INSERT INTO subjects (exam_id, name, max_marks) VALUES (?, ?, ?)",
                     (exam_id, name, max_marks))


def get_subjects(exam_id):
    return read("SELECT id, name, max_marks FROM subjects WHERE exam_id = ? ORDER BY id", (exam_id,))


def get_exam_marks(exam_id):
    """One row per student per subject. marks is empty if not entered yet.
    Includes the exam's class, plus anyone with marks who has since moved class."""
    return read("""
        SELECT s.id AS student_id, s.name AS student, sub.id AS subject_id,
               sub.name AS subject, sub.max_marks, m.marks
        FROM examinations e
        JOIN subjects sub ON sub.exam_id = e.id
        JOIN students s ON s.class_name = e.class_name OR s.id IN (
            SELECT student_id FROM marks JOIN subjects x ON x.id = marks.subject_id
            WHERE x.exam_id = e.id)
        LEFT JOIN marks m ON m.student_id = s.id AND m.subject_id = sub.id
        WHERE e.id = ?
        ORDER BY s.name, s.id, sub.id
    """, (exam_id,))


def save_marks(subject_id, records):
    """records maps student id to marks. None removes a saved mark."""
    with closing(connect()) as conn, conn:
        for student_id, marks in records.items():
            if marks is None:
                conn.execute("DELETE FROM marks WHERE student_id = ? AND subject_id = ?",
                             (student_id, subject_id))
                continue
            max_marks = conn.execute("SELECT max_marks FROM subjects WHERE id = ?",
                                     (subject_id,)).fetchone()[0]
            if not 0 <= marks <= max_marks:
                raise ValueError(f"Marks must be between 0 and {max_marks}.")
            conn.execute(
                """INSERT INTO marks (student_id, subject_id, marks) VALUES (?, ?, ?)
                   ON CONFLICT (student_id, subject_id) DO UPDATE SET marks = excluded.marks""",
                (student_id, subject_id, marks),
            )


# ---------- Reports ----------

def get_attendance_report(start, end):
    """Every attendance record between two dates, with the student's current class."""
    records = read("""
        SELECT a.day, s.id, s.name, s.class_name, s.section, a.present
        FROM attendance a JOIN students s ON s.id = a.student_id
        WHERE a.day BETWEEN ? AND ?
        ORDER BY a.day, s.class_name, s.section, s.name, s.id
    """, (start.isoformat(), end.isoformat()))
    records.insert(1, "student_id", [student_code(i) for i in records.pop("id")])
    return records
