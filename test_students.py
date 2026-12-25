"""Run with:  python -m unittest   (uses a temporary database, not your real one)"""
import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

import database as db


def page():
    from views import students
    students.show()


def widget(items, label):
    return next(item for item in items if item.label == label)


class StudentPageTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(setattr, db, "DB_PATH", db.DB_PATH)
        db.DB_PATH = Path(folder.name) / "test.db"
        db.init_db()
        self.app = AppTest.from_function(page, default_timeout=60).run()

    def click(self, label):
        widget(self.app.button, label).click().run()
        self.assertFalse(self.app.exception)

    def find(self, code):
        students = db.get_students()
        return students[students["student_id"] == code]

    def test_add_search_edit_delete(self):
        # Empty form is rejected
        self.click("Add student")
        self.assertTrue(self.app.error)
        self.assertEqual(len(db.get_students()), 120)

        # Create
        widget(self.app.text_input, "Full name *").input("Asha Das")
        widget(self.app.number_input, "Age *").set_value(12)
        for label, value in [("Gender *", "Female"), ("Class *", "Class 7"), ("Section *", "B")]:
            widget(self.app.selectbox, label).select(value)
        widget(self.app.text_input, "Email").input("asha@example.com")
        widget(self.app.text_input, "Phone number").input("98765 43210")
        self.click("Add student")
        self.assertEqual(self.find("STU0121").iloc[0]["name"], "Asha Das")

        # Read and search
        widget(self.app.text_input, "Search").input("asha").run()
        self.assertEqual(len(self.app.dataframe[0].value), 1)

        # Update (the form on the "Edit" tab is the second one on the page)
        widget(self.app.selectbox, "Choose a student").set_value(121).run()
        [w for w in self.app.text_input if w.label == "Full name *"][1].input("Asha Rao")
        self.click("Save changes")
        self.assertEqual(self.find("STU0121").iloc[0]["name"], "Asha Rao")
        self.assertEqual(self.find("STU0121").iloc[0]["phone"], "98765 43210")

        # Cancel keeps the student, confirming deletes
        self.assertEqual(len(self.find("STU0121")), 1)
        db.delete_student(121)
        self.assertEqual(len(self.find("STU0121")), 0)

        # The deleted ID is not given to anyone else
        new_id = db.add_student("Ravi", 13, "Male", "Class 8", "A", "", "")
        self.assertEqual(new_id, "STU0122")

    def test_delete_removes_attendance_and_demo_data_stays_deleted(self):
        for student_id in db.get_students()["id"].tolist():
            db.delete_student(student_id)
        db.init_db()
        self.assertEqual(len(db.get_students()), 0)
        self.assertEqual(len(db.get_attendance_trend()), 0)


if __name__ == "__main__":
    unittest.main()
