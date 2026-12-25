"""The Dashboard page."""
from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st

import database as db

COLORS = {"Male": "#1D5FD1", "Female": "#7FB2F5"}
CLASS_ORDER = ["Class 6", "Class 7", "Class 8", "Class 9", "Class 10"]


def show_chart(figure, title):
    """Give every chart the same look, inside a bordered card."""
    figure.update_layout(
        height=320,
        margin=dict(l=10, r=10, t=10, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", y=-0.2, title=None),
    )
    with st.container(border=True):
        st.subheader(title)
        st.plotly_chart(figure, width="stretch", config={"displayModeBar": False})


def show():
    st.title("Dashboard")
    st.caption(f"School overview for {date.today():%d %B %Y}. Showing demo data.")

    summary = db.get_summary()
    attendance = summary["attendance"]
    cards = [
        ("Total students", int(summary["total"])),
        ("Male students", int(summary["male"])),
        ("Female students", int(summary["female"])),
        ("Average attendance", "No data" if pd.isna(attendance) else f"{attendance:.1f}%"),
        ("Total examinations", int(summary["exams"])),
    ]
    with st.container(horizontal=True):
        for label, value in cards:
            st.metric(label, value, border=True)

    left, right = st.columns([2, 1])
    with left:
        figure = px.bar(
            db.get_class_counts(), x="class_name", y="students", color="gender",
            color_discrete_map=COLORS, category_orders={"class_name": CLASS_ORDER},
            labels={"class_name": "", "students": "Students"},
        )
        show_chart(figure, "Students by class")
    with right:
        genders = pd.DataFrame(
            {"gender": ["Male", "Female"], "students": [summary["male"], summary["female"]]}
        )
        figure = px.pie(
            genders, names="gender", values="students", hole=0.65,
            color="gender", color_discrete_map=COLORS,
        )
        show_chart(figure, "Gender ratio")

    left, right = st.columns([2, 1])
    with left:
        figure = px.line(
            db.get_attendance_trend(), x="day", y="attendance", markers=True,
            labels={"day": "", "attendance": "Present (%)"},
        )
        figure.update_traces(line_color="#1D5FD1", line_width=3)
        figure.update_xaxes(type="date", tickformat="%d %b")
        figure.update_yaxes(range=[0, 100])
        show_chart(figure, "Daily attendance")
    with right:
        with st.container(border=True):
            st.subheader("Upcoming exams")
            st.dataframe(db.get_upcoming_exams(), hide_index=True, height=320, width="stretch")
