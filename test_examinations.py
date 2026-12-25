"""Examination tests. Run with:  python -m unittest"""
import tempfile
import unittest
from datetime import date
from pathlib import Path

from streamlit.testing.v1 import AppTest

import database as db
from views.examinations import calculate_results


def page():
    from views import examinations
    examinations.show()


class ExaminationTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(setattr, db, "DB_PATH", db.DB_PATH)
        db.DB_PATH = Path(folder.name) / "test.db"
        db.init_db()
        self.exam = db.create_exam("Final", "Class 6", date(2026, 3, 1),
                                   [("Maths", 100), ("Science", 50)])
        self.maths, self.science = db.get_subjects(self.exam)["id"].tolist()
        self.student = int(db.get_exam_marks(self.exam)["student_id"].iloc[0])

    def result(self):
        table = calculate_results(db.get_exam_marks(self.exam))
        return table[table["id"] == self.student].iloc[0]

    def test_totals_and_status(self):
        db.save_marks(self.maths, {self.student: 80})
        self.assertEqual(self.result()["Result"], "Incomplete")
        db.save_marks(self.science, {self.student: 40})
        self.assertEqual((self.result()["Total"], self.result()["Percentage"]), (120, 80))
        self.assertEqual(self.result()["Result"], "Pass")
        db.save_marks(self.science, {self.student: 16})  # below 33% of 50
        self.assertEqual(self.result()["Result"], "Fail")
        with self.assertRaises(ValueError):
            db.save_marks(self.science, {self.student: 51})
        db.delete_student(self.student)
        self.assertEqual(int(db.query("SELECT COUNT(*) AS n FROM marks").iloc[0]["n"]), 0)

    def test_page_loads_and_rejects_empty_exam(self):
        app = AppTest.from_function(page, default_timeout=60).run()
        self.assertFalse(app.exception)
        next(b for b in app.button if b.label == "Create exam").click().run()
        self.assertTrue(app.error)


if __name__ == "__main__":
    unittest.main()
