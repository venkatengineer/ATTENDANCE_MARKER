from flask import Flask, render_template, request, jsonify, send_file
import sqlite3
from datetime import date
import csv
import io

app = Flask(__name__)
DB_NAME = "attendance.db"


# ---------- DATABASE SETUP ----------
def init_db():
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS members (
            regno TEXT PRIMARY KEY,
            name TEXT,
            designation TEXT,
            department TEXT,
            year TEXT
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            regno TEXT,
            date TEXT,
            present INTEGER DEFAULT 1,
            FOREIGN KEY(regno) REFERENCES members(regno)
        )
    """)
    conn.commit()
    conn.close()


# ---------- REMOVE DUPLICATES ----------
def remove_duplicates():
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("""
        DELETE FROM attendance
        WHERE id NOT IN (
            SELECT MIN(id)
            FROM attendance
            GROUP BY regno, date
        )
    """)
    conn.commit()
    conn.close()


# ---------- ROUTES ----------
@app.route('/')
def home():
    return render_template('index.html')


@app.route('/mark_attendance', methods=['POST'])
def mark_attendance():
    try:
        data = request.json
        print("Received JSON:", data)

        regno = data.get('regno') or data.get('register_no')
        name = data.get('name')
        designation = data.get('designation')
        dept = data.get('department')
        year = data.get('year')

        if not regno or not name:
            return jsonify({"message": "Invalid QR Data"}), 400

        conn = sqlite3.connect(DB_NAME)
        cur = conn.cursor()

        cur.execute("""
            INSERT OR IGNORE INTO members (regno, name, designation, department, year)
            VALUES (?, ?, ?, ?, ?)
        """, (regno, name, designation, dept, year))

        today = str(date.today())

        cur.execute("SELECT * FROM attendance WHERE regno = ? AND date = ?", (regno, today))
        already = cur.fetchone()

        if already:
            msg = f"{name} has already marked attendance for {today}!"
        else:
            cur.execute("INSERT INTO attendance (regno, date, present) VALUES (?, ?, 1)", (regno, today))
            msg = f"Attendance marked for {name} on {today}."

        conn.commit()
        conn.close()
        return jsonify({"message": msg})

    except Exception as e:
        print("🔥 Error while marking attendance:", e)
        return jsonify({"message": "Server error occurred"}), 500


@app.route('/export_attendance_by_date', methods=['GET'])
def export_attendance_by_date():
    """Exports attendance for a specific date."""
    target_date = request.args.get('date')  # Get ?date=YYYY-MM-DD from query

    if not target_date:
        return jsonify({"message": "Please provide a date (YYYY-MM-DD)"}), 400

    remove_duplicates()

    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("""
        SELECT members.regno, members.name, members.designation, members.department, members.year, attendance.date
        FROM attendance
        JOIN members ON attendance.regno = members.regno
        WHERE attendance.date = ?
        ORDER BY members.name ASC
    """, (target_date,))
    rows = cur.fetchall()
    conn.close()

    if not rows:
        return jsonify({"message": f"No attendance records found for {target_date}"}), 404

    # Create CSV
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Reg No", "Name", "Designation", "Department", "Year", "Date"])
    writer.writerows(rows)
    output.seek(0)

    return send_file(
        io.BytesIO(output.getvalue().encode()),
        mimetype="text/csv",
        as_attachment=True,
        download_name=f"attendance_{target_date}.csv"
    )


if __name__ == '__main__':
    init_db()
    app.run(debug=True)
