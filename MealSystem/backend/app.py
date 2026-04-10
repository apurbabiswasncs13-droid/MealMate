import os
import sqlite3
import secrets
from datetime import datetime, date
from functools import wraps
from flask import Flask, jsonify, request, render_template, session, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DB_DIR = os.path.join(BASE_DIR, 'database')
DB_PATH = os.path.join(DB_DIR, 'mealmate.db')

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, 'frontend', 'templates'),
    static_folder=os.path.join(BASE_DIR, 'frontend', 'static'),
)

# Session configuration
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'your-secret-key-change-in-production')
app.config['SESSION_COOKIE_SECURE'] = False  # Set to True in production with HTTPS
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = 2592000  # 30 days

MEAL_KEYS = ['breakfast', 'lunch', 'dinner']


def get_db_connection():
    if not os.path.exists(DB_DIR):
        os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON;')
    return conn


def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Create users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            mess_id INTEGER,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL,
            FOREIGN KEY(mess_id) REFERENCES mess(id) ON DELETE CASCADE
        )
    ''')
    
    # Create mess table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS mess (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            join_code TEXT UNIQUE NOT NULL,
            admin_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(admin_id) REFERENCES users(id) ON DELETE CASCADE
        )
    ''')
    
    # Create members table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mess_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            join_date TEXT NOT NULL,
            FOREIGN KEY(mess_id) REFERENCES mess(id) ON DELETE CASCADE
        )
    ''')
    
    # Create deposits table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS deposits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mess_id INTEGER NOT NULL,
            member_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            date TEXT NOT NULL,
            FOREIGN KEY(mess_id) REFERENCES mess(id) ON DELETE CASCADE,
            FOREIGN KEY(member_id) REFERENCES members(id) ON DELETE CASCADE
        )
    ''')
    
    # Create meals table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS meals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mess_id INTEGER NOT NULL,
            member_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            breakfast REAL NOT NULL DEFAULT 0,
            lunch REAL NOT NULL DEFAULT 0,
            dinner REAL NOT NULL DEFAULT 0,
            meal_units REAL NOT NULL DEFAULT 0,
            UNIQUE(mess_id, member_id, date),
            FOREIGN KEY(mess_id) REFERENCES mess(id) ON DELETE CASCADE,
            FOREIGN KEY(member_id) REFERENCES members(id) ON DELETE CASCADE
        )
    ''')
    
    # Create expenses table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mess_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            date TEXT NOT NULL,
            notes TEXT,
            FOREIGN KEY(mess_id) REFERENCES mess(id) ON DELETE CASCADE
        )
    ''')
    
    # Create groceries table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS groceries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mess_id INTEGER NOT NULL,
            item_name TEXT NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 1,
            price REAL NOT NULL DEFAULT 0,
            purchased INTEGER NOT NULL DEFAULT 0,
            added_on TEXT NOT NULL,
            FOREIGN KEY(mess_id) REFERENCES mess(id) ON DELETE CASCADE
        )
    ''')
    
    migrate_legacy_schema(cursor)

    # Create indexes after legacy tables have any missing mess_id columns.
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_users_mess_id ON users(mess_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_mess_admin_id ON mess(admin_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_members_mess_id ON members(mess_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_deposits_mess_id ON deposits(mess_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_meals_mess_id ON meals(mess_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_expenses_mess_id ON expenses(mess_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_groceries_mess_id ON groceries(mess_id)')

    conn.commit()
    conn.close()


def table_exists(cursor, table_name):
    row = cursor.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table_name,),
    ).fetchone()
    return row is not None


def column_exists(cursor, table_name, column_name):
    columns = cursor.execute(f'PRAGMA table_info({table_name})').fetchall()
    return any(column['name'] == column_name for column in columns)


def migrate_legacy_schema(cursor):
    if table_exists(cursor, 'members') and not column_exists(cursor, 'members', 'mess_id'):
        cursor.execute('ALTER TABLE members ADD COLUMN mess_id INTEGER')

    if table_exists(cursor, 'deposits') and not column_exists(cursor, 'deposits', 'mess_id'):
        cursor.execute('ALTER TABLE deposits ADD COLUMN mess_id INTEGER')

    if table_exists(cursor, 'meals') and not column_exists(cursor, 'meals', 'mess_id'):
        cursor.execute('ALTER TABLE meals ADD COLUMN mess_id INTEGER')

    if table_exists(cursor, 'expenses') and not column_exists(cursor, 'expenses', 'mess_id'):
        cursor.execute('ALTER TABLE expenses ADD COLUMN mess_id INTEGER')

    if table_exists(cursor, 'groceries') and not column_exists(cursor, 'groceries', 'mess_id'):
        cursor.execute('ALTER TABLE groceries ADD COLUMN mess_id INTEGER')


def row_to_dict(row):
    if row is None:
        return None
    return {key: row[key] for key in row.keys()}


def generate_join_code(length=8):
    """Generate a unique join code for mess"""
    return secrets.token_hex(length // 2).upper()


# ===== DECORATORS FOR ROLE-BASED ACCESS CONTROL =====

def login_required(f):
    """Decorator to check if user is logged in"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Not logged in'}), 401
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    """Decorator to check if user is admin"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Not logged in'}), 401
        if not session.get('mess_id') or session.get('status') != 'approved':
            return jsonify({'error': 'Approved mess membership required'}), 403
        if session.get('role') != 'admin':
            return jsonify({'error': 'Admin access required'}), 403
        return f(*args, **kwargs)
    return decorated_function


def mess_required(f):
    """Decorator to check if user has a mess assigned and approved"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Not logged in'}), 401
        if not session.get('mess_id'):
            return jsonify({'error': 'No mess assigned'}), 400
        if session.get('status') != 'approved':
            return jsonify({'error': 'Waiting for admin approval'}), 403
        return f(*args, **kwargs)
    return decorated_function


def get_current_user():
    """Get current user from session"""
    if 'user_id' not in session:
        return None
    conn = get_db_connection()
    cursor = conn.cursor()
    user = cursor.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],)).fetchone()
    conn.close()
    return row_to_dict(user) if user else None


def get_json_payload():
    return request.get_json(silent=True) or {}


# ===== AUTHENTICATION ROUTES =====

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'GET':
        return render_template('register.html')

    payload = get_json_payload()
    username = payload.get('username', '').strip()
    password = payload.get('password', '').strip()
    
    if not username or not password:
        return jsonify({'error': 'Username and password required'}), 400
    
    if len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if username exists
    existing = cursor.execute('SELECT id FROM users WHERE username = ?', (username,)).fetchone()
    if existing:
        conn.close()
        return jsonify({'error': 'Username already exists'}), 409
    
    # Create new user with role='user' and status='pending'
    hashed_password = generate_password_hash(password)
    created_at = datetime.now().isoformat()
    
    cursor.execute(
        'INSERT INTO users (username, password, role, status, created_at) VALUES (?, ?, ?, ?, ?)',
        (username, hashed_password, 'user', 'pending', created_at)
    )
    conn.commit()
    user_id = cursor.lastrowid
    conn.close()

    session['user_id'] = user_id
    session['username'] = username
    session['role'] = 'user'
    session['mess_id'] = None
    session['status'] = 'pending'
    session.permanent = True

    return jsonify({
        'message': 'Registration successful',
        'user_id': user_id,
        'role': 'user',
        'mess_id': None,
        'status': 'pending'
    }), 201


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        return render_template('login.html')

    payload = get_json_payload()
    username = payload.get('username', '').strip()
    password = payload.get('password', '').strip()
    
    if not username or not password:
        return jsonify({'error': 'Username and password required'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    user = cursor.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
    conn.close()
    
    if not user or not check_password_hash(user['password'], password):
        return jsonify({'error': 'Invalid username or password'}), 401
    
    # Store in session
    session['user_id'] = user['id']
    session['username'] = user['username']
    session['role'] = user['role']
    session['mess_id'] = user['mess_id']
    session['status'] = user['status']
    session.permanent = True
    
    return jsonify({
        'message': 'Login successful',
        'user_id': user['id'],
        'role': user['role'],
        'mess_id': user['mess_id'],
        'status': user['status']
    }), 200


@app.route('/logout')
def logout():
    session.clear()
    return jsonify({'message': 'Logged out'}), 200


@app.route('/user/profile')
@login_required
def user_profile():
    user = get_current_user()
    return jsonify(user), 200


# ===== MESS MANAGEMENT ROUTES =====

@app.route('/api/mess/create', methods=['POST'])
@login_required
def create_mess():
    """User creates a new mess and becomes admin"""
    user_id = session['user_id']
    payload = get_json_payload()
    mess_name = payload.get('mess_name', '').strip()
    
    if not mess_name:
        return jsonify({'error': 'Mess name required'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if user already has a mess
    existing_user = cursor.execute('SELECT mess_id FROM users WHERE id = ?', (user_id,)).fetchone()
    if existing_user['mess_id']:
        conn.close()
        return jsonify({'error': 'User already has a mess'}), 400
    
    # Generate unique join code
    join_code = generate_join_code()
    while cursor.execute('SELECT id FROM mess WHERE join_code = ?', (join_code,)).fetchone():
        join_code = generate_join_code()
    
    # Create mess
    created_at = datetime.now().isoformat()
    cursor.execute(
        'INSERT INTO mess (name, join_code, admin_id, created_at) VALUES (?, ?, ?, ?)',
        (mess_name, join_code, user_id, created_at)
    )
    conn.commit()
    mess_id = cursor.lastrowid
    
    # Update user: set mess_id, role to admin, status to approved
    cursor.execute(
        'UPDATE users SET mess_id = ?, role = ?, status = ? WHERE id = ?',
        (mess_id, 'admin', 'approved', user_id)
    )
    conn.commit()
    conn.close()
    
    # Update session
    session['mess_id'] = mess_id
    session['role'] = 'admin'
    session['status'] = 'approved'
    
    return jsonify({
        'message': 'Mess created successfully',
        'mess_id': mess_id,
        'mess_name': mess_name,
        'join_code': join_code
    }), 201


@app.route('/api/mess/join', methods=['POST'])
@login_required
def join_mess():
    """User joins an existing mess with join code"""
    user_id = session['user_id']
    payload = get_json_payload()
    join_code = payload.get('join_code', '').strip().upper()
    
    if not join_code:
        return jsonify({'error': 'Join code required'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Check if user already has a mess
    existing_user = cursor.execute('SELECT mess_id FROM users WHERE id = ?', (user_id,)).fetchone()
    if existing_user['mess_id']:
        conn.close()
        return jsonify({'error': 'User already has a mess'}), 400
    
    # Find mess by join code
    mess = cursor.execute('SELECT * FROM mess WHERE join_code = ?', (join_code,)).fetchone()
    if not mess:
        conn.close()
        return jsonify({'error': 'Invalid join code'}), 404
    
    # Update user: set mess_id, keep role as user, status as pending
    cursor.execute(
        'UPDATE users SET mess_id = ?, status = ? WHERE id = ?',
        (mess['id'], 'pending', user_id)
    )
    conn.commit()
    conn.close()
    
    # Update session
    session['mess_id'] = mess['id']
    session['status'] = 'pending'
    
    return jsonify({
        'message': 'Joined mess successfully. Waiting for admin approval.',
        'mess_id': mess['id'],
        'mess_name': mess['name'],
        'status': 'pending'
    }), 200


@app.route('/api/mess/info')
@login_required
def mess_info():
    """Get current mess information"""
    mess_id = session.get('mess_id')
    if not mess_id:
        return jsonify({'error': 'No mess assigned'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    mess = cursor.execute('SELECT * FROM mess WHERE id = ?', (mess_id,)).fetchone()
    conn.close()
    
    if not mess:
        return jsonify({'error': 'Mess not found'}), 404
    
    return jsonify(row_to_dict(mess)), 200


# ===== ADMIN APPROVAL SYSTEM =====

@app.route('/api/admin/pending-users')
@admin_required
def get_pending_users():
    """Get list of pending users for admin approval"""
    mess_id = session.get('mess_id')
    
    conn = get_db_connection()
    cursor = conn.cursor()
    users = cursor.execute(
        'SELECT id, username, status, created_at FROM users WHERE mess_id = ? AND status = ?',
        (mess_id, 'pending')
    ).fetchall()
    conn.close()
    
    return jsonify([row_to_dict(user) for user in users]), 200


@app.route('/api/admin/approve-user/<int:user_id>', methods=['POST'])
@admin_required
def approve_user(user_id):
    """Admin approves a pending user"""
    mess_id = session.get('mess_id')
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Verify user belongs to this mess
    user = cursor.execute(
        'SELECT id, mess_id FROM users WHERE id = ? AND mess_id = ?',
        (user_id, mess_id)
    ).fetchone()
    
    if not user:
        conn.close()
        return jsonify({'error': 'User not found'}), 404
    
    # Update status to approved
    cursor.execute('UPDATE users SET status = ? WHERE id = ?', ('approved', user_id))
    conn.commit()
    conn.close()
    
    return jsonify({'message': 'User approved successfully'}), 200


@app.route('/api/admin/reject-user/<int:user_id>', methods=['POST'])
@admin_required
def reject_user(user_id):
    """Admin rejects a pending user"""
    mess_id = session.get('mess_id')
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Verify user belongs to this mess
    user = cursor.execute(
        'SELECT id, mess_id FROM users WHERE id = ? AND mess_id = ?',
        (user_id, mess_id)
    ).fetchone()
    
    if not user:
        conn.close()
        return jsonify({'error': 'User not found'}), 404
    
    # Update status to rejected
    cursor.execute('UPDATE users SET status = ? WHERE id = ?', ('rejected', user_id))
    conn.commit()
    conn.close()
    
    return jsonify({'message': 'User rejected successfully'}), 200


# ===== MEMBERS MANAGEMENT (WITH MESS_ID FILTERING) =====

@app.route('/api/members', methods=['GET', 'POST'])
@mess_required
def members():
    conn = get_db_connection()
    cursor = conn.cursor()
    mess_id = session.get('mess_id')
    
    if request.method == 'POST':
        if session.get('role') != 'admin':
            conn.close()
            return jsonify({'error': 'Only admin can add members'}), 403
        
        payload = get_json_payload()
        name = payload.get('name', '').strip()
        join_date = payload.get('join_date', datetime.today().strftime('%Y-%m-%d'))
        
        if not name:
            conn.close()
            return jsonify({'error': 'Member name required'}), 400
        
        cursor.execute(
            'INSERT INTO members (mess_id, name, join_date) VALUES (?, ?, ?)',
            (mess_id, name, join_date)
        )
        conn.commit()
        member_id = cursor.lastrowid
        conn.close()
        return jsonify({'id': member_id, 'mess_id': mess_id, 'name': name, 'join_date': join_date}), 201
    
    # GET: Filter by mess_id
    rows = cursor.execute(
        'SELECT * FROM members WHERE mess_id = ? ORDER BY join_date, name',
        (mess_id,)
    ).fetchall()
    members = [row_to_dict(row) for row in rows]
    conn.close()
    return jsonify(members), 200


@app.route('/api/members/<int:member_id>', methods=['PUT', 'DELETE'])
@mess_required
def member_detail(member_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    mess_id = session.get('mess_id')
    
    # Verify member belongs to this mess
    member = cursor.execute(
        'SELECT id FROM members WHERE id = ? AND mess_id = ?',
        (member_id, mess_id)
    ).fetchone()
    
    if not member:
        conn.close()
        return jsonify({'error': 'Member not found'}), 404
    
    if request.method == 'PUT':
        if session.get('role') != 'admin':
            conn.close()
            return jsonify({'error': 'Only admin can edit members'}), 403
        
        payload = get_json_payload()
        name = payload.get('name', '').strip()
        join_date = payload.get('join_date')

        if not name or not join_date:
            conn.close()
            return jsonify({'error': 'Name and join date required'}), 400
        
        cursor.execute(
            'UPDATE members SET name = ?, join_date = ? WHERE id = ?',
            (name, join_date, member_id)
        )
        conn.commit()
        conn.close()
        return jsonify({'id': member_id, 'name': name, 'join_date': join_date}), 200
    
    # DELETE
    if session.get('role') != 'admin':
        conn.close()
        return jsonify({'error': 'Only admin can delete members'}), 403
    
    cursor.execute('DELETE FROM members WHERE id = ?', (member_id,))
    conn.commit()
    conn.close()
    return jsonify({'deleted': member_id}), 200


# ===== DEPOSITS MANAGEMENT =====

@app.route('/api/deposits', methods=['GET', 'POST'])
@mess_required
def deposits():
    conn = get_db_connection()
    cursor = conn.cursor()
    mess_id = session.get('mess_id')
    
    if request.method == 'POST':
        if session.get('role') != 'admin':
            conn.close()
            return jsonify({'error': 'Only admin can add deposits'}), 403
        
        payload = get_json_payload()
        member_id = payload.get('member_id')
        try:
            amount = float(payload.get('amount', 0))
        except (TypeError, ValueError):
            conn.close()
            return jsonify({'error': 'Valid amount required'}), 400
        date_str = payload.get('date', datetime.today().strftime('%Y-%m-%d'))
        
        if not member_id or amount <= 0:
            conn.close()
            return jsonify({'error': 'Valid member and amount required'}), 400
        
        # Verify member belongs to this mess
        member_check = cursor.execute(
            'SELECT id FROM members WHERE id = ? AND mess_id = ?',
            (member_id, mess_id)
        ).fetchone()
        
        if not member_check:
            conn.close()
            return jsonify({'error': 'Member not found'}), 404
        
        cursor.execute(
            'INSERT INTO deposits (mess_id, member_id, amount, date) VALUES (?, ?, ?, ?)',
            (mess_id, member_id, amount, date_str)
        )
        conn.commit()
        deposit_id = cursor.lastrowid
        conn.close()
        return jsonify({'id': deposit_id, 'member_id': member_id, 'amount': amount, 'date': date_str}), 201
    
    # GET: Filter by mess_id and month
    month = int(request.args.get('month', datetime.today().month))
    year = int(request.args.get('year', datetime.today().year))
    
    from calendar import monthrange
    day_count = monthrange(year, month)[1]
    start = f'{year:04d}-{month:02d}-01'
    end = f'{year:04d}-{month:02d}-{day_count:02d}'
    
    rows = cursor.execute(
        'SELECT d.*, m.name FROM deposits d JOIN members m ON d.member_id = m.id WHERE d.mess_id = ? AND d.date BETWEEN ? AND ? ORDER BY d.date DESC',
        (mess_id, start, end)
    ).fetchall()
    result = [row_to_dict(row) for row in rows]
    conn.close()
    return jsonify(result), 200


# ===== EXPENSES MANAGEMENT =====

@app.route('/api/expenses', methods=['GET', 'POST'])
@mess_required
def expenses():
    conn = get_db_connection()
    cursor = conn.cursor()
    mess_id = session.get('mess_id')
    
    if request.method == 'POST':
        if session.get('role') != 'admin':
            conn.close()
            return jsonify({'error': 'Only admin can add expenses'}), 403
        
        payload = get_json_payload()
        try:
            amount = float(payload.get('amount', 0))
        except (TypeError, ValueError):
            conn.close()
            return jsonify({'error': 'Valid amount required'}), 400
        category = payload.get('category', 'Others')
        date_str = payload.get('date', datetime.today().strftime('%Y-%m-%d'))
        notes = payload.get('notes', '')

        if amount <= 0:
            conn.close()
            return jsonify({'error': 'Amount must be greater than zero'}), 400
        
        cursor.execute(
            'INSERT INTO expenses (mess_id, amount, category, date, notes) VALUES (?, ?, ?, ?, ?)',
            (mess_id, amount, category, date_str, notes)
        )
        conn.commit()
        expense_id = cursor.lastrowid
        conn.close()
        return jsonify({'id': expense_id, 'amount': amount, 'category': category, 'date': date_str, 'notes': notes}), 201
    
    # GET: Filter by mess_id and month
    month = int(request.args.get('month', datetime.today().month))
    year = int(request.args.get('year', datetime.today().year))
    
    from calendar import monthrange
    day_count = monthrange(year, month)[1]
    start = f'{year:04d}-{month:02d}-01'
    end = f'{year:04d}-{month:02d}-{day_count:02d}'
    
    rows = cursor.execute(
        'SELECT * FROM expenses WHERE mess_id = ? AND date BETWEEN ? AND ? ORDER BY date DESC',
        (mess_id, start, end)
    ).fetchall()
    result = [row_to_dict(row) for row in rows]
    conn.close()
    return jsonify(result), 200


# ===== MEALS MANAGEMENT =====

@app.route('/api/meals', methods=['GET', 'POST'])
@mess_required
def meals():
    conn = get_db_connection()
    cursor = conn.cursor()
    mess_id = session.get('mess_id')
    
    if request.method == 'POST':
        if session.get('role') != 'admin':
            conn.close()
            return jsonify({'error': 'Only admin can add meals'}), 403
        
        payload = get_json_payload()
        member_id = payload.get('member_id')
        date_str = payload.get('date')
        try:
            breakfast = float(payload.get('breakfast') or 0)
            lunch = float(payload.get('lunch') or 0)
            dinner = float(payload.get('dinner') or 0)
        except (TypeError, ValueError):
            conn.close()
            return jsonify({'error': 'Meal values must be numeric'}), 400
        units = round(breakfast + lunch + dinner, 2)

        if not member_id or not date_str:
            conn.close()
            return jsonify({'error': 'Member and date required'}), 400
        
        # Verify member belongs to this mess
        member_check = cursor.execute(
            'SELECT id FROM members WHERE id = ? AND mess_id = ?',
            (member_id, mess_id)
        ).fetchone()
        
        if not member_check:
            conn.close()
            return jsonify({'error': 'Member not found'}), 404
        
        cursor.execute(
            'INSERT OR REPLACE INTO meals (mess_id, member_id, date, breakfast, lunch, dinner, meal_units) VALUES (?, ?, ?, ?, ?, ?, ?)',
            (mess_id, member_id, date_str, breakfast, lunch, dinner, units)
        )
        conn.commit()
        conn.close()
        return jsonify({'member_id': member_id, 'date': date_str, 'breakfast': breakfast, 'lunch': lunch, 'dinner': dinner, 'meal_units': units}), 201
    
    # GET: Filter by mess_id and month
    month = int(request.args.get('month', datetime.today().month))
    year = int(request.args.get('year', datetime.today().year))
    
    from calendar import monthrange
    day_count = monthrange(year, month)[1]
    start = f'{year:04d}-{month:02d}-01'
    end = f'{year:04d}-{month:02d}-{day_count:02d}'
    
    members = [row_to_dict(row) for row in cursor.execute(
        'SELECT * FROM members WHERE mess_id = ? ORDER BY name',
        (mess_id,)
    ).fetchall()]
    
    meal_rows = cursor.execute(
        'SELECT * FROM meals WHERE mess_id = ? AND date BETWEEN ? AND ? ORDER BY date, member_id',
        (mess_id, start, end)
    ).fetchall()
    meals_list = [row_to_dict(row) for row in meal_rows]
    
    conn.close()
    return jsonify({'month': month, 'year': year, 'days': day_count, 'members': members, 'meals': meals_list}), 200


# ===== GROCERIES MANAGEMENT =====

@app.route('/api/groceries', methods=['GET', 'POST'])
@mess_required
def groceries():
    conn = get_db_connection()
    cursor = conn.cursor()
    mess_id = session.get('mess_id')
    
    if request.method == 'POST':
        if session.get('role') != 'admin':
            conn.close()
            return jsonify({'error': 'Only admin can add groceries'}), 403
        
        payload = get_json_payload()
        item_name = payload.get('item_name', '').strip()
        try:
            quantity = int(payload.get('quantity', 1))
            price = float(payload.get('price', 0))
        except (TypeError, ValueError):
            conn.close()
            return jsonify({'error': 'Quantity and price must be valid numbers'}), 400
        purchased = 1 if payload.get('purchased') else 0
        added_on = payload.get('added_on', datetime.today().strftime('%Y-%m-%d'))

        if not item_name:
            conn.close()
            return jsonify({'error': 'Item name required'}), 400
        
        cursor.execute(
            'INSERT INTO groceries (mess_id, item_name, quantity, price, purchased, added_on) VALUES (?, ?, ?, ?, ?, ?)',
            (mess_id, item_name, quantity, price, purchased, added_on)
        )
        conn.commit()
        grocery_id = cursor.lastrowid
        conn.close()
        return jsonify({'id': grocery_id, 'item_name': item_name, 'quantity': quantity, 'price': price, 'purchased': bool(purchased), 'added_on': added_on}), 201
    
    # GET: Filter by mess_id
    rows = cursor.execute(
        'SELECT * FROM groceries WHERE mess_id = ? ORDER BY added_on DESC',
        (mess_id,)
    ).fetchall()
    result = [row_to_dict(row) for row in rows]
    conn.close()
    return jsonify(result), 200


@app.route('/api/groceries/<int:grocery_id>', methods=['PUT'])
@mess_required
def update_grocery(grocery_id):
    if session.get('role') != 'admin':
        return jsonify({'error': 'Only admin can update groceries'}), 403

    mess_id = session.get('mess_id')
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Verify grocery belongs to this mess
    grocery = cursor.execute(
        'SELECT id FROM groceries WHERE id = ? AND mess_id = ?',
        (grocery_id, mess_id)
    ).fetchone()
    
    if not grocery:
        conn.close()
        return jsonify({'error': 'Grocery not found'}), 404
    
    payload = get_json_payload()
    purchased = 1 if payload.get('purchased') else 0
    cursor.execute('UPDATE groceries SET purchased = ? WHERE id = ?', (purchased, grocery_id))
    conn.commit()
    
    row = cursor.execute('SELECT * FROM groceries WHERE id = ?', (grocery_id,)).fetchone()
    result = row_to_dict(row)
    conn.close()
    return jsonify(result), 200


# ===== REPORTS & BALANCE SHEET =====

@app.route('/api/report')
@mess_required
def report():
    mess_id = session.get('mess_id')
    month = int(request.args.get('month', datetime.today().month))
    year = int(request.args.get('year', datetime.today().year))
    summary = build_summary(mess_id, month, year)
    return jsonify(summary), 200


@app.route('/api/balance-sheet')
@mess_required
def balance_sheet():
    mess_id = session.get('mess_id')
    month = int(request.args.get('month', datetime.today().month))
    year = int(request.args.get('year', datetime.today().year))
    summary = build_summary(mess_id, month, year)
    rate = summary['meal_rate']
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    members = [row_to_dict(row) for row in cursor.execute(
        'SELECT * FROM members WHERE mess_id = ? ORDER BY name',
        (mess_id,)
    ).fetchall()]
    
    rows = cursor.execute(
        'SELECT member_id, SUM(amount) as total_deposit FROM deposits WHERE mess_id = ? AND date BETWEEN ? AND ? GROUP BY member_id',
        (mess_id, summary['month_start'], summary['month_end'])
    ).fetchall()
    deposits_by_member = {row['member_id']: row['total_deposit'] for row in rows}
    
    meal_rows = cursor.execute(
        'SELECT member_id, SUM(meal_units) as total_meals FROM meals WHERE mess_id = ? AND date BETWEEN ? AND ? GROUP BY member_id',
        (mess_id, summary['month_start'], summary['month_end'])
    ).fetchall()
    meals_by_member = {row['member_id']: row['total_meals'] for row in meal_rows}
    
    result = []
    for m in members:
        meals_total = float(meals_by_member.get(m['id'], 0.0))
        deposit_total = float(deposits_by_member.get(m['id'], 0.0))
        meal_cost = round(meals_total * rate, 2)
        balance = round(deposit_total - meal_cost, 2)
        status = 'Receivable' if balance >= 0 else 'Payable'
        result.append({
            'id': m['id'],
            'name': m['name'],
            'join_date': m['join_date'],
            'total_deposit': deposit_total,
            'total_meals': meals_total,
            'meal_cost': meal_cost,
            'balance': balance,
            'status': status
        })
    
    conn.close()
    return jsonify(result), 200


def build_summary(mess_id, month, year):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    from calendar import monthrange
    day_count = monthrange(year, month)[1]
    month_start = f'{year:04d}-{month:02d}-01'
    month_end = f'{year:04d}-{month:02d}-{day_count:02d}'
    
    deposit_row = cursor.execute(
        'SELECT COALESCE(SUM(amount), 0) AS total_deposit FROM deposits WHERE mess_id = ? AND date BETWEEN ? AND ?',
        (mess_id, month_start, month_end)
    ).fetchone()
    
    expense_row = cursor.execute(
        'SELECT COALESCE(SUM(amount), 0) AS total_expense FROM expenses WHERE mess_id = ? AND date BETWEEN ? AND ?',
        (mess_id, month_start, month_end)
    ).fetchone()
    
    meals_row = cursor.execute(
        'SELECT COALESCE(SUM(meal_units), 0) AS total_meals FROM meals WHERE mess_id = ? AND date BETWEEN ? AND ?',
        (mess_id, month_start, month_end)
    ).fetchone()
    
    total_deposit = float(deposit_row['total_deposit'] or 0.0)
    total_expense = float(expense_row['total_expense'] or 0.0)
    total_meals = float(meals_row['total_meals'] or 0.0)
    meal_rate = round(total_expense / total_meals, 2) if total_meals > 0 else 0.0
    balance = round(total_deposit - total_expense, 2)
    expense_pct = round((total_expense / total_deposit) * 100, 2) if total_deposit > 0 else 0.0
    
    summary = {
        'month': month,
        'year': year,
        'month_start': month_start,
        'month_end': month_end,
        'total_deposit': total_deposit,
        'total_expense': total_expense,
        'total_meals': total_meals,
        'meal_rate': meal_rate,
        'fund_balance': balance,
        'expense_percentage': min(100.0, expense_pct),
        'surplus_deficit': 'Surplus' if balance >= 0 else 'Deficit',
    }
    
    conn.close()
    return summary


# ===== ROUTES FOR TEMPLATES =====

@app.route('/')
def home():
    if 'user_id' in session:
        if not session.get('mess_id'):
            return redirect(url_for('setup_mess'))
        elif session.get('status') == 'pending':
            return redirect(url_for('waiting_approval'))
        elif session.get('status') == 'rejected':
            return redirect(url_for('setup_mess'))
        elif session.get('status') == 'approved':
            return render_template('index.html')
    return redirect(url_for('login'))


@app.route('/setup-mess')
@login_required
def setup_mess():
    if session.get('mess_id') and session.get('status') == 'approved':
        return redirect(url_for('home'))
    if session.get('mess_id') and session.get('status') == 'pending':
        return redirect(url_for('waiting_approval'))
    return render_template('setup_mess.html')


@app.route('/waiting-approval')
@login_required
def waiting_approval():
    if not session.get('mess_id'):
        return redirect(url_for('setup_mess'))
    if session.get('status') == 'approved':
        return redirect(url_for('home'))
    return render_template('waiting_approval.html')


@app.route('/admin-panel')
@admin_required
def admin_panel():
    return render_template('admin_panel.html')


if __name__ == '__main__':
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)
