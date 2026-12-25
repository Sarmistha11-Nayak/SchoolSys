"""The Examinations page: create exams, enter marks and view results."""
import sqlite3
from datetime import date

import pandas as pd
import streamlit as st

import database as db
from views.students import CLASSES

PASS_PERCENT = 33  # needed in EVERY subject to pass


def show():
    st.title("Examinations")
    st.caption(f"Pass mark: {PASS_PERCENT}% in every subject.")

    if "message" in st.session_state:
        st.toast(st.session_state.pop("message"), icon="✅")

    create_tab, subject_tab, marks_tab, result_tab = st.tabs(
        ["Create exam", "Add subject", "Enter marks", "Results"]
    )
    with create_tab:
        show_create()

    exams = db.get_exams()
    if exams.empty:
        return
    labels = {e.id: f"{e.title}, {e.class_name}, {e.exam_date} (#{e.id})" for e in exams.itertuples()}
    with subject_tab:
        show_add_subject(labels)
    with marks_tab:
        show_marks(labels)
    with result_tab:
        show_results(labels)


def finish(message):
    st.session_state["message"] = message
    st.rerun()


def choose_exam(labels, key):
    return st.selectbox("Examination", list(labels), format_func=labels.get, key=key)


def show_create():
    number = st.session_state.setdefault("exam_form", 0)
    with st.form(f"create_exam_{number}"):
        title = st.text_input("Exam name *", placeholder="Annual Examination")
        left, right = st.columns(2)
        class_name = left.selectbox("Class *", CLASSES)
        exam_date = right.date_input("Exam date *", value=date.today(), format="DD/MM/YYYY")
        st.write("Subjects (leave unused rows blank)")
        rows = []
        for i in range(6):
            left, right = st.columns([3, 1])
            name = left.text_input(f"Subject {i + 1}")
            max_marks = right.number_input(f"Maximum marks {i + 1}", 1, 1000, 100)
            rows.append((name.strip(), max_marks))
        submitted = st.form_submit_button("Create exam", type="primary")

    if submitted:
        subjects = [row for row in rows if row[0]]
        names = [name.lower() for name, _ in subjects]
        if not title.strip() or not subjects:
            st.error("Enter an exam name and at least one subject.")
        elif len(names) != len(set(names)):
            st.error("Each subject can appear only once.")
        else:
            db.create_exam(title.strip(), class_name, exam_date, subjects)
            st.session_state["exam_form"] += 1
            finish(f"Created {title.strip()} for {class_name}.")


def show_add_subject(labels):
    exam_id = choose_exam(labels, "subject_exam")
    subjects = db.get_subjects(exam_id)
    if subjects.empty:
        st.info("This exam has no subjects yet.")
    else:
        st.dataframe(subjects[["name", "max_marks"]], hide_index=True,
                     column_config={"name": "Subject", "max_marks": "Maximum marks"})

    with st.form("add_subject", clear_on_submit=True):
        name = st.text_input("New subject").strip()
        max_marks = st.number_input("Maximum marks", 1, 1000, 100)
        submitted = st.form_submit_button("Add subject")

    if submitted:
        if not name:
            st.error("Enter a subject name.")
            return
        try:
            db.add_subject(exam_id, name, max_marks)
        except sqlite3.IntegrityError:
            st.error(f"This exam already has {name}.")
        else:
            finish(f"Added {name}.")


def show_marks(labels):
    exam_id = choose_exam(labels, "marks_exam")
    subjects = db.get_subjects(exam_id).set_index("id")
    if subjects.empty:
        st.info("Add a subject to this exam first.")
        return
    subject_id = st.selectbox(
        "Subject", subjects.index.tolist(), key=f"subject_{exam_id}",
        format_func=lambda i: f"{subjects.name[i]} (out of {subjects.max_marks[i]})",
    )
    data = db.get_exam_marks(exam_id)
    data = data[data["subject_id"] == subject_id]
    if data.empty:
        st.info("No students in this class yet.")
        return

    records = {}
    with st.form(f"marks_{subject_id}"):
        for row in data.itertuples():
            records[row.student_id] = st.number_input(
                f"{row.student} ({db.student_code(row.student_id)})",
                min_value=0.0, max_value=float(row.max_marks), step=1.0,
                value=None if pd.isna(row.marks) else float(row.marks),
                key=f"mark_{subject_id}_{row.student_id}",
                placeholder="Not entered",
            )
        submitted = st.form_submit_button("Save marks", type="primary")

    if submitted:
        db.save_marks(subject_id, records)
        finish("Marks saved.")


def calculate_results(data):
    """Turn one-row-per-subject data into one row per student."""
    results = []
    for student_id, rows in data.groupby("student_id", sort=False):
        total = rows["marks"].sum()
        maximum = rows["max_marks"].sum()
        complete = rows["marks"].notna().all()
        passed = (rows["marks"] * 100 >= rows["max_marks"] * PASS_PERCENT).all()
        results.append({
            "id": student_id,
            "Student ID": db.student_code(student_id),
            "Name": rows["student"].iloc[0],
            "Total": total,
            "Maximum": maximum,
            "Percentage": round(total * 100 / maximum, 2) if complete else None,
            "Result": ("Pass" if passed else "Fail") if complete else "Incomplete",
        })
    return pd.DataFrame(results)


def show_results(labels):
    exam_id = choose_exam(labels, "result_exam")
    data = db.get_exam_marks(exam_id)
    if data.empty:
        st.info("Results need at least one subject and one student in the class.")
        return

    results = calculate_results(data)
    st.dataframe(results.drop(columns="id"), hide_index=True, width="stretch")

    st.subheader("Student result")
    by_id = results.set_index("id").to_dict("index")
    student_id = st.selectbox(
        "Student", list(by_id), key=f"result_student_{exam_id}",
        format_func=lambda i: f"{by_id[i]['Student ID']}: {by_id[i]['Name']}",
    )
    result = by_id[student_id]
    percentage = result["Percentage"]
    with st.container(horizontal=True):
        st.metric("Total", f"{result['Total']:g} / {result['Maximum']}", border=True)
        st.metric("Percentage", "Pending" if pd.isna(percentage) else f"{percentage:.2f}%", border=True)
        st.metric("Result", result["Result"], border=True)
    subjects = data[data["student_id"] == student_id]
    st.dataframe(
        subjects[["subject", "marks", "max_marks"]], hide_index=True, width="stretch",
        column_config={"subject": "Subject", "marks": "Marks", "max_marks": "Maximum marks"},
    )
