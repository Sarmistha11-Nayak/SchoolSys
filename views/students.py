"""The Students page: add, search, edit and delete students."""
import re

import pandas as pd
import streamlit as st

import database as db

GENDERS = ["Male", "Female"]
CLASSES = ["Class 6", "Class 7", "Class 8", "Class 9", "Class 10"]
SECTIONS = ["A", "B", "C", "D"]


def show():
    st.title("Students")
    st.caption("Add, find and update student records.")

    # A message saved just before the page refreshed
    if "message" in st.session_state:
        st.toast(st.session_state.pop("message"), icon="✅")

    students = db.get_students()
    list_tab, add_tab, edit_tab = st.tabs(["All students", "Add student", "Edit or delete"])
    with list_tab:
        show_table(students)
    with add_tab:
        show_add_form()
    with edit_tab:
        show_edit_form(students)


def show_table(students):
    search = st.text_input("Search", placeholder="Name, student ID, class, email or phone").strip()
    table = students.drop(columns="id")
    if search:
        text = table.astype(object).fillna("").astype(str).agg(" | ".join, axis=1)
        table = table[text.str.contains(search, case=False, regex=False)]

    st.caption(f"{len(table)} of {len(students)} students")
    st.dataframe(
        table, hide_index=True, width="stretch",
        column_config={
            "student_id": "Student ID", "name": "Name", "age": "Age",
            "gender": "Gender", "class_name": "Class", "section": "Section",
            "email": "Email", "phone": "Phone",
        },
    )


def student_fields(student):
    """The inputs shared by the add and edit forms."""
    def index_of(options, value):
        return options.index(value) if value in options else None

    left, right = st.columns(2)
    name = left.text_input("Full name *", value=student.get("name") or "")
    age = right.number_input(
        "Age *", min_value=3, max_value=25, step=1,
        value=None if pd.isna(student.get("age")) else int(student["age"]),
    )
    gender = left.selectbox("Gender *", GENDERS, index=index_of(GENDERS, student.get("gender")))
    class_name = right.selectbox("Class *", CLASSES, index=index_of(CLASSES, student.get("class_name")))
    section = left.selectbox("Section *", SECTIONS, index=index_of(SECTIONS, student.get("section")))
    email = right.text_input("Email", value=clean(student.get("email")))
    phone = left.text_input("Phone number", value=clean(student.get("phone")))

    return {
        "name": name.strip(), "age": age, "gender": gender, "class_name": class_name,
        "section": section, "email": email.strip(), "phone": phone.strip(),
    }


def clean(value):
    """Show an empty box instead of a missing value."""
    return "" if pd.isna(value) else str(value)


def find_errors(data):
    errors = []
    required = [data[key] for key in ("name", "age", "gender", "class_name", "section")]
    if any(value in (None, "") for value in required):
        errors.append("Fill in all the fields marked *.")
    if data["email"] and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", data["email"]):
        errors.append("Enter an email like name@example.com.")
    digits = re.sub(r"[ +\-]", "", data["phone"])
    if data["phone"] and not re.fullmatch(r"\d{7,15}", digits):
        errors.append("Enter a phone number with 7 to 15 digits.")
    return errors


def show_add_form():
    # Changing the form's key after saving gives a fresh, empty form
    number = st.session_state.setdefault("form_number", 0)
    with st.form(f"add_student_{number}"):
        data = student_fields({})
        submitted = st.form_submit_button("Add student", type="primary")

    if submitted:
        errors = find_errors(data)
        if errors:
            st.error(" ".join(errors))
        else:
            new_id = db.add_student(**data)
            st.session_state["form_number"] += 1
            finish(f"Added {data['name']} ({new_id}).")


def show_edit_form(students):
    if students.empty:
        st.info("There are no students yet. Add one first.")
        return

    by_id = students.set_index("id").to_dict("index")
    confirm_delete = st.session_state.get("confirm_delete")
    if confirm_delete in by_id:
        student_id = confirm_delete
    else:
        student_id = st.selectbox(
            "Choose a student", list(by_id), index=None, key="selected_student",
            placeholder="Type a name or student ID",
            format_func=lambda i: f"{by_id[i]['student_id']}: {by_id[i]['name']}",
        )
        if student_id is None:
            return

    student = by_id[student_id]
    with st.form(f"edit_student_{student_id}"):
        data = student_fields(student)
        submitted = st.form_submit_button("Save changes", type="primary")

    if submitted:
        errors = find_errors(data)
        if errors:
            st.error(" ".join(errors))
        else:
            db.update_student(student_id, **data)
            finish(f"Saved changes to {data['name']}.")

    # Deleting takes two clicks. We remember WHICH student was chosen.
    if st.button("Delete student", key="delete"):
        st.session_state["confirm_delete"] = student_id

    if st.session_state.get("confirm_delete") == student_id:
        st.warning(
            f"Delete {student['name']} ({student['student_id']}) and their "
            "attendance and exam marks? This cannot be undone."
        )
        yes, no = st.columns(2)
        if yes.button("Yes, delete", type="primary", key="yes"):
            db.delete_student(student_id)
            del st.session_state["confirm_delete"]
            finish(f"Deleted {student['name']}.")
        if no.button("Cancel", key="no"):
            del st.session_state["confirm_delete"]
            st.rerun()


def finish(message):
    """Remember a success message for the rerun caused by the button."""
    st.session_state["message"] = message
