"""The Attendance page: mark, review and summarise attendance."""
from datetime import date, timedelta

import pandas as pd
import streamlit as st

import database as db
from views.students import CLASSES

LABELS = {"student_id": "Student ID", "name": "Name", "section": "Section"}


def show():
    st.title("Attendance")
    st.caption("Mark daily attendance and review past records.")

    if "message" in st.session_state:
        st.toast(st.session_state.pop("message"), icon="✅")

    class_name = st.selectbox("Class", CLASSES, key="attendance_class")
    mark_tab, history_tab, percent_tab = st.tabs(
        ["Mark attendance", "History", "Student percentages"]
    )
    with mark_tab:
        show_marking(class_name)
    with history_tab:
        show_history(class_name)
    with percent_tab:
        show_percentages(class_name)


def show_marking(class_name):
    day = st.date_input("Date", value=date.today(), max_value=date.today(), format="DD/MM/YYYY")
    students = db.get_class_attendance(class_name, day)
    if students.empty:
        st.info("No students in this class yet. Add them on the Students page.")
        return

    saved = students["present"].notna().sum()
    if saved == 0:
        st.info("Not saved for this date yet. Everyone starts as Present.")
    elif saved < len(students):
        st.warning(f"{len(students) - saved} students have no record for this date yet.")
    else:
        st.success("Already saved for this date. Saving again updates it.")

    records = {}
    with st.form(f"mark_{class_name}_{day}"):
        for student in students.itertuples():
            section = "" if pd.isna(student.section) else f", section {student.section}"
            status = st.radio(
                f"{student.name} ({db.student_code(student.id)}{section})",
                ["Present", "Absent"],
                index=1 if student.present == 0 else 0,
                horizontal=True,
                key=f"status_{day}_{student.id}",
            )
            records[student.id] = status == "Present"
        submitted = st.form_submit_button("Save attendance", type="primary")

    if submitted:
        db.save_attendance(day, records)
        st.session_state["message"] = f"Saved attendance for {len(records)} students."
        st.rerun()


def show_history(class_name):
    left, right = st.columns(2)
    start = left.date_input("From", value=date.today() - timedelta(days=30), format="DD/MM/YYYY")
    end = right.date_input("To", value=date.today(), format="DD/MM/YYYY")
    if start > end:
        st.error('Choose a "From" date that is on or before the "To" date.')
        return

    history = db.get_attendance_history(class_name, start, end)
    if history.empty:
        st.info("No attendance saved for these dates.")
        return

    present = (history["status"] == "Present").sum()
    st.caption(f"{len(history)} records: {present} present, {len(history) - present} absent.")
    st.dataframe(
        history, hide_index=True, width="stretch",
        column_config={**LABELS, "day": "Date", "status": "Status"},
    )


def show_percentages(class_name):
    result = db.get_attendance_percentages(class_name)
    if result.empty:
        st.info("No students in this class yet.")
        return

    st.caption("All saved dates. Blank means nothing has been recorded yet.")
    st.dataframe(
        result, hide_index=True, width="stretch",
        column_config={
            **LABELS,
            "days": "Days recorded",
            "present": "Days present",
            "percentage": st.column_config.ProgressColumn(
                "Attendance", min_value=0, max_value=100, format="%.1f%%"
            ),
        },
    )
