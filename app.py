
from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
from datetime import date, timedelta
import csv
import io
from flask import send_file

app = Flask(__name__)
app.secret_key = "library_secret_key"


def get_db_connection():
    conn = sqlite3.connect("library.db")
    conn.row_factory = sqlite3.Row
    return conn


def create_tables():
    conn = get_db_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            isbn TEXT,
            category TEXT,
            quantity INTEGER NOT NULL,
            available INTEGER NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            roll_number TEXT NOT NULL UNIQUE,
            email TEXT,
            phone TEXT,
            course TEXT,
            semester TEXT
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS issued_books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            book_id INTEGER NOT NULL,
            student_id INTEGER NOT NULL,
            issue_date TEXT NOT NULL,
            due_date TEXT NOT NULL,
            return_date TEXT,
            status TEXT NOT NULL DEFAULT 'Issued',
            FOREIGN KEY (book_id) REFERENCES books(id),
            FOREIGN KEY (student_id) REFERENCES students(id)
        )
    """)

    conn.commit()
    conn.close()


# DASHBOARD

@app.route("/")
def dashboard():
    return render_template("index.html")


# BOOK MANAGEMENT

@app.route("/books")
def books():
    search = request.args.get("search", "")

    conn = get_db_connection()
    book_list = conn.execute("""
        SELECT * FROM books
        WHERE title LIKE ? OR author LIKE ? OR isbn LIKE ?
        ORDER BY id DESC
    """, (f"%{search}%", f"%{search}%", f"%{search}%")).fetchall()
    conn.close()

    return render_template("books.html", books=book_list, search=search)


@app.route("/add-book", methods=["POST"])
def add_book():
    title = request.form["title"].strip()
    author = request.form["author"].strip()
    isbn = request.form["isbn"].strip()
    category = request.form["category"].strip()
    quantity = int(request.form["quantity"])

    if not title or not author or quantity < 0:
        flash("Please enter valid book details.", "danger")
        return redirect(url_for("books"))

    conn = get_db_connection()
    conn.execute("""
        INSERT INTO books (title, author, isbn, category, quantity, available)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (title, author, isbn, category, quantity, quantity))
    conn.commit()
    conn.close()

    flash("Book added successfully!", "success")
    return redirect(url_for("books"))


@app.route("/edit-book/<int:book_id>", methods=["POST"])
def edit_book(book_id):
    title = request.form["title"].strip()
    author = request.form["author"].strip()
    isbn = request.form["isbn"].strip()
    category = request.form["category"].strip()
    quantity = int(request.form["quantity"])

    if not title or not author or quantity < 0:
        flash("Please enter valid book details.", "danger")
        return redirect(url_for("books"))

    conn = get_db_connection()
    book = conn.execute(
        "SELECT * FROM books WHERE id = ?", (book_id,)
    ).fetchone()

    if book is None:
        conn.close()
        flash("Book not found.", "danger")
        return redirect(url_for("books"))

    issued = book["quantity"] - book["available"]

    if quantity < issued:
        conn.close()
        flash("Quantity cannot be less than books currently issued.", "danger")
        return redirect(url_for("books"))

    available = quantity - issued

    conn.execute("""
        UPDATE books
        SET title = ?, author = ?, isbn = ?, category = ?,
            quantity = ?, available = ?
        WHERE id = ?
    """, (title, author, isbn, category, quantity, available, book_id))

    conn.commit()
    conn.close()

    flash("Book updated successfully!", "success")
    return redirect(url_for("books"))


@app.route("/delete-book/<int:book_id>", methods=["POST"])
def delete_book(book_id):
    conn = get_db_connection()
    book = conn.execute(
        "SELECT * FROM books WHERE id = ?", (book_id,)
    ).fetchone()

    if book is None:
        flash("Book not found.", "danger")
    elif book["available"] != book["quantity"]:
        flash("Cannot delete a book that is currently issued.", "danger")
    else:
        conn.execute("DELETE FROM books WHERE id = ?", (book_id,))
        conn.commit()
        flash("Book deleted successfully!", "success")

    conn.close()
    return redirect(url_for("books"))


# STUDENT MANAGEMENT

@app.route("/students")
def students():
    search = request.args.get("search", "")

    conn = get_db_connection()
    student_list = conn.execute("""
        SELECT * FROM students
        WHERE name LIKE ? OR roll_number LIKE ?
        OR email LIKE ? OR course LIKE ?
        ORDER BY id DESC
    """, (
        f"%{search}%", f"%{search}%",
        f"%{search}%", f"%{search}%"
    )).fetchall()
    conn.close()

    return render_template("students.html", students=student_list, search=search)


