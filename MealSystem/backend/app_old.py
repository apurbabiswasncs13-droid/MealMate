import os
import sqlite3
from datetime import datetime, date
from flask import Flask, jsonify, request, render_template

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DB_DIR = os.path.join(BASE_DIR, 'database')
DB_PATH = os.path.join(DB_DIR, 'mealmate.db')

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, 'frontend', 'templates'),
    static_folder=os.path.join(BASE_DIR, 'frontend', 'static'),
)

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
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            join_date TEXT NOT NULL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS deposits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            date TEXT NOT NULL,
            FOREIGN KEY(member_id) REFERENCES members(id) ON DELETE CASCADE
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS meals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            breakfast INTEGER NOT NULL DEFAULT 0,
            lunch INTEGER NOT NULL DEFAULT 0,
            dinner INTEGER NOT NULL DEFAULT 0,
            meal_units REAL NOT NULL DEFAULT 0,
            UNIQUE(member_id, date),
            FOREIGN KEY(member_id) REFERENCES members(id) ON DELETE CASCADE
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            date TEXT NOT NULL,
            notes TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS groceries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_name TEXT NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 1,
            price REAL NOT NULL DEFAULT 0,
            purchased INTEGER NOT NULL DEFAULT 0,
            added_on TEXT NOT NULL
        )
    ''')
    conn.commit()
    conn.close()


def row_to_dict(row):
    if row is None:
        return None
    return {key: row[key] for key in row.keys()}


def meal_units_from_flags(breakfast: bool, lunch: bool, dinner: bool) -> float:
    if lunch and dinner and breakfast:
        return 2.5
    if lunch and dinner:
        return 2.0
    total = 0.0
    total += 0.5 if breakfast else 0.0
    total += 1.0 if lunch else 0.0
    total += 1.0 if dinner else 0.0
    return total


def parse_month_year(params):
    today = date.today()
    month = int(params.get('month', today.month))
    year = int(params.get('year', today.year))
    return month, year


def format_date(value):
    return value if isinstance(value, str) else value.strftime('%Y-%m-%d')


def month_range(year: int, month: int):
    from calendar import monthrange
    return monthrange(year, month)[1]


init_db()


@app.route('/')
def home():
    return render_template('index.html')


@app.route('/api/members', methods=['GET', 'POST'])
def members():
    conn = get_db_connection()
    cursor = conn.cursor()
    if request.method == 'POST':
        payload = request.get_json()
        name = payload.get('name', '').strip()
        join_date = payload.get('join_date', datetime.today().strftime('%Y-%m-%d'))
        cursor.execute('INSERT INTO members (name, join_date) VALUES (?, ?)', (name, join_date))
        conn.commit()
        member_id = cursor.lastrowid
        conn.close()
        return jsonify({'id': member_id, 'name': name, 'join_date': join_date}), 201

    rows = cursor.execute('SELECT * FROM members ORDER BY join_date, name').fetchall()
    members = [row_to_dict(row) for row in rows]
    conn.close()
    return jsonify(members)


@app.route('/api/members/<int:member_id>', methods=['PUT', 'DELETE'])
def member_detail(member_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    if request.method == 'PUT':
        payload = request.get_json()
        name = payload.get('name', '').strip()
        join_date = payload.get('join_date')
        cursor.execute(
            'UPDATE members SET name = ?, join_date = ? WHERE id = ?',
            (name, join_date, member_id),
        )
        conn.commit()
        conn.close()
        return jsonify({'id': member_id, 'name': name, 'join_date': join_date})

    cursor.execute('DELETE FROM members WHERE id = ?', (member_id,))
    conn.commit()
    conn.close()
    return jsonify({'deleted': member_id})


@app.route('/api/deposits', methods=['GET', 'POST'])
def deposits():
    conn = get_db_connection()
    cursor = conn.cursor()
    if request.method == 'POST':
        payload = request.get_json()
        member_id = payload.get('member_id')
        amount = float(payload.get('amount', 0))
        date_str = payload.get('date', datetime.today().strftime('%Y-%m-%d'))
        cursor.execute(
            'INSERT INTO deposits (member_id, amount, date) VALUES (?, ?, ?)',
            (member_id, amount, date_str),
        )
        conn.commit()
        deposit_id = cursor.lastrowid
        conn.close()
        return jsonify({'id': deposit_id, 'member_id': member_id, 'amount': amount, 'date': date_str}), 201

    month, year = parse_month_year(request.args)
    start = f'{year:04d}-{month:02d}-01'
    end_day = month_range(year, month)
    end = f'{year:04d}-{month:02d}-{end_day:02d}'
    rows = cursor.execute(
        'SELECT d.*, m.name FROM deposits d JOIN members m ON d.member_id = m.id WHERE date BETWEEN ? AND ? ORDER BY date DESC',
        (start, end),
    ).fetchall()
    result = [row_to_dict(row) for row in rows]
    conn.close()
    return jsonify(result)


@app.route('/api/expenses', methods=['GET', 'POST'])
def expenses():
    conn = get_db_connection()
    cursor = conn.cursor()
    if request.method == 'POST':
        payload = request.get_json()
        amount = float(payload.get('amount', 0))
        category = payload.get('category', 'Others')
        date_str = payload.get('date', datetime.today().strftime('%Y-%m-%d'))
        notes = payload.get('notes', '')
        cursor.execute(
            'INSERT INTO expenses (amount, category, date, notes) VALUES (?, ?, ?, ?)',
            (amount, category, date_str, notes),
        )
        conn.commit()
        expense_id = cursor.lastrowid
        conn.close()
        return jsonify({'id': expense_id, 'amount': amount, 'category': category, 'date': date_str, 'notes': notes}), 201

    month, year = parse_month_year(request.args)
    start = f'{year:04d}-{month:02d}-01'
    end_day = month_range(year, month)
    end = f'{year:04d}-{month:02d}-{end_day:02d}'
    rows = cursor.execute(
        'SELECT * FROM expenses WHERE date BETWEEN ? AND ? ORDER BY date DESC',
        (start, end),
    ).fetchall()
    result = [row_to_dict(row) for row in rows]
    conn.close()
    return jsonify(result)


@app.route('/api/meals', methods=['GET', 'POST'])
def meals():
    conn = get_db_connection()
    cursor = conn.cursor()
    if request.method == 'POST':
        payload = request.get_json()
        member_id = payload.get('member_id')
        date_str = payload.get('date')
        breakfast = float(payload.get('breakfast') or 0)
        lunch = float(payload.get('lunch') or 0)
        dinner = float(payload.get('dinner') or 0)
        units = round(breakfast + lunch + dinner, 2)
        cursor.execute(
            'INSERT OR REPLACE INTO meals (member_id, date, breakfast, lunch, dinner, meal_units) VALUES (?, ?, ?, ?, ?, ?)',
            (member_id, date_str, breakfast, lunch, dinner, units),
        )
        conn.commit()
        conn.close()
        return jsonify({'member_id': member_id, 'date': date_str, 'breakfast': breakfast, 'lunch': lunch, 'dinner': dinner, 'meal_units': units}), 201

    month, year = parse_month_year(request.args)
    day_count = month_range(year, month)
    start = f'{year:04d}-{month:02d}-01'
    end = f'{year:04d}-{month:02d}-{day_count:02d}'
    members = [row_to_dict(row) for row in cursor.execute('SELECT * FROM members ORDER BY name').fetchall()]
    meal_rows = cursor.execute(
        'SELECT * FROM meals WHERE date BETWEEN ? AND ? ORDER BY date, member_id',
        (start, end),
    ).fetchall()
    meals = [row_to_dict(row) for row in meal_rows]
    conn.close()
    return jsonify({'month': month, 'year': year, 'days': day_count, 'members': members, 'meals': meals})


@app.route('/api/groceries', methods=['GET', 'POST'])
def groceries():
    conn = get_db_connection()
    cursor = conn.cursor()
    if request.method == 'POST':
        payload = request.get_json()
        item_name = payload.get('item_name', '').strip()
        quantity = int(payload.get('quantity', 1))
        price = float(payload.get('price', 0))
        purchased = 1 if payload.get('purchased') else 0
        added_on = payload.get('added_on', datetime.today().strftime('%Y-%m-%d'))
        cursor.execute(
            'INSERT INTO groceries (item_name, quantity, price, purchased, added_on) VALUES (?, ?, ?, ?, ?)',
            (item_name, quantity, price, purchased, added_on),
        )
        conn.commit()
        grocery_id = cursor.lastrowid
        conn.close()
        return jsonify({'id': grocery_id, 'item_name': item_name, 'quantity': quantity, 'price': price, 'purchased': bool(purchased), 'added_on': added_on}), 201

    rows = cursor.execute('SELECT * FROM groceries ORDER BY added_on DESC').fetchall()
    result = [row_to_dict(row) for row in rows]
    conn.close()
    return jsonify(result)


@app.route('/api/groceries/<int:grocery_id>', methods=['PUT'])
def update_grocery(grocery_id):
    payload = request.get_json()
    purchased = 1 if payload.get('purchased') else 0
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE groceries SET purchased = ? WHERE id = ?', (purchased, grocery_id))
    conn.commit()
    row = cursor.execute('SELECT * FROM groceries WHERE id = ?', (grocery_id,)).fetchone()
    result = row_to_dict(row)
    conn.close()
    return jsonify(result)


@app.route('/api/report', methods=['GET'])
def report():
    month, year = parse_month_year(request.args)
    summary = build_summary(month, year)
    return jsonify(summary)


@app.route('/api/balance-sheet', methods=['GET'])
def balance_sheet():
    month, year = parse_month_year(request.args)
    summary = build_summary(month, year)
    rate = summary['meal_rate']
    conn = get_db_connection()
    cursor = conn.cursor()
    members = [row_to_dict(row) for row in cursor.execute('SELECT * FROM members ORDER BY name').fetchall()]
    rows = cursor.execute(
        'SELECT member_id, SUM(amount) as total_deposit FROM deposits WHERE date BETWEEN ? AND ? GROUP BY member_id',
        (summary['month_start'], summary['month_end']),
    ).fetchall()
    deposits_by_member = {row['member_id']: row['total_deposit'] for row in rows}
    meal_rows = cursor.execute(
        'SELECT member_id, SUM(meal_units) as total_meals FROM meals WHERE date BETWEEN ? AND ? GROUP BY member_id',
        (summary['month_start'], summary['month_end']),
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
            'status': status,
        })
    conn.close()
    return jsonify(result)


def build_summary(month, year):
    conn = get_db_connection()
    cursor = conn.cursor()
    day_count = month_range(year, month)
    month_start = f'{year:04d}-{month:02d}-01'
    month_end = f'{year:04d}-{month:02d}-{day_count:02d}'
    deposit_row = cursor.execute(
        'SELECT COALESCE(SUM(amount), 0) AS total_deposit FROM deposits WHERE date BETWEEN ? AND ?',
        (month_start, month_end),
    ).fetchone()
    expense_row = cursor.execute(
        'SELECT COALESCE(SUM(amount), 0) AS total_expense FROM expenses WHERE date BETWEEN ? AND ?',
        (month_start, month_end),
    ).fetchone()
    meals_row = cursor.execute(
        'SELECT COALESCE(SUM(meal_units), 0) AS total_meals FROM meals WHERE date BETWEEN ? AND ?',
        (month_start, month_end),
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
        'expense_vs_deposit': {
            'collected': total_deposit,
            'spent': total_expense,
        },
    }
    conn.close()
    return summary


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
