from datetime import date, timedelta
from database import get_connection


def create_reminder_dismissals_table():
    """
    Stores reminders that the user has manually dismissed.
    This prevents the same reminder from being generated again.
    """

    conn = get_connection()

    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS reminder_dismissals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                birthday_id INTEGER NOT NULL,
                reminder_type TEXT NOT NULL,
                birthday_year INTEGER NOT NULL,
                dismissed_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(birthday_id, reminder_type, birthday_year)
            )
        """)

        conn.commit()

    finally:
        conn.close()


def check_reminders():

    create_reminder_dismissals_table()

    today = date.today()
    tomorrow = today + timedelta(days=1)

    conn = get_connection()

    try:

        birthdays = conn.execute(
            "SELECT * FROM birthdays"
        ).fetchall()

        for person in birthdays:

            try:
                birthday = date.fromisoformat(
                    person["birthday"]
                )

            except (ValueError, TypeError, KeyError):

                try:
                    birthday = date.fromisoformat(
                        person["birth_date"]
                    )
                except (ValueError, TypeError, KeyError):
                    continue

            reminder_type = None
            reminder_date = None

            if (
                birthday.month == tomorrow.month
                and birthday.day == tomorrow.day
            ):

                reminder_type = "tomorrow"
                reminder_date = tomorrow

                message = (
                    f"🎂 Birthday Reminder!\n"
                    f"Tomorrow ({tomorrow.strftime('%d-%m-%Y')}) is "
                    f"{person['name']}'s birthday. "
                    "Get ready to create a special birthday wish!"
                )

            elif (
                birthday.month == today.month
                and birthday.day == today.day
            ):

                reminder_type = "today"
                reminder_date = today

                message = (
                    f"🎉 Birthday Reminder!\n"
                    f"Today ({today.strftime('%d-%m-%Y')}) is "
                    f"{person['name']}'s birthday! "
                    "Generate a personalized birthday wish or poster."
                )

            else:
                continue

            birthday_year = reminder_date.year

            # Check whether the user already dismissed this reminder.
            dismissed = conn.execute("""
                SELECT id
                FROM reminder_dismissals
                WHERE birthday_id = ?
                  AND reminder_type = ?
                  AND birthday_year = ?
            """, (
                person["id"],
                reminder_type,
                birthday_year
            )).fetchone()

            if dismissed:
                continue

            # Insert reminder only if it does not already exist.
            conn.execute("""
                INSERT OR IGNORE INTO notifications (
                    birthday_id,
                    message,
                    reminder_type,
                    birthday_year
                )
                VALUES (?, ?, ?, ?)
            """, (
                person["id"],
                message,
                reminder_type,
                birthday_year
            ))

        conn.commit()

    finally:
        conn.close()

    # Check scheduled birthday-sharing reminders.
    try:

        from sharing import check_scheduled_sharing_reminders

        check_scheduled_sharing_reminders()

    except Exception as error:

        print(
            "SHARING REMINDER CHECK ERROR:",
            error
        )


def dismiss_notification(notification_id):
    """
    Permanently dismisses a birthday notification
    for the corresponding birthday, reminder type and year.
    """

    create_reminder_dismissals_table()

    conn = get_connection()

    try:

        notification = conn.execute("""
            SELECT *
            FROM notifications
            WHERE id = ?
        """, (notification_id,)).fetchone()

        if not notification:
            return False

        conn.execute("""
            INSERT OR IGNORE INTO reminder_dismissals (
                birthday_id,
                reminder_type,
                birthday_year
            )
            VALUES (?, ?, ?)
        """, (
            notification["birthday_id"],
            notification["reminder_type"],
            notification["birthday_year"]
        ))

        conn.execute("""
            DELETE FROM notifications
            WHERE id = ?
        """, (notification_id,))

        conn.commit()

        return True

    finally:
        conn.close()


def get_notifications():

    conn = get_connection()

    try:

        notifications = conn.execute("""
            SELECT *
            FROM notifications
            ORDER BY id DESC
        """).fetchall()

        return notifications

    finally:
        conn.close()