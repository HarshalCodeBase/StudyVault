# StudyVault - All-in-One Student Dashboard

StudyVault is a web-based application designed for students to manage their complete academic life in one place. Students often use different apps for notes, timetable, tasks and expenses, which causes confusion and loss of data. StudyVault solves this problem by providing a single secure dashboard where a student can manage everything after login.

A student can create an account, log in, save subject-wise notes, manage weekly timetable, track daily tasks, record daily expenses, and monitor attendance percentage. All data is stored securely in a database and is linked to the user's account, so one student's data is never visible to another student.

## Key Features

1. User Signup and Login System with secure authentication
2. Personal Dashboard showing today's classes, pending tasks and today's expenses
3. Notes Vault - Create, Search, View, Edit and Delete notes subject-wise
4. Timetable Manager - Add weekly timetable and view current class
5. Task Manager - Add tasks with deadline and mark as Pending / Completed
6. Expense Tracker - Add daily expenses and view monthly total automatically
7. Attendance Tracker - Calculate attendance percentage automatically with low attendance warning

## Technology Used

- **Frontend:** HTML, CSS, JavaScript
- **Backend:** Python Flask
- **Database:** SQLite
- **Tools:** VS Code, GitHub

## Database Design

1. `users` (id, name, email, password, college)
2. `notes` (id, user_id, subject, title, content, date)
3. `tasks` (id, user_id, task, deadline, status)
4. `expenses` (id, user_id, item, amount, date, category)
5. `timetable` (id, user_id, day, subject, time)
6. `attendance` (id, user_id, subject, present, total)

All tables are connected using `user_id` as foreign key to maintain data privacy and accuracy.

## Problem Statement

Students waste time searching notes, forgetting deadlines, and not tracking expenses and attendance. There is no single simple tool made for daily student life.

## Solution

StudyVault provides one dashboard for all daily student needs with a proper database, so data is saved permanently and can be accessed anytime.

## Future Scope

Mobile App version, Reminder notifications, PDF export of notes, and Study Group sharing feature.

## How to Run

1. Open a terminal in this folder:

```bash
cd "Python/projects/StudyVault"
```

2. Create and activate a virtual environment (recommended):

```bash
python -m venv venv
venv\Scripts\activate
```

3. Install dependencies:

```bash
pip install -r requirements.txt
```

4. Start the app:

```bash
python app.py
```

5. Open your browser and go to:

```text
http://127.0.0.1:5000
```

6. Create an account from **Sign Up**, then log in and use the dashboard.

## Project Structure

```text
StudyVault/
├── app.py
├── requirements.txt
├── README.md
├── COLLEGE_FORM_DESCRIPTION.txt
├── GITHUB_DESCRIPTION.txt
├── studyvault.db          (created automatically on first run)
├── static/
│   ├── css/style.css
│   └── js/app.js
└── templates/
    ├── base.html
    ├── login.html
    ├── signup.html
    ├── dashboard.html
    ├── notes.html
    ├── note_view.html
    ├── note_edit.html
    ├── timetable.html
    ├── tasks.html
    ├── expenses.html
    └── attendance.html
```

## Security Notes

- Passwords are stored using Werkzeug password hashing (not plain text).
- Each query is scoped to the logged-in `user_id`, so users only see their own data.
- Change `STUDYVAULT_SECRET` environment variable before deploying publicly.
