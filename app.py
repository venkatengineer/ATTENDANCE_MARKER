from flask import Flask, render_template, request, jsonify
import sqlite3
from datetime import date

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


# ---------- ROUTES ----------
@app.route('/')
def home():
    return render_template('index.html')


@app.route('/mark_attendance', methods=['POST'])
def mark_attendance():
    try:
        data = request.json
        print("Received JSON:", data)   # 👈 add this to check data received

        regno = data.get('regno')
        name = data.get('name')
        designation = data.get('designation')
        dept = data.get('department')
        year = data.get('year')

        if not regno or not name:
            return jsonify({"message": "Invalid QR Data"}), 400

        conn = sqlite3.connect(DB_NAME)
        cur = conn.cursor()

        # Add member if not exists
        cur.execute("""
            INSERT OR IGNORE INTO members (regno, name, designation, department, year)
            VALUES (?, ?, ?, ?, ?)
        """, (regno, name, designation, dept, year))

        today = str(date.today())

        # Check if already marked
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



@app.route('/check_attendance', methods=['GET'])
def check_attendance():
    """Return attendance grouped by date"""
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("""
        SELECT members.name, members.regno, attendance.date
        FROM attendance
        JOIN members ON attendance.regno = members.regno
        ORDER BY attendance.date DESC
    """)
    rows = cur.fetchall()
    conn.close()

    # Group by date
    attendance_data = {}
    for name, regno, day in rows:
        if day not in attendance_data:
            attendance_data[day] = []
        attendance_data[day].append({"name": name, "regno": regno})

    return jsonify(attendance_data)


if __name__ == '__main__':
    init_db()
    app.run(debug=True)