@app.route("/add-student", methods=["POST"])
def add_student():
    name = request.form["name"].strip()
    roll_number = request.form["roll_number"].strip()
    email = request.form["email"].strip()
    phone = request.form["phone"].strip()
    course = request.form["course"].strip()
    semester = request.form["semester"].strip()

    if not name or not roll_number:
        flash("Name and roll number are required.", "danger")
        return redirect(url_for("students"))

    conn = get_db_connection()

    try:
        conn.execute("""
            INSERT INTO students
            (name, roll_number, email, phone, course, semester)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (name, roll_number, email, phone, course, semester))
        conn.commit()
        flash("Student added successfully!", "success")

    except sqlite3.IntegrityError:
        flash("This roll number is already registered.", "danger")

    finally:
        conn.close()

    return redirect(url_for("students"))


@app.route("/edit-student/<int:student_id>", methods=["POST"])
def edit_student(student_id):
    name = request.form["name"].strip()
    roll_number = request.form["roll_number"].strip()
    email = request.form["email"].strip()
    phone = request.form["phone"].strip()
    course = request.form["course"].strip()
    semester = request.form["semester"].strip()

    if not name or not roll_number:
        flash("Name and roll number are required.", "danger")
        return redirect(url_for("students"))

    conn = get_db_connection()

    try:
        conn.execute("""
            UPDATE students
            SET name = ?, roll_number = ?, email = ?,
                phone = ?, course = ?, semester = ?
            WHERE id = ?
        """, (name, roll_number, email, phone, course, semester, student_id))

        conn.commit()
        flash("Student updated successfully!", "success")

    except sqlite3.IntegrityError:
        flash("This roll number is already assigned to another student.", "danger")

    finally:
        conn.close()

    return redirect(url_for("students"))


@app.route("/delete-student/<int:student_id>", methods=["POST"])
def delete_student(student_id):
    conn = get_db_connection()

    active = conn.execute("""
        SELECT COUNT(*) AS total FROM issued_books
        WHERE student_id = ? AND status = 'Issued'
    """, (student_id,)).fetchone()["total"]

    if active:
        conn.close()
        flash("Cannot delete a student who has unreturned books.", "danger")
        return redirect(url_for("students"))

    conn.execute("DELETE FROM students WHERE id = ?", (student_id,))
    conn.commit()
    conn.close()

    flash("Student deleted successfully!", "success")
    return redirect(url_for("students"))


# ISSUE BOOKS

@app.route("/issue-books")
def issue_books():
    conn = get_db_connection()

    student_list = conn.execute(
        "SELECT * FROM students ORDER BY name"
    ).fetchall()

    book_list = conn.execute(
        "SELECT * FROM books WHERE available > 0 ORDER BY title"
    ).fetchall()

    issued_list = conn.execute("""
        SELECT issued_books.*, books.title,
               students.name, students.roll_number
        FROM issued_books
        JOIN books ON issued_books.book_id = books.id
        JOIN students ON issued_books.student_id = students.id
        ORDER BY issued_books.id DESC
    """).fetchall()

    conn.close()

    return render_template(
        "issue_books.html",
        students=student_list,
        books=book_list,
        issued_books=issued_list,
        today=date.today().isoformat(),
        default_due=(date.today() + timedelta(days=14)).isoformat()
    )


@app.route("/issue-book", methods=["POST"])
def issue_book():
    student_id = request.form.get("student_id")
    book_id = request.form.get("book_id")
    issue_date = request.form.get("issue_date")
    due_date = request.form.get("due_date")

    if not all([student_id, book_id, issue_date, due_date]):
        flash("Please complete all issue details.", "danger")
        return redirect(url_for("issue_books"))

    try:
        issue_day = date.fromisoformat(issue_date)
        due_day = date.fromisoformat(due_date)

        if due_day < issue_day:
            flash("Due date cannot be earlier than issue date.", "danger")
            return redirect(url_for("issue_books"))

    except ValueError:
        flash("Please enter valid dates.", "danger")
        return redirect(url_for("issue_books"))

    conn = get_db_connection()

    student = conn.execute(
        "SELECT id FROM students WHERE id = ?", (student_id,)
    ).fetchone()

    book = conn.execute(
        "SELECT * FROM books WHERE id = ?", (book_id,)
    ).fetchone()

    if student is None or book is None:
        flash("Invalid student or book selected.", "danger")

    elif book["available"] <= 0:
        flash("This book is currently unavailable.", "danger")

    else:
        conn.execute("""
            INSERT INTO issued_books
            (book_id, student_id, issue_date, due_date, status)
            VALUES (?, ?, ?, ?, 'Issued')
        """, (book_id, student_id, issue_date, due_date))

        conn.execute("""
            UPDATE books SET available = available - 1
            WHERE id = ?
        """, (book_id,))

        conn.commit()
        flash("Book issued successfully!", "success")

    conn.close()
    return redirect(url_for("issue_books"))


# RETURN BOOKS

@app.route("/return-books")
def return_books():
    search = request.args.get("search", "")

    conn = get_db_connection()

    active_books = conn.execute("""
        SELECT issued_books.*, books.title, books.author,
               students.name, students.roll_number
        FROM issued_books
        JOIN books ON issued_books.book_id = books.id
        JOIN students ON issued_books.student_id = students.id
        WHERE issued_books.status = 'Issued'
        AND (
            books.title LIKE ? OR students.name LIKE ?
            OR students.roll_number LIKE ?
        )
        ORDER BY issued_books.due_date ASC
    """, (f"%{search}%", f"%{search}%", f"%{search}%")).fetchall()

    conn.close()

    return render_template(
        "return_books.html",
        issued_books=active_books,
        search=search,
        today=date.today().isoformat()
    )


@app.route("/return-book/<int:issue_id>", methods=["POST"])
def return_book(issue_id):
    conn = get_db_connection()

    record = conn.execute("""
        SELECT * FROM issued_books
        WHERE id = ? AND status = 'Issued'
    """, (issue_id,)).fetchone()

    if record is None:
        flash("This book is already returned or the record does not exist.", "danger")
    else:
        today = date.today().isoformat()

        conn.execute("""
            UPDATE issued_books
            SET status = 'Returned', return_date = ?
            WHERE id = ?
        """, (today, issue_id))

        conn.execute("""
            UPDATE books
            SET available = available + 1
            WHERE id = ?
        """, (record["book_id"],))

        conn.commit()
        flash("Book returned successfully!", "success")

    conn.close()
    return redirect(url_for("return_books"))


# REPORTS


@app.route("/reports")
def reports():
    conn = get_db_connection()

    total_books = conn.execute(
        "SELECT COALESCE(SUM(quantity), 0) FROM books"
    ).fetchone()[0]

    available_books = conn.execute(
        "SELECT COALESCE(SUM(available), 0) FROM books"
    ).fetchone()[0]

    total_students = conn.execute(
        "SELECT COUNT(*) FROM students"
    ).fetchone()[0]

    total_issued = conn.execute(
        "SELECT COUNT(*) FROM issued_books WHERE status = 'Issued'"
    ).fetchone()[0]

    total_returned = conn.execute(
        "SELECT COUNT(*) FROM issued_books WHERE status = 'Returned'"
    ).fetchone()[0]

    overdue_books = conn.execute("""
        SELECT COUNT(*) FROM issued_books
        WHERE status = 'Issued' AND due_date < date('now', 'localtime')
    """).fetchone()[0]

    categories = conn.execute("""
        SELECT category,
               COUNT(*) AS book_titles,
               SUM(quantity) AS total_quantity
        FROM books
        GROUP BY category
        ORDER BY total_quantity DESC
    """).fetchall()

    recent_issues = conn.execute("""
        SELECT issued_books.*, books.title,
               students.name, students.roll_number
        FROM issued_books
        JOIN books ON issued_books.book_id = books.id
        JOIN students ON issued_books.student_id = students.id
        ORDER BY issued_books.id DESC
        LIMIT 10
    """).fetchall()

    conn.close()

    return render_template(
        "reports.html",
        total_books=total_books,
        available_books=available_books,
        total_students=total_students,
        total_issued=total_issued,
        total_returned=total_returned,
        overdue_books=overdue_books,
        categories=categories,
        recent_issues=recent_issues,
        today_date=date.today().isoformat()
    )


@app.route("/export-report/<report_type>")
def export_report(report_type):
    conn = get_db_connection()

    if report_type == "books":
        rows = conn.execute("""
            SELECT id, title, author, isbn, category, quantity, available
            FROM books ORDER BY id
        """).fetchall()
        headers = ["ID", "Title", "Author", "ISBN", "Category",
                   "Quantity", "Available"]

    elif report_type == "students":
        rows = conn.execute("""
            SELECT id, name, roll_number, email, phone, course, semester
            FROM students ORDER BY id
        """).fetchall()
        headers = ["ID", "Name", "Roll Number", "Email",
                   "Phone", "Course", "Semester"]

    elif report_type == "issued":
        rows = conn.execute("""
            SELECT issued_books.id, books.title, students.name,
                   students.roll_number, issued_books.issue_date,
                   issued_books.due_date, issued_books.return_date,
                   issued_books.status
            FROM issued_books
            JOIN books ON issued_books.book_id = books.id
            JOIN students ON issued_books.student_id = students.id
            ORDER BY issued_books.id
        """).fetchall()
        headers = ["Issue ID", "Book", "Student", "Roll Number",
                   "Issue Date", "Due Date", "Return Date", "Status"]

    else:
        conn.close()
        flash("Invalid report type.", "danger")
        return redirect(url_for("reports"))

    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(headers)

    for row in rows:
        writer.writerow(tuple(row))

    memory_file = io.BytesIO(output.getvalue().encode("utf-8-sig"))
    memory_file.seek(0)

    return send_file(
        memory_file,
        mimetype="text/csv",
        as_attachment=True,
        download_name=f"library_{report_type}_report.csv"
    )



if __name__ == "__main__":
    create_tables()
    app.run(debug=True)
