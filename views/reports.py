"""The Reports page: students, attendance and examinations."""
from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st

import database as db
from views.dashboard import COLORS, show_chart
from views.examinations import PASS_PERCENT, calculate_results
from views.students import CLASSES

ORDER = {"class_name": CLASSES}


def show():
    st.title("Reports")
    st.caption("Built from the records saved in the school database.")
    students_tab, attendance_tab, exam_tab = st.tabs(["Students", "Attendance", "Examinations"])
    with students_tab:
        show_students()
    with attendance_tab:
        show_attendance()
    with exam_tab:
        show_exams()


def to_csv(table):
    """CSV text that spreadsheet programs will not run as a formula."""
    def safe(value):
        if isinstance(value, str) and value.startswith(("=", "+", "-", "@")):
            return "'" + value
        return value

    cleaned = table.copy()
    for column in cleaned.columns:
        cleaned[column] = cleaned[column].astype(object).map(safe)
    return cleaned.to_csv(index=False).encode("utf-8-sig")


def show_metrics(values):
    with st.container(horizontal=True):
        for label, value in values:
            st.metric(label, value, border=True)


def show_students():
    students = db.get_students().drop(columns="id")
    if students.empty:
        st.info("No students yet. Add them on the Students page.")
        return

    show_metrics([
        ("Total students", len(students)),
        ("Male", int((students["gender"] == "Male").sum())),
        ("Female", int((students["gender"] == "Female").sum())),
    ])
    counts = students.groupby(["class_name", "gender"]).size().reset_index(name="students")
    figure = px.bar(
        counts, x="class_name", y="students", color="gender", barmode="group",
        color_discrete_map=COLORS, category_orders=ORDER,
        labels={"class_name": "", "students": "Students"},
    )
    show_chart(figure, "Class-wise distribution")

    by_section = pd.crosstab(
        students["class_name"], students["section"].fillna("Not set"),
        margins=True, margins_name="Total",
    )
    order = [c for c in CLASSES + ["Total"] if c in by_section.index]
    st.subheader("Students by class and section")
    st.dataframe(by_section.loc[order].rename_axis("Class").reset_index(),
                 hide_index=True, width="stretch")

    st.download_button("Download student report (CSV)", to_csv(students),
                       "students.csv", "text/csv", type="primary")


def summarise_attendance(records):
    """One row per student: days recorded, days present and percentage."""
    summary = records.groupby(
        ["student_id", "name", "class_name", "section"], dropna=False, sort=False
    )["present"].agg(days="count", present="sum").reset_index()
    summary["percentage"] = (summary["present"] * 100 / summary["days"]).round(2)
    return summary


def show_attendance():
    left, middle, right = st.columns(3)
    start = left.date_input("From", date.today() - timedelta(days=30), format="DD/MM/YYYY")
    end = middle.date_input("To", date.today(), format="DD/MM/YYYY")
    class_name = right.selectbox("Class", ["All classes"] + CLASSES)
    if start > end:
        st.error('Choose a "From" date that is on or before the "To" date.')
        return

    records = db.get_attendance_report(start, end)
    if class_name != "All classes":
        records = records[records["class_name"] == class_name]
    if records.empty:
        st.info("No attendance saved for this selection.")
        return

    present = int(records["present"].sum())
    show_metrics([
        ("Average attendance", f"{present * 100 / len(records):.1f}%"),
        ("Present entries", present),
        ("Absent entries", len(records) - present),
        ("Days recorded", records["day"].nunique()),
    ])
    by_class = (records.groupby("class_name")["present"].mean() * 100).reset_index()
    figure = px.bar(
        by_class, x="class_name", y="present", category_orders=ORDER,
        labels={"class_name": "", "present": "Present (%)"},
        color_discrete_sequence=[COLORS["Male"]],
    )
    figure.update_yaxes(range=[0, 100])
    show_chart(figure, "Attendance by class")

    summary = summarise_attendance(records)
    st.subheader("Attendance by student")
    st.dataframe(summary, hide_index=True, width="stretch")

    daily = records.assign(status=records["present"].map({1: "Present", 0: "Absent"}))
    left, right = st.columns(2)
    left.download_button("Download summary (CSV)", to_csv(summary),
                         "attendance_summary.csv", "text/csv", type="primary")
    right.download_button("Download daily records (CSV)", to_csv(daily.drop(columns="present")),
                          "attendance_records.csv", "text/csv")


def summarise_subjects(data):
    """Average percentage and pass/fail counts for each subject (entered marks only)."""
    entered = data.dropna(subset=["marks"]).copy()
    entered["percentage"] = entered["marks"].astype(float) * 100 / entered["max_marks"]
    entered["passed"] = entered["marks"] * 100 >= entered["max_marks"] * PASS_PERCENT
    summary = entered.groupby("subject", sort=False).agg(
        students=("passed", "size"), average=("percentage", "mean"), passed=("passed", "sum")
    ).reset_index()
    summary["failed"] = summary["students"] - summary["passed"]
    summary["average"] = summary["average"].round(2)
    return summary


def show_exams():
    exams = db.get_exams()
    if exams.empty:
        st.info("No examinations yet. Create one on the Examinations page.")
        return
    labels = {e.id: f"{e.title}, {e.class_name}, {e.exam_date} (#{e.id})" for e in exams.itertuples()}
    exam_id = st.selectbox("Examination", list(labels), format_func=labels.get, key="report_exam")

    data = db.get_exam_marks(exam_id)
    if data.empty or data["marks"].isna().all():
        st.info("No marks entered for this exam yet. Add them on the Examinations page.")
        return

    results = calculate_results(data)
    passed = int((results["Result"] == "Pass").sum())
    failed = int((results["Result"] == "Fail").sum())
    complete = passed + failed
    show_metrics([
        ("Passed", passed),
        ("Failed", failed),
        ("Incomplete", len(results) - complete),
        ("Pass rate", f"{passed * 100 / complete:.1f}%" if complete else "Pending"),
        ("Class average", f"{results['Percentage'].mean():.1f}%" if complete else "Pending"),
    ])

    subjects = summarise_subjects(data)
    left, right = st.columns(2)
    with left:
        figure = px.bar(
            subjects, x="subject", y="average", color_discrete_sequence=[COLORS["Male"]],
            labels={"subject": "", "average": "Average (%)"},
        )
        figure.update_yaxes(range=[0, 100])
        show_chart(figure, "Average by subject")
    with right:
        figure = px.bar(
            subjects, x="subject", y=["passed", "failed"],
            color_discrete_map={"passed": "#1D5FD1", "failed": "#D9534F"},
            labels={"subject": "", "value": "Students"},
        )
        show_chart(figure, "Pass and fail by subject")

    st.subheader("Performance by student")
    st.dataframe(results.drop(columns="id"), hide_index=True, width="stretch")
