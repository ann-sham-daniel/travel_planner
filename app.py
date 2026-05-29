from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import os
from functools import wraps
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'travel_planner_secret_key_2024'

DB_PATH = os.path.join(os.path.dirname(__file__), 'travel_planner.db')

# ─── DB Setup ──────────────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            user_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            name      TEXT    NOT NULL,
            email     TEXT    NOT NULL UNIQUE,
            password  TEXT    NOT NULL
        );
        CREATE TABLE IF NOT EXISTS trips (
            trip_id     INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL,
            trip_name   TEXT    NOT NULL,
            destination TEXT    NOT NULL,
            start_date  TEXT    NOT NULL,
            end_date    TEXT    NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );
        CREATE TABLE IF NOT EXISTS itinerary (
            itinerary_id INTEGER PRIMARY KEY AUTOINCREMENT,
            trip_id      INTEGER NOT NULL,
            day_no       INTEGER NOT NULL,
            place        TEXT    NOT NULL,
            description  TEXT,
            FOREIGN KEY (trip_id) REFERENCES trips(trip_id)
        );
        CREATE TABLE IF NOT EXISTS expenses (
            expense_id INTEGER PRIMARY KEY AUTOINCREMENT,
            trip_id    INTEGER NOT NULL,
            category   TEXT    NOT NULL,
            amount     REAL    NOT NULL,
            date       TEXT    NOT NULL,
            note       TEXT,
            FOREIGN KEY (trip_id) REFERENCES trips(trip_id)
        );
    ''')
    conn.commit()
    conn.close()

# ─── Auth Decorator ────────────────────────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to continue.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

def trip_belongs_to_user(trip_id):
    conn = get_db()
    trip = conn.execute('SELECT * FROM trips WHERE trip_id=? AND user_id=?',
                        (trip_id, session['user_id'])).fetchone()
    conn.close()
    return trip

# ─── Routes ────────────────────────────────────────────────────────────────────

@app.route('/')
def home():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('home.html')

# Auth

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name     = request.form['name'].strip()
        email    = request.form['email'].strip().lower()
        password = request.form['password']
        conn = get_db()
        existing = conn.execute('SELECT * FROM users WHERE email=?', (email,)).fetchone()
        if existing:
            conn.close()
            flash('Email already registered.', 'error')
            return render_template('auth.html', mode='register')
        hashed = generate_password_hash(password)
        conn.execute('INSERT INTO users (name, email, password) VALUES (?,?,?)',
                     (name, email, hashed))
        conn.commit()
        user = conn.execute('SELECT * FROM users WHERE email=?', (email,)).fetchone()
        conn.close()
        session['user_id'] = user['user_id']
        session['user_name'] = user['name']
        flash(f'Welcome, {name}! Your account has been created.', 'success')
        return redirect(url_for('dashboard'))
    return render_template('auth.html', mode='register')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email    = request.form['email'].strip().lower()
        password = request.form['password']
        conn = get_db()
        user = conn.execute('SELECT * FROM users WHERE email=?', (email,)).fetchone()
        conn.close()
        if user and check_password_hash(user['password'], password):
            session['user_id']   = user['user_id']
            session['user_name'] = user['name']
            flash(f'Welcome back, {user["name"]}!', 'success')
            return redirect(url_for('dashboard'))
        flash('Invalid email or password.', 'error')
    return render_template('auth.html', mode='login')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('home'))

# Dashboard

@app.route('/dashboard')
@login_required
def dashboard():
    conn = get_db()
    trips = conn.execute(
        'SELECT * FROM trips WHERE user_id=? ORDER BY start_date', (session['user_id'],)
    ).fetchall()
    # Trip stats per trip
    stats = {}
    for t in trips:
        total = conn.execute('SELECT COALESCE(SUM(amount),0) as total FROM expenses WHERE trip_id=?',
                             (t['trip_id'],)).fetchone()['total']
        items = conn.execute('SELECT COUNT(*) as cnt FROM itinerary WHERE trip_id=?',
                             (t['trip_id'],)).fetchone()['cnt']
        stats[t['trip_id']] = {'total_expense': total, 'itinerary_count': items}
    conn.close()
    today = datetime.today().strftime('%Y-%m-%d')
    return render_template('dashboard.html', trips=trips, stats=stats, today=today)

# Trips

@app.route('/trips/create', methods=['GET', 'POST'])
@login_required
def create_trip():
    if request.method == 'POST':
        name  = request.form['trip_name'].strip()
        dest  = request.form['destination'].strip()
        start = request.form['start_date']
        end   = request.form['end_date']
        conn  = get_db()
        conn.execute('INSERT INTO trips (user_id, trip_name, destination, start_date, end_date) VALUES (?,?,?,?,?)',
                     (session['user_id'], name, dest, start, end))
        conn.commit()
        conn.close()
        flash('Trip created successfully!', 'success')
        return redirect(url_for('dashboard'))
    return render_template('create_trip.html')

@app.route('/trips/<int:trip_id>')
@login_required
def trip_detail(trip_id):
    trip = trip_belongs_to_user(trip_id)
    if not trip:
        flash('Trip not found.', 'error')
        return redirect(url_for('dashboard'))
    conn = get_db()
    itinerary = conn.execute('SELECT * FROM itinerary WHERE trip_id=? ORDER BY day_no, itinerary_id',
                             (trip_id,)).fetchall()
    expenses  = conn.execute('SELECT * FROM expenses WHERE trip_id=? ORDER BY date',
                             (trip_id,)).fetchall()
    total_expense = conn.execute('SELECT COALESCE(SUM(amount),0) as total FROM expenses WHERE trip_id=?',
                                 (trip_id,)).fetchone()['total']
    # group expenses by category
    cat_totals = conn.execute(
        'SELECT category, SUM(amount) as subtotal FROM expenses WHERE trip_id=? GROUP BY category',
        (trip_id,)
    ).fetchall()
    conn.close()
    return render_template('trip_detail.html', trip=trip,
                           itinerary=itinerary, expenses=expenses,
                           total_expense=total_expense, cat_totals=cat_totals)

@app.route('/trips/<int:trip_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_trip(trip_id):
    trip = trip_belongs_to_user(trip_id)
    if not trip:
        flash('Trip not found.', 'error')
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        name  = request.form['trip_name'].strip()
        dest  = request.form['destination'].strip()
        start = request.form['start_date']
        end   = request.form['end_date']
        conn  = get_db()
        conn.execute('UPDATE trips SET trip_name=?, destination=?, start_date=?, end_date=? WHERE trip_id=?',
                     (name, dest, start, end, trip_id))
        conn.commit()
        conn.close()
        flash('Trip updated!', 'success')
        return redirect(url_for('trip_detail', trip_id=trip_id))
    return render_template('create_trip.html', trip=trip)

@app.route('/trips/<int:trip_id>/delete', methods=['POST'])
@login_required
def delete_trip(trip_id):
    if not trip_belongs_to_user(trip_id):
        flash('Trip not found.', 'error')
        return redirect(url_for('dashboard'))
    conn = get_db()
    conn.execute('DELETE FROM itinerary WHERE trip_id=?', (trip_id,))
    conn.execute('DELETE FROM expenses WHERE trip_id=?', (trip_id,))
    conn.execute('DELETE FROM trips WHERE trip_id=?', (trip_id,))
    conn.commit()
    conn.close()
    flash('Trip deleted.', 'info')
    return redirect(url_for('dashboard'))

# Itinerary

@app.route('/trips/<int:trip_id>/itinerary/add', methods=['POST'])
@login_required
def add_itinerary(trip_id):
    if not trip_belongs_to_user(trip_id):
        return jsonify({'error': 'Not found'}), 404
    day   = request.form.get('day_no', 1)
    place = request.form['place'].strip()
    desc  = request.form.get('description', '').strip()
    conn  = get_db()
    conn.execute('INSERT INTO itinerary (trip_id, day_no, place, description) VALUES (?,?,?,?)',
                 (trip_id, day, place, desc))
    conn.commit()
    conn.close()
    flash('Itinerary item added!', 'success')
    return redirect(url_for('trip_detail', trip_id=trip_id) + '#itinerary')

@app.route('/itinerary/<int:item_id>/delete', methods=['POST'])
@login_required
def delete_itinerary(item_id):
    conn  = get_db()
    item  = conn.execute('SELECT * FROM itinerary WHERE itinerary_id=?', (item_id,)).fetchone()
    if item and trip_belongs_to_user(item['trip_id']):
        trip_id = item['trip_id']
        conn.execute('DELETE FROM itinerary WHERE itinerary_id=?', (item_id,))
        conn.commit()
        flash('Itinerary item removed.', 'info')
    conn.close()
    return redirect(url_for('trip_detail', trip_id=trip_id) + '#itinerary')

# Expenses

@app.route('/trips/<int:trip_id>/expenses/add', methods=['POST'])
@login_required
def add_expense(trip_id):
    if not trip_belongs_to_user(trip_id):
        return jsonify({'error': 'Not found'}), 404
    category = request.form['category']
    amount   = float(request.form['amount'])
    date     = request.form['date']
    note     = request.form.get('note', '').strip()
    conn = get_db()
    conn.execute('INSERT INTO expenses (trip_id, category, amount, date, note) VALUES (?,?,?,?,?)',
                 (trip_id, category, amount, date, note))
    conn.commit()
    conn.close()
    flash('Expense added!', 'success')
    return redirect(url_for('trip_detail', trip_id=trip_id) + '#budget')

@app.route('/expenses/<int:expense_id>/delete', methods=['POST'])
@login_required
def delete_expense(expense_id):
    conn = get_db()
    exp  = conn.execute('SELECT * FROM expenses WHERE expense_id=?', (expense_id,)).fetchone()
    trip_id = None
    if exp and trip_belongs_to_user(exp['trip_id']):
        trip_id = exp['trip_id']
        conn.execute('DELETE FROM expenses WHERE expense_id=?', (expense_id,))
        conn.commit()
        flash('Expense removed.', 'info')
    conn.close()
    return redirect(url_for('trip_detail', trip_id=trip_id) + '#budget')

if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
