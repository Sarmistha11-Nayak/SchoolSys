"""Attendance tests. Run with:  python -m unittest"""
import tempfile
import unittest
from datetime import date
from pathlib import Path

from streamlit.testing.v1 import AppTest

import database as db


def page():
    from views import attendance
    attendance.show()


class AttendanceTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(setattr, db, "DB_PATH", db.DB_PATH)
        db.DB_PATH = Path(folder.name) / "test.db"
        db.init_db()

    def count(self, day):
        return int(db.query(
            f"SELECT COUNT(*) AS n FROM attendance WHERE day = '{day.isoformat()}'"
        ).iloc[0]["n"])

    def test_page_saves_once_per_student_and_updates(self):
        app = AppTest.from_function(page, default_timeout=60).run()
        size = len(db.get_class_attendance("Class 6", date.today()))

        app.button[0].click().run()
        self.assertEqual(self.count(date.today()), size)

        app.radio[0].set_value("Absent")
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(self.count(date.today()), size)  # no duplicates
        saved = db.get_class_attendance("Class 6", date.today())
        self.assertEqual((saved["present"] == 0).sum(), 1)

    def test_percentage_and_history(self):
        new_id = int(db.add_student("Test", 12, "Male", "Class 6", "A", "", "")[3:])

        def row():
            table = db.get_attendance_percentages("Class 6")
            return table[table["student_id"] == db.student_code(new_id)].iloc[0]

        self.assertEqual(row()["days"], 0)
        for day, present in [(1, True), (2, True), (3, False), (4, True)]:
            db.save_attendance(date(2020, 1, day), {new_id: present})
        self.assertEqual(row()["percentage"], 75)
        history = db.get_attendance_history("Class 6", date(2020, 1, 1), date(2020, 1, 4))
        self.assertEqual(len(history), 4)


if __name__ == "__main__":
    unittest.main()
