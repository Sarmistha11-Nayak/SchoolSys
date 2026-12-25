"""Start the app with:  streamlit run app.py"""
import streamlit as st

import database as db
from views import attendance, dashboard, examinations, reports, students

st.set_page_config(page_title="SchoolSys", page_icon="🏫", layout="wide")
db.init_db()


pages = [
    st.Page(dashboard.show, title="Dashboard", icon=":material/dashboard:", default=True),
    st.Page(students.show, title="Students", url_path="students",
            icon=":material/group:"),
    st.Page(attendance.show, title="Attendance", url_path="attendance",
            icon=":material/event_available:"),
    st.Page(examinations.show, title="Examinations", url_path="examinations",
            icon=":material/edit_note:"),
    st.Page(reports.show, title="Reports", url_path="reports",
            icon=":material/bar_chart:"),
]

current_page = st.navigation(pages)
st.sidebar.markdown("## 🏫 SchoolSys")
st.sidebar.caption("School administration")
current_page.run()
