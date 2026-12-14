import sqlite3


def get_connection():
    conn = sqlite3.connect("birthday.db")
    conn.row_factory = sqlite3.Row
    return conn


def create_table():
    conn = get_connection()

    try:
        # Check whether birthdays table exists
        table = conn.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type='table' AND name='birthdays'
        """).fetchone()

        if not table:
            conn.execute("""
                CREATE TABLE birthdays (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    birthday TEXT NOT NULL,
                    birth_date TEXT,
                    relationship TEXT DEFAULT 'Friend',
                    photo TEXT
                )
            """)

        else:
            columns = [
                row["name"]
                for row in conn.execute(
                    "PRAGMA table_info(birthdays)"
                ).fetchall()
            ]

            # Preserve the original birthday column
            if "birthday" not in columns:
                conn.execute("""
                    ALTER TABLE birthdays
                    ADD COLUMN birthday TEXT
                """)

            if "birth_date" not in columns:
                conn.execute("""
                    ALTER TABLE birthdays
                    ADD COLUMN birth_date TEXT
                """)

            if "relationship" not in columns:
                conn.execute("""
                    ALTER TABLE birthdays
                    ADD COLUMN relationship TEXT DEFAULT 'Friend'
                """)

            if "photo" not in columns:
                conn.execute("""
                    ALTER TABLE birthdays
                    ADD COLUMN photo TEXT
                """)

            # Copy existing birthday values into birth_date
            conn.execute("""
                UPDATE birthdays
                SET birth_date = birthday
                WHERE birth_date IS NULL
            """)

            # Keep birthday values available for existing modules
            conn.execute("""
                UPDATE birthdays
                SET birthday = birth_date
                WHERE birthday IS NULL
            """)

        # Preserve the existing notification system
        conn.execute("""
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                birthday_id INTEGER,
                message TEXT NOT NULL,
                reminder_type TEXT NOT NULL,
                birthday_year INTEGER NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(
                    birthday_id,
                    reminder_type,
                    birthday_year
                )
            )
        """)

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()