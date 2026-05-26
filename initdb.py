import sqlite3
import hashlib

DB_FILE = 'users.db'

def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()

    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS user_groups (
            user_id INTEGER NOT NULL,
            group_id INTEGER NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id),
            FOREIGN KEY(group_id) REFERENCES groups(id),
            UNIQUE(user_id, group_id)
        )
    ''')

    conn.commit()

    # Voeg standaard admin groep toe als die nog niet bestaat
    c.execute('SELECT id FROM groups WHERE name = ?', ('admin',))
    if c.fetchone() is None:
        c.execute('INSERT INTO groups (name) VALUES (?)', ('admin',))

    # Voeg standaard admin gebruiker toe als die nog niet bestaat
    c.execute('SELECT id FROM users WHERE username = ?', ('admin',))
    if c.fetchone() is None:
        pw_hash = hash_password('wachtwoord')
        c.execute('INSERT INTO users (username, password) VALUES (?, ?)', ('admin', pw_hash))
        admin_id = c.lastrowid

        c.execute('SELECT id FROM groups WHERE name = ?', ('admin',))
        admin_group_id = c.fetchone()[0]

        c.execute('INSERT INTO user_groups (user_id, group_id) VALUES (?, ?)', (admin_id, admin_group_id))

    conn.commit()
    conn.close()

def hash_password(password):
    return hashlib.sha256(password.encode('utf-8')).hexdigest()

def add_user(username, password):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    pw_hash = hash_password(password)
    try:
        c.execute('INSERT INTO users (username, password) VALUES (?, ?)', (username, pw_hash))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return False
    conn.close()
    return True

def check_user_password(username, password):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('SELECT password FROM users WHERE username=?', (username,))
    row = c.fetchone()
    conn.close()
    if not row:
        return False
    return hash_password(password) == row[0]

def get_user_groups(username):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('''
        SELECT g.name FROM groups g
        JOIN user_groups ug ON g.id = ug.group_id
        JOIN users u ON u.id = ug.user_id
        WHERE u.username=?
    ''', (username,))
    groups = [r[0] for r in c.fetchall()]
    conn.close()
    return groups

def add_group(name):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    try:
        c.execute('INSERT INTO groups (name) VALUES (?)', (name,))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return False
    conn.close()
    return True

def assign_user_to_group(username, groupname):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute('SELECT id FROM users WHERE username=?', (username,))
    user = c.fetchone()
    c.execute('SELECT id FROM groups WHERE name=?', (groupname,))
    group = c.fetchone()
    if not user or not group:
        conn.close()
        return False
    try:
        c.execute('INSERT INTO user_groups (user_id, group_id) VALUES (?, ?)', (user[0], group[0]))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return False
    conn.close()
    return True
