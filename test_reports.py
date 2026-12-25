"""Report tests. Run with:  python -m unittest"""
import io
import tempfile
import unittest
from datetime import date
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

import database as db
from views import reports


def page():
    from views import reports
    reports.show()


class ReportTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(setattr, db, "DB_PATH", db.DB_PATH)
        db.DB_PATH = Path(folder.name) / "test.db"
        db.init_db()

    def run_page(self):
        app = AppTest.from_function(page, default_timeout=60).run()
        self.assertFalse(app.exception)
        return app

    def test_figures_and_csv(self):
        exam = db.create_exam("Final", "Class 6", date.today(), [("Maths", 100)])
        maths = int(db.get_subjects(exam)["id"].iloc[0])
        first, second = db.get_exam_marks(exam)["student_id"].tolist()[:2]
        db.save_marks(maths, {first: 80, second: 20})
        row = reports.summarise_subjects(db.get_exam_marks(exam)).iloc[0]
        self.assertEqual((row["average"], row["passed"], row["failed"]), (50, 1, 1))

        records = db.get_attendance_report(date(2000, 1, 1), date.today())
        summary = reports.summarise_attendance(records)
        self.assertEqual(summary["days"].sum(), len(records))
        self.assertEqual(summary["present"].sum(), records["present"].sum())

        text = reports.to_csv(pd.DataFrame({"name": ["=1+1", "Asha"]}))
        self.assertEqual(pd.read_csv(io.BytesIO(text), encoding="utf-8-sig")["name"].tolist(),
                         ["'=1+1", "Asha"])
        self.run_page()

    def test_page_with_no_students(self):
        for student_id in db.get_students()["id"].tolist():
            db.delete_student(student_id)
        self.assertTrue(self.run_page().info)


if __name__ == "__main__":
    unittest.main()
