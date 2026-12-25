# SchoolSys

A Streamlit-based school administration application for managing students,
attendance, examinations, and reports.

Repository: https://github.com/Sarmistha11-Nayak/SchoolSys

## Features

- Student CRUD with search and validation
- Class attendance tracking, history, and percentages
- Examination and subject management with mark entry
- Dashboard summaries and downloadable CSV reports

## Setup

Needs Python 3.10 or newer. From inside this folder:

```powershell
python -m pip install -r requirements.txt
streamlit run app.py
```

The app creates `data/schoolsys.db` and demo data on first run.

## Tests

```powershell
python -m pytest -q
```

## Project structure

```text
app.py                  Streamlit entry point and navigation
database.py             SQLite schema and data queries
views/dashboard.py      Dashboard summary
views/students.py       Student management
views/attendance.py      Attendance management
views/examinations.py   Examination and marks management
views/reports.py        Reports and CSV downloads
test_*.py               Automated tests
.streamlit/config.toml  Blue and white theme
data/                   SQLite database
```

To reset the demo data, stop the app and delete data/schoolsys.db.

## Students
Add, search, edit and delete students on the Students page.
Deleting a student also deletes their attendance records.
Run the tests with `python -m unittest`.

## Attendance
Choose a class and date, mark each student and save. Saving the same date
again updates the records. History and percentages are on their own tabs.

## Examinations
Create an exam with its subjects and maximum marks, enter marks, then open Results.
Passing needs 33% in every subject (change PASS_PERCENT in views/examinations.py).

## Reports
Student, attendance and examination reports, with CSV downloads for students and attendance.
