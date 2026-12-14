import sqlite3
from token_security import encrypt_token, decrypt_token

DATABASE = "database.db"


def create_database():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    # Posts table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT NOT NULL,
            schedule_time TEXT,
            likes INTEGER DEFAULT 0,
            comments INTEGER DEFAULT 0,
            shares INTEGER DEFAULT 0
        )
    """)

    # Social accounts table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS social_accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            platform TEXT UNIQUE NOT NULL,
            account_id TEXT,
            username TEXT,
            access_token_encrypted TEXT,
            token_expires_at TEXT,
            connected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()


def add_post(content, schedule_time):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO posts (content, schedule_time)
        VALUES (?, ?)
    """, (content, schedule_time))

    conn.commit()
    conn.close()


def get_posts():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM posts")
    posts = cursor.fetchall()

    conn.close()
    return posts


def update_engagement(post_id, likes, comments, shares):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE posts
        SET likes = ?, comments = ?, shares = ?
        WHERE id = ?
    """, (likes, comments, shares, post_id))

    conn.commit()
    conn.close()


def save_social_account(platform, account_id, username, access_token, expires_at=None):

    encrypted_token = encrypt_token(access_token)

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute("""
        INSERT OR REPLACE INTO social_accounts
        (platform, account_id, username, access_token_encrypted, token_expires_at)
        VALUES (?, ?, ?, ?, ?)
    """, (platform, account_id, username, encrypted_token, expires_at))

    conn.commit()
    conn.close()


def get_social_accounts():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT platform, account_id, username, token_expires_at
        FROM social_accounts
    """)

    accounts = cursor.fetchall()

    conn.close()
    return accounts
def get_social_account_token(platform):
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT access_token_encrypted
        FROM social_accounts
        WHERE platform = ?
    """, (platform,))

    result = cursor.fetchone()
    conn.close()

    if result:
        return decrypt_token(result[0])

    return None