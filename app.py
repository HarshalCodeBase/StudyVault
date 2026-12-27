import os
import sqlite3
from datetime import date, datetime
from functools import wraps

from flask import (
    Flask,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("STUDYVAULT_SECRET", "studyvault-dev-secret-change-me")

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(BASE_DIR, "studyvault.db")

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
EXPENSE_CATEGORIES = ["Food", "Travel", "Books", "Stationery", "Fees", "Other"]


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DATABASE)
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            college TEXT
        );

        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            subject TEXT NOT NULL,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            date TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            task TEXT NOT NULL,
            deadline TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending',
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            item TEXT NOT NULL,
            amount REAL NOT NULL,
            date TEXT NOT NULL,
            category TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS timetable (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            day TEXT NOT NULL,
            subject TEXT NOT NULL,
            time TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            subject TEXT NOT NULL,
            present INTEGER NOT NULL DEFAULT 0,
            total INTEGER NOT NULL DEFAULT 0,
            UNIQUE(user_id, subject),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        """
    )
    db.commit()
    db.close()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


def current_user():
    if "user_id" not in session:
        return None
    return get_db().execute(
        "SELECT id, name, email, college FROM users WHERE id = ?",
        (session["user_id"],),
    ).fetchone()


def today_name():
    return datetime.now().strftime("%A")


def month_prefix():
    return date.today().strftime("%Y-%m")


@app.context_processor
def inject_globals():
    return {
        "current_user": current_user(),
        "days": DAYS,
        "expense_categories": EXPENSE_CATEGORIES,
        "today": date.today().isoformat(),
        "today_name": today_name(),
    }


@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        college = request.form.get("college", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if not all([name, email, password, confirm]):
            flash("Please fill in all required fields.", "error")
        elif password != confirm:
            flash("Passwords do not match.", "error")
        elif len(password) < 6:
            flash("Password must be at least 6 characters.", "error")
        else:
            db = get_db()
            existing = db.execute(
                "SELECT id FROM users WHERE email = ?", (email,)
            ).fetchone()
            if existing:
                flash("An account with this email already exists.", "error")
            else:
                db.execute(
                    "INSERT INTO users (name, email, password, college) VALUES (?, ?, ?, ?)",
                    (name, email, generate_password_hash(password), college),
                )
                db.commit()
                flash("Account created successfully. Please log in.", "success")
                return redirect(url_for("login"))

    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()

        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]
            flash(f"Welcome back, {user['name']}!", "success")
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "error")

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    uid = session["user_id"]
    today = date.today().isoformat()
    day = today_name()
    month = month_prefix()

    classes = db.execute(
        """
        SELECT * FROM timetable
        WHERE user_id = ? AND day = ?
        ORDER BY time
        """,
        (uid, day),
    ).fetchall()

    pending_tasks = db.execute(
        """
        SELECT * FROM tasks
        WHERE user_id = ? AND status = 'Pending'
        ORDER BY deadline
        LIMIT 6
        """,
        (uid,),
    ).fetchall()

    today_expenses = db.execute(
        """
        SELECT * FROM expenses
        WHERE user_id = ? AND date = ?
        ORDER BY id DESC
        """,
        (uid, today),
    ).fetchall()

    today_total = db.execute(
        "SELECT COALESCE(SUM(amount), 0) AS total FROM expenses WHERE user_id = ? AND date = ?",
        (uid, today),
    ).fetchone()["total"]

    month_total = db.execute(
        "SELECT COALESCE(SUM(amount), 0) AS total FROM expenses WHERE user_id = ? AND date LIKE ?",
        (uid, f"{month}%"),
    ).fetchone()["total"]

    notes_count = db.execute(
        "SELECT COUNT(*) AS c FROM notes WHERE user_id = ?", (uid,)
    ).fetchone()["c"]

    attendance_rows = db.execute(
        "SELECT * FROM attendance WHERE user_id = ?", (uid,)
    ).fetchall()

    low_attendance = []
    overall = None
    if attendance_rows:
        present_sum = sum(r["present"] for r in attendance_rows)
        total_sum = sum(r["total"] for r in attendance_rows)
        if total_sum > 0:
            overall = round((present_sum / total_sum) * 100, 1)
        for row in attendance_rows:
            if row["total"] > 0:
                pct = round((row["present"] / row["total"]) * 100, 1)
                if pct < 75:
                    low_attendance.append({"subject": row["subject"], "percent": pct})

    return render_template(
        "dashboard.html",
        classes=classes,
        pending_tasks=pending_tasks,
        today_expenses=today_expenses,
        today_total=today_total,
        month_total=month_total,
        notes_count=notes_count,
        overall_attendance=overall,
        low_attendance=low_attendance,
    )


@app.route("/notes", methods=["GET", "POST"])
@login_required
def notes():
    db = get_db()
    uid = session["user_id"]

    if request.method == "POST":
        subject = request.form.get("subject", "").strip()
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        if not all([subject, title, content]):
            flash("Please fill in subject, title and content.", "error")
        else:
            db.execute(
                """
                INSERT INTO notes (user_id, subject, title, content, date)
                VALUES (?, ?, ?, ?, ?)
                """,
                (uid, subject, title, content, date.today().isoformat()),
            )
            db.commit()
            flash("Note saved.", "success")
            return redirect(url_for("notes"))

    q = request.args.get("q", "").strip()
    subject_filter = request.args.get("subject", "").strip()

    query = "SELECT * FROM notes WHERE user_id = ?"
    params = [uid]
    if q:
        query += " AND (title LIKE ? OR content LIKE ? OR subject LIKE ?)"
        like = f"%{q}%"
        params.extend([like, like, like])
    if subject_filter:
        query += " AND subject = ?"
        params.append(subject_filter)
    query += " ORDER BY date DESC, id DESC"

    notes_list = db.execute(query, params).fetchall()
    subjects = db.execute(
        "SELECT DISTINCT subject FROM notes WHERE user_id = ? ORDER BY subject",
        (uid,),
    ).fetchall()

    return render_template(
        "notes.html",
        notes=notes_list,
        subjects=subjects,
        q=q,
        subject_filter=subject_filter,
    )


@app.route("/notes/<int:note_id>")
@login_required
def view_note(note_id):
    note = get_db().execute(
        "SELECT * FROM notes WHERE id = ? AND user_id = ?",
        (note_id, session["user_id"]),
    ).fetchone()
    if not note:
        flash("Note not found.", "error")
        return redirect(url_for("notes"))
    return render_template("note_view.html", note=note)


@app.route("/notes/<int:note_id>/edit", methods=["GET", "POST"])
@login_required
def edit_note(note_id):
    db = get_db()
    note = db.execute(
        "SELECT * FROM notes WHERE id = ? AND user_id = ?",
        (note_id, session["user_id"]),
    ).fetchone()
    if not note:
        flash("Note not found.", "error")
        return redirect(url_for("notes"))

    if request.method == "POST":
        subject = request.form.get("subject", "").strip()
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        if not all([subject, title, content]):
            flash("Please fill in subject, title and content.", "error")
        else:
            db.execute(
                """
                UPDATE notes
                SET subject = ?, title = ?, content = ?, date = ?
                WHERE id = ? AND user_id = ?
                """,
                (
                    subject,
                    title,
                    content,
                    date.today().isoformat(),
                    note_id,
                    session["user_id"],
                ),
            )
            db.commit()
            flash("Note updated.", "success")
            return redirect(url_for("view_note", note_id=note_id))

    return render_template("note_edit.html", note=note)


@app.route("/notes/<int:note_id>/delete", methods=["POST"])
@login_required
def delete_note(note_id):
    db = get_db()
    db.execute(
        "DELETE FROM notes WHERE id = ? AND user_id = ?",
        (note_id, session["user_id"]),
    )
    db.commit()
    flash("Note deleted.", "success")
    return redirect(url_for("notes"))


@app.route("/timetable", methods=["GET", "POST"])
@login_required
def timetable():
    db = get_db()
    uid = session["user_id"]

    if request.method == "POST":
        day = request.form.get("day", "").strip()
        subject = request.form.get("subject", "").strip()
        time_slot = request.form.get("time", "").strip()
        if day not in DAYS or not subject or not time_slot:
            flash("Please provide a valid day, subject and time.", "error")
        else:
            db.execute(
                "INSERT INTO timetable (user_id, day, subject, time) VALUES (?, ?, ?, ?)",
                (uid, day, subject, time_slot),
            )
            db.commit()
            flash("Class added to timetable.", "success")
            return redirect(url_for("timetable"))

    rows = db.execute(
        "SELECT * FROM timetable WHERE user_id = ? ORDER BY day, time",
        (uid,),
    ).fetchall()

    schedule = {day: [] for day in DAYS}
    for row in rows:
        schedule[row["day"]].append(row)

    current_classes = schedule.get(today_name(), [])

    return render_template(
        "timetable.html",
        schedule=schedule,
        current_classes=current_classes,
    )


@app.route("/timetable/<int:entry_id>/delete", methods=["POST"])
@login_required
def delete_timetable(entry_id):
    db = get_db()
    db.execute(
        "DELETE FROM timetable WHERE id = ? AND user_id = ?",
        (entry_id, session["user_id"]),
    )
    db.commit()
    flash("Timetable entry removed.", "success")
    return redirect(url_for("timetable"))


@app.route("/tasks", methods=["GET", "POST"])
@login_required
def tasks():
    db = get_db()
    uid = session["user_id"]

    if request.method == "POST":
        task = request.form.get("task", "").strip()
        deadline = request.form.get("deadline", "").strip()
        if not task or not deadline:
            flash("Please enter task and deadline.", "error")
        else:
            db.execute(
                "INSERT INTO tasks (user_id, task, deadline, status) VALUES (?, ?, ?, 'Pending')",
                (uid, task, deadline),
            )
            db.commit()
            flash("Task added.", "success")
            return redirect(url_for("tasks"))

    status = request.args.get("status", "all")
    query = "SELECT * FROM tasks WHERE user_id = ?"
    params = [uid]
    if status in ("Pending", "Completed"):
        query += " AND status = ?"
        params.append(status)
    query += " ORDER BY CASE status WHEN 'Pending' THEN 0 ELSE 1 END, deadline"

    tasks_list = db.execute(query, params).fetchall()
    return render_template("tasks.html", tasks=tasks_list, status=status)


@app.route("/tasks/<int:task_id>/toggle", methods=["POST"])
@login_required
def toggle_task(task_id):
    db = get_db()
    task = db.execute(
        "SELECT * FROM tasks WHERE id = ? AND user_id = ?",
        (task_id, session["user_id"]),
    ).fetchone()
    if not task:
        flash("Task not found.", "error")
        return redirect(url_for("tasks"))

    new_status = "Completed" if task["status"] == "Pending" else "Pending"
    db.execute(
        "UPDATE tasks SET status = ? WHERE id = ? AND user_id = ?",
        (new_status, task_id, session["user_id"]),
    )
    db.commit()
    flash(f"Task marked as {new_status}.", "success")
    return redirect(url_for("tasks"))


@app.route("/tasks/<int:task_id>/delete", methods=["POST"])
@login_required
def delete_task(task_id):
    db = get_db()
    db.execute(
        "DELETE FROM tasks WHERE id = ? AND user_id = ?",
        (task_id, session["user_id"]),
    )
    db.commit()
    flash("Task deleted.", "success")
    return redirect(url_for("tasks"))


@app.route("/expenses", methods=["GET", "POST"])
@login_required
def expenses():
    db = get_db()
    uid = session["user_id"]
    month = month_prefix()

    if request.method == "POST":
        item = request.form.get("item", "").strip()
        amount = request.form.get("amount", "").strip()
        expense_date = request.form.get("date", "").strip() or date.today().isoformat()
        category = request.form.get("category", "").strip() or "Other"

        try:
            amount_val = float(amount)
        except ValueError:
            amount_val = -1

        if not item or amount_val < 0:
            flash("Please enter a valid item and amount.", "error")
        else:
            db.execute(
                """
                INSERT INTO expenses (user_id, item, amount, date, category)
                VALUES (?, ?, ?, ?, ?)
                """,
                (uid, item, amount_val, expense_date, category),
            )
            db.commit()
            flash("Expense recorded.", "success")
            return redirect(url_for("expenses"))

    expenses_list = db.execute(
        "SELECT * FROM expenses WHERE user_id = ? ORDER BY date DESC, id DESC",
        (uid,),
    ).fetchall()

    month_total = db.execute(
        "SELECT COALESCE(SUM(amount), 0) AS total FROM expenses WHERE user_id = ? AND date LIKE ?",
        (uid, f"{month}%"),
    ).fetchone()["total"]

    by_category = db.execute(
        """
        SELECT category, COALESCE(SUM(amount), 0) AS total
        FROM expenses
        WHERE user_id = ? AND date LIKE ?
        GROUP BY category
        ORDER BY total DESC
        """,
        (uid, f"{month}%"),
    ).fetchall()

    return render_template(
        "expenses.html",
        expenses=expenses_list,
        month_total=month_total,
        by_category=by_category,
        month_label=date.today().strftime("%B %Y"),
    )


@app.route("/expenses/<int:expense_id>/delete", methods=["POST"])
@login_required
def delete_expense(expense_id):
    db = get_db()
    db.execute(
        "DELETE FROM expenses WHERE id = ? AND user_id = ?",
        (expense_id, session["user_id"]),
    )
    db.commit()
    flash("Expense deleted.", "success")
    return redirect(url_for("expenses"))


@app.route("/attendance", methods=["GET", "POST"])
@login_required
def attendance():
    db = get_db()
    uid = session["user_id"]

    if request.method == "POST":
        action = request.form.get("action", "add")
        subject = request.form.get("subject", "").strip()

        if action == "add":
            if not subject:
                flash("Please enter a subject name.", "error")
            else:
                existing = db.execute(
                    "SELECT id FROM attendance WHERE user_id = ? AND subject = ?",
                    (uid, subject),
                ).fetchone()
                if existing:
                    flash("Subject already exists in attendance tracker.", "error")
                else:
                    db.execute(
                        "INSERT INTO attendance (user_id, subject, present, total) VALUES (?, ?, 0, 0)",
                        (uid, subject),
                    )
                    db.commit()
                    flash("Subject added.", "success")
            return redirect(url_for("attendance"))

        record_id = request.form.get("record_id", type=int)
        record = db.execute(
            "SELECT * FROM attendance WHERE id = ? AND user_id = ?",
            (record_id, uid),
        ).fetchone()
        if not record:
            flash("Attendance record not found.", "error")
            return redirect(url_for("attendance"))

        if action == "present":
            db.execute(
                "UPDATE attendance SET present = present + 1, total = total + 1 WHERE id = ? AND user_id = ?",
                (record_id, uid),
            )
            db.commit()
            flash(f"Marked present for {record['subject']}.", "success")
        elif action == "absent":
            db.execute(
                "UPDATE attendance SET total = total + 1 WHERE id = ? AND user_id = ?",
                (record_id, uid),
            )
            db.commit()
            flash(f"Marked absent for {record['subject']}.", "success")
        elif action == "reset":
            db.execute(
                "UPDATE attendance SET present = 0, total = 0 WHERE id = ? AND user_id = ?",
                (record_id, uid),
            )
            db.commit()
            flash(f"Reset attendance for {record['subject']}.", "success")

        return redirect(url_for("attendance"))

    rows = db.execute(
        "SELECT * FROM attendance WHERE user_id = ? ORDER BY subject",
        (uid,),
    ).fetchall()

    records = []
    present_sum = 0
    total_sum = 0
    for row in rows:
        percent = round((row["present"] / row["total"]) * 100, 1) if row["total"] else 0
        records.append({**dict(row), "percent": percent, "low": percent < 75 and row["total"] > 0})
        present_sum += row["present"]
        total_sum += row["total"]

    overall = round((present_sum / total_sum) * 100, 1) if total_sum else None

    return render_template(
        "attendance.html",
        records=records,
        overall=overall,
    )


@app.route("/attendance/<int:record_id>/delete", methods=["POST"])
@login_required
def delete_attendance(record_id):
    db = get_db()
    db.execute(
        "DELETE FROM attendance WHERE id = ? AND user_id = ?",
        (record_id, session["user_id"]),
    )
    db.commit()
    flash("Subject removed from attendance tracker.", "success")
    return redirect(url_for("attendance"))


if __name__ == "__main__":
    init_db()
    app.run(debug=True, host="127.0.0.1", port=5000)
