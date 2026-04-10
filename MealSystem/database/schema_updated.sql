-- MealMate Multi-Mess System Schema

-- Users table
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'user',
    mess_id INTEGER,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL,
    FOREIGN KEY(mess_id) REFERENCES mess(id) ON DELETE CASCADE
);

-- Mess table
CREATE TABLE IF NOT EXISTS mess (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    join_code TEXT UNIQUE NOT NULL,
    admin_id INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(admin_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Members table
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mess_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    join_date TEXT NOT NULL,
    FOREIGN KEY(mess_id) REFERENCES mess(id) ON DELETE CASCADE
);

-- Deposits table
CREATE TABLE IF NOT EXISTS deposits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mess_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    amount REAL NOT NULL,
    date TEXT NOT NULL,
    FOREIGN KEY(mess_id) REFERENCES mess(id) ON DELETE CASCADE,
    FOREIGN KEY(member_id) REFERENCES members(id) ON DELETE CASCADE
);

-- Meals table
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
);

-- Expenses table
CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mess_id INTEGER NOT NULL,
    amount REAL NOT NULL,
    category TEXT NOT NULL,
    date TEXT NOT NULL,
    notes TEXT,
    FOREIGN KEY(mess_id) REFERENCES mess(id) ON DELETE CASCADE
);

-- Groceries table
CREATE TABLE IF NOT EXISTS groceries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mess_id INTEGER NOT NULL,
    item_name TEXT NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 1,
    price REAL NOT NULL DEFAULT 0,
    purchased INTEGER NOT NULL DEFAULT 0,
    added_on TEXT NOT NULL,
    FOREIGN KEY(mess_id) REFERENCES mess(id) ON DELETE CASCADE
);

-- Create indexes for better query performance
CREATE INDEX IF NOT EXISTS idx_users_mess_id ON users(mess_id);
CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
CREATE INDEX IF NOT EXISTS idx_mess_admin_id ON mess(admin_id);
CREATE INDEX IF NOT EXISTS idx_members_mess_id ON members(mess_id);
CREATE INDEX IF NOT EXISTS idx_deposits_mess_id ON deposits(mess_id);
CREATE INDEX IF NOT EXISTS idx_meals_mess_id ON meals(mess_id);
CREATE INDEX IF NOT EXISTS idx_expenses_mess_id ON expenses(mess_id);
CREATE INDEX IF NOT EXISTS idx_groceries_mess_id ON groceries(mess_id);
