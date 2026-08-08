from flask import Flask, render_template, request, redirect, session, send_file, g, url_for
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
import pandas as pd
from io import BytesIO
import secrets
import time
import logging
from datetime import date, datetime
import socket
import os

app = Flask(__name__)
app.secret_key = 'secretkey'
DATABASE = 'material_issues.db'
reset_tokens = {}

logging.basicConfig(
    filename='system.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(e=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()

@app.route('/')
def home():
    if 'user' not in session:
        return redirect('/login')
    return render_template('home.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        full_name = request.form['fullname']
        username = request.form['username']
        employee_id = request.form['employee_id']
        department = request.form['department']
        password = generate_password_hash(request.form['password'])

        db = get_db()
        try:
            db.execute(
                "INSERT INTO users (fullname, username, employee_id, department, password, role) VALUES (?, ?, ?, ?, ?, 'user')",
                (full_name, username, employee_id, department, password)
            )
            db.commit()
            return redirect('/login')
        except sqlite3.IntegrityError:
            return render_template('register.html', error="Username or Employee ID already exists")
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        identifier = request.form['username']
        password = request.form['password']
        db = get_db()

        user = db.execute(
            "SELECT * FROM users WHERE username=? OR employee_id=?", (identifier, identifier)
        ).fetchone()

        if user and check_password_hash(user['password'], password):
            session['user'] = user['username']
            session['role'] = user['role']
            session['fullname'] = user['fullname']
            session['department'] = user['department']  # ✅ CRITICAL LINE
            logging.info(f"User '{user['username']}' logged in successfully.")
            return redirect('/')
        return render_template('login.html', error="Invalid credentials")
    return render_template('login.html')

@app.route('/logout')
def logout():
    user = session.get('user')
    session.clear()
    if user:
        logging.info(f"User '{user}' logged out.")
    return redirect('/login')

@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        username = request.form['username']
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if user:
            token = secrets.token_urlsafe(16)
            reset_tokens[token] = (username, time.time())
            print(f"Reset link: http://127.0.0.1:5000/reset-password/{token}")
            return "Reset link sent to your email (simulated). <a href='/login'>Login</a>"
        return "Username not found. <a href='/forgot-password'>Try again</a>"
    return render_template('forgot_password.html')

@app.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    if token not in reset_tokens:
        return "Invalid or expired token."

    username, timestamp = reset_tokens[token]
    if time.time() - timestamp > 900:
        del reset_tokens[token]
        return "Reset link expired. Please try again."

    if request.method == 'POST':
        new_pass = generate_password_hash(request.form['password'])
        db = get_db()
        db.execute("UPDATE users SET password=? WHERE username=?", (new_pass, username))
        db.commit()
        del reset_tokens[token]
        logging.info(f"Password reset successful for user '{username}'")
        return "Password reset successful. <a href='/login'>Login</a>"

    return render_template('reset_password.html')

@app.route('/submit', methods=['GET', 'POST'])
def submit():
    if 'user' not in session:
        return redirect('/login')
    if request.method == 'POST':
        issue_date = request.form['issueDate']
        return_date = request.form['returnDate']

        if return_date and return_date < issue_date:
            return "Return date cannot be before issue date. <a href='/submit'>Go back</a>"

        required = ['issueDate', 'materialDesc', 'qty', 'unit', 'location', 'issuer']
        for field in required:
            if not request.form.get(field):
                return "All fields are required except remarks. <a href='/submit'>Go back</a>"

        data = (
            request.form['issueDate'],
            request.form['materialDesc'],
            request.form['qty'],
            request.form['unit'],
            session['fullname'],       # Receiver's name
            session['department'],     # Receiver's department — FIXED HERE
            request.form['location'],
            request.form['returnDate'],
            request.form['remarks'],
            session['user'],           # Receiver's username
            request.form['issuer']
        )

        db = get_db()
        db.execute('''
            INSERT INTO issues (
                issue_date, material_desc, qty, unit, name, dept,
                location, return_date, remarks, username, issuer
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', data)
        db.commit()
        logging.info(f"User '{session['user']}' submitted a record.")
        return render_template('submission_success.html')

    return render_template('index.html', today=date.today().isoformat())

@app.route('/view')
def view():
    if 'user' not in session:
        return redirect('/login')

    db = get_db()
    if session['role'] == 'admin':
        records = db.execute('''
            SELECT issues.*, users.employee_id
            FROM issues
            LEFT JOIN users ON issues.username = users.username
            ORDER BY issues.id DESC
        ''').fetchall()
    else:
        records = db.execute('''
            SELECT issues.*, users.employee_id
            FROM issues
            LEFT JOIN users ON issues.username = users.username
            WHERE issues.username = ? AND issues.deleted = 0
            ORDER BY issues.id DESC
        ''', (session['user'],)).fetchall()

    return render_template('view_records.html', records=records)

@app.route('/edit/<int:id>', methods=['GET', 'POST'])
def edit(id):
    if 'user' not in session:
        return redirect('/login')
    db = get_db()
    if session['role'] == 'admin':
        record = db.execute("SELECT * FROM issues WHERE id=?", (id,)).fetchone()
    else:
        record = db.execute("SELECT * FROM issues WHERE id=? AND username=?", (id, session['user'])).fetchone()
    if not record:
        return "Record not found or unauthorized."
    if request.method == 'POST':
        db.execute("UPDATE issues SET return_date=?, remarks=? WHERE id=?",
                   (request.form['returnDate'], request.form['remarks'], id))
        db.commit()
        logging.info(f"User '{session['user']}' updated record ID {id}.")
        return redirect('/view')
    return render_template('edit_form.html', record=record)

@app.route('/delete/<int:id>')
def delete(id):
    if 'user' not in session or session['role'] != 'admin':
        return redirect('/login')
    db = get_db()
    db.execute('UPDATE issues SET deleted = 1 WHERE id = ?', (id,))
    db.commit()
    return redirect('/view')

@app.route('/export')
def export():
    if 'user' not in session or session['role'] != 'admin':
        return redirect('/login')

    db = get_db()
    records = db.execute('''
        SELECT
            issues.id, issues.issue_date, issues.submission_time, issues.material_desc,
            issues.qty, issues.unit, users.employee_id, issues.name, issues.dept,
            issues.location, issues.return_date, issues.remarks, issues.issuer
        FROM issues
        LEFT JOIN users ON issues.username = users.username
        ORDER BY issues.id DESC
    ''').fetchall()

    df = pd.DataFrame(records, columns=[
        "ID", "Issue Date", "Issue Time", "Material", "Quantity", "Unit",
        "Employee ID", "Name", "Department", "Location",
        "Return Date", "Remarks", "Issuer"
    ])

    filename = f"material_records_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    filepath = os.path.join("exports", filename)
    os.makedirs("exports", exist_ok=True)
    df.to_excel(filepath, index=False)

    return send_file(filepath, as_attachment=True)

@app.route('/profile', methods=['GET', 'POST'])
def profile():
    if 'user' not in session:
        return redirect('/login')

    db = get_db()
    user = db.execute('SELECT * FROM users WHERE username = ?', (session['user'],)).fetchone()

    if request.method == 'POST':
        if request.form.get("action") == "change_password":
            current = request.form["current_password"]
            new = request.form["new_password"]
            if not check_password_hash(user["password"], current):
                return render_template("profile.html", user=user, error="Incorrect current password.")
            hashed = generate_password_hash(new)
            db.execute("UPDATE users SET password = ? WHERE username = ?", (hashed, session["user"]))
            db.commit()
            return render_template("profile.html", user=user, message="Password updated successfully.")
        else:
            new_dept = request.form["department"]
            db.execute("UPDATE users SET department = ? WHERE username = ?", (new_dept, session["user"]))
            db.commit()
            session["department"] = new_dept
            return redirect("/profile")

    return render_template("profile.html", user=user)

@app.route('/preview', methods=['POST'])
def preview():
    if 'user' not in session:
        return redirect('/login')

    form_data = request.form.to_dict()
    form_data['returnable'] = 'returnable' in form_data
    return render_template('preview.html', data=form_data)

@app.route('/submit_confirm', methods=['POST'])
def submit_confirm():
    if 'user' not in session:
        return redirect('/login')

    form_data = request.form.to_dict()
    returnable = form_data.get('returnable') == 'True'

    db = get_db()
    db.execute('''
        INSERT INTO issues (
            issue_date, material_desc, qty, unit,
            name, dept, location, return_date, remarks,
            username, issuer, submission_time
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        datetime.now().strftime('%Y-%m-%d'),
        form_data['materialDesc'],
        form_data['qty'],
        form_data['unit'],
        session['fullname'],
        session['department'],
        form_data['location'],
        form_data['returnDate'] if returnable else '',
        form_data.get('remarks'),
        session['user'],
        form_data['issuer'],
        datetime.now().strftime('%H:%M:%S')  # Auto submission timestamp
    ))
    db.commit()
    return render_template('submission_success.html')

if __name__ == '__main__':
    hostname = socket.gethostname()
    local_ip = socket.gethostbyname(hostname)
    print("\n✅ App is running:")
    print(" - Localhost:     http://127.0.0.1:5000")
    print(f" - LAN (for others on Wi-Fi): http://{local_ip}:5000")
    app.run(host='0.0.0.0', port=5000, debug=True)
