import os
import sqlite3
from datetime import datetime, date, timedelta
from urllib.parse import quote

from flask import (
    Blueprint,
    render_template,
    request,
    url_for,
    flash,
    redirect,
    session
)

from database import get_connection
from wish_generator import generate_birthday_wish

sharing_bp = Blueprint("sharing", __name__)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
STATIC_FOLDER = os.path.join(BASE_DIR, "static")

PLATFORMS = [
    "WhatsApp",
    "Instagram",
    "Facebook",
    "LinkedIn"
]

PLATFORM_URLS = {
    "WhatsApp": "https://wa.me/",
    "Instagram": "https://www.instagram.com/",
    "Facebook": "https://www.facebook.com/",
    "LinkedIn": "https://www.linkedin.com/feed/"
}

PLATFORM_CONTENT_TYPES = {
    "WhatsApp": "Status",
    "Instagram": "Story",
    "Facebook": "Story",
    "LinkedIn": "Post"
}

TONES = [
    "Heartfelt",
    "Funny",
    "Emotional",
    "Formal",
    "Short and Sweet"
]


def parse_12_hour_time(schedule_date, hour, minute, period):
    try:
        hour = int(hour)
        minute = int(minute)
    except (TypeError, ValueError):
        raise ValueError("Please select a valid hour and minute.")

    period = (period or "").strip().upper()

    if not 1 <= hour <= 12 or not 0 <= minute <= 59:
        raise ValueError("Please select a valid time.")

    if period not in ("AM", "PM"):
        raise ValueError("Please select AM or PM.")

    time_text = f"{schedule_date} {hour:02d}:{minute:02d} {period}"

    try:
        return datetime.strptime(time_text, "%Y-%m-%d %I:%M %p")
    except ValueError:
        raise ValueError("Invalid date or time format.")


def get_schedule_time_parts(scheduled_at):
    try:
        value = datetime.fromisoformat(str(scheduled_at))
    except (TypeError, ValueError):
        value = datetime.strptime("09:00", "%H:%M")

    return {
        "hour": value.strftime("%I").lstrip("0") or "12",
        "minute": value.strftime("%M"),
        "period": value.strftime("%p")
    }


# -------------------------------------------------
# DATABASE TABLES
# -------------------------------------------------

def create_sharing_tables():
    conn = get_connection()

    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS sharing_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                person_id INTEGER,
                person_name TEXT NOT NULL,
                platform TEXT NOT NULL,
                content_type TEXT NOT NULL,
                message TEXT NOT NULL,
                poster_path TEXT,
                status TEXT DEFAULT 'Prepared',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS sharing_schedules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                history_id INTEGER,
                person_id INTEGER,
                person_name TEXT NOT NULL,
                platform TEXT NOT NULL,
                content_type TEXT NOT NULL,
                message TEXT NOT NULL,
                poster_path TEXT,
                scheduled_at TEXT NOT NULL,
                status TEXT DEFAULT 'Scheduled',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS sharing_schedule_notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                schedule_id INTEGER NOT NULL,
                message TEXT NOT NULL,
                reminder_type TEXT NOT NULL,
                reminder_date TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(schedule_id, reminder_type)
            )
        """)

        conn.commit()

    finally:
        conn.close()


# -------------------------------------------------
# DATABASE HELPERS
# -------------------------------------------------

def get_birthdays():
    conn = get_connection()

    try:
        return conn.execute("""
            SELECT *
            FROM birthdays
            ORDER BY name
        """).fetchall()

    finally:
        conn.close()


def get_person(person_id):
    conn = get_connection()

    try:
        return conn.execute("""
            SELECT *
            FROM birthdays
            WHERE id = ?
        """, (person_id,)).fetchone()

    finally:
        conn.close()


def get_saved_posters():
    conn = get_connection()

    try:
        try:
            return conn.execute("""
                SELECT *
                FROM saved_posters
                ORDER BY id DESC
            """).fetchall()

        except sqlite3.OperationalError:
            return []

    finally:
        conn.close()


def get_sharing_history():
    create_sharing_tables()
    conn = get_connection()

    try:
        return conn.execute("""
            SELECT *
            FROM sharing_history
            ORDER BY id DESC
            LIMIT 100
        """).fetchall()

    finally:
        conn.close()


def get_sharing_schedules():
    create_sharing_tables()
    conn = get_connection()

    try:
        return conn.execute("""
            SELECT *
            FROM sharing_schedules
            ORDER BY
                CASE
                    WHEN status = 'Scheduled' THEN 0
                    ELSE 1
                END,
                scheduled_at ASC
        """).fetchall()

    finally:
        conn.close()


def get_schedule_notifications():
    create_sharing_tables()
    conn = get_connection()

    try:
        return conn.execute("""
            SELECT
                n.*,
                s.person_name,
                s.platform,
                s.content_type,
                s.scheduled_at
            FROM sharing_schedule_notifications n
            JOIN sharing_schedules s
                ON n.schedule_id = s.id
            WHERE s.status = 'Scheduled'
            ORDER BY n.id DESC
        """).fetchall()

    finally:
        conn.close()


# -------------------------------------------------
# POSTER VALIDATION
# -------------------------------------------------

def validate_poster_path(poster_path):
    if not poster_path:
        return None

    # Normalize slashes FIRST (works the same on Windows and Linux)
    poster_path = poster_path.replace("\\", "/").lstrip("/")

    if poster_path.startswith("static/"):
        poster_path = poster_path[len("static/"):]

    poster_path = os.path.normpath(poster_path)

    absolute_path = os.path.abspath(
        os.path.join(STATIC_FOLDER, poster_path)
    )

    try:
        if os.path.commonpath(
            [STATIC_FOLDER, absolute_path]
        ) != STATIC_FOLDER:
            raise ValueError("Invalid poster location.")

    except ValueError:
        raise ValueError("Invalid poster location.")

    if not os.path.isfile(absolute_path):
        raise FileNotFoundError(
            "Selected poster was not found."
        )

    return poster_path.replace("\\", "/")


# -------------------------------------------------
# SAVE SHARING HISTORY
# -------------------------------------------------

def save_sharing_history(
    person_id,
    person_name,
    platform,
    content_type,
    message,
    poster_path,
    status="Prepared"
):
    conn = get_connection()

    try:
        cursor = conn.execute("""
            INSERT INTO sharing_history (
                person_id,
                person_name,
                platform,
                content_type,
                message,
                poster_path,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            person_id,
            person_name,
            platform,
            content_type,
            message,
            poster_path,
            status
        ))

        conn.commit()
        return cursor.lastrowid

    finally:
        conn.close()


# -------------------------------------------------
# HISTORY HELPERS
# -------------------------------------------------

def get_history_record(history_id):
    conn = get_connection()

    try:
        return conn.execute("""
            SELECT *
            FROM sharing_history
            WHERE id = ?
        """, (history_id,)).fetchone()

    finally:
        conn.close()


def update_history_status(history_id, status):
    allowed = [
        "Prepared",
        "Scheduled",
        "Opened for Sharing",
        "Confirmed Shared",
        "Cancelled"
    ]

    if status not in allowed:
        return False

    conn = get_connection()

    try:
        cursor = conn.execute("""
            UPDATE sharing_history
            SET status = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (status, history_id))

        conn.commit()
        return cursor.rowcount > 0

    finally:
        conn.close()


# -------------------------------------------------
# PREPARED CONTENT SESSION
# -------------------------------------------------

def get_prepared_content():
    prepared = session.get("prepared_sharing")

    if not isinstance(prepared, dict):
        return None

    return prepared


def clear_prepared_content():
    session.pop("prepared_sharing", None)


# -------------------------------------------------
# SCHEDULE REMINDERS
# -------------------------------------------------

def check_scheduled_sharing_reminders():
    create_sharing_tables()

    today = date.today()
    tomorrow = today + timedelta(days=1)

    conn = get_connection()

    try:
        schedules = conn.execute("""
            SELECT *
            FROM sharing_schedules
            WHERE status = 'Scheduled'
        """).fetchall()

        for schedule in schedules:
            try:
                scheduled_datetime = datetime.fromisoformat(
                    schedule["scheduled_at"]
                )

            except (ValueError, TypeError):
                continue

            scheduled_date = scheduled_datetime.date()

            if scheduled_date == tomorrow:
                reminder_type = "day_before"

                message = (
                    f"Reminder: Tomorrow at "
                    f"{scheduled_datetime.strftime('%I:%M %p')}, "
                    f"you scheduled a {schedule['content_type']} "
                    f"for {schedule['person_name']} on "
                    f"{schedule['platform']}."
                )

            elif scheduled_date == today:
                reminder_type = "today"

                message = (
                    f"Today's sharing reminder: At "
                    f"{scheduled_datetime.strftime('%I:%M %p')}, "
                    f"you scheduled a {schedule['content_type']} "
                    f"for {schedule['person_name']} on "
                    f"{schedule['platform']}."
                )

            else:
                continue

            conn.execute("""
                INSERT OR IGNORE INTO
                sharing_schedule_notifications (
                    schedule_id,
                    message,
                    reminder_type,
                    reminder_date
                )
                VALUES (?, ?, ?, ?)
            """, (
                schedule["id"],
                message,
                reminder_type,
                today.isoformat()
            ))

        conn.commit()

    finally:
        conn.close()


# -------------------------------------------------
# MAIN BIRTHDAY SHARING PAGE
# -------------------------------------------------

@sharing_bp.route(
    "/birthday-sharing",
    methods=["GET", "POST"]
)
def birthday_sharing():

    create_sharing_tables()
    check_scheduled_sharing_reminders()

    birthdays = get_birthdays()
    saved_posters = get_saved_posters()

    # Load schedules BEFORE using them to build the time-parts dictionary.
    schedules = get_sharing_schedules()

    schedule_time_parts = {
        schedule["id"]: get_schedule_time_parts(
            schedule["scheduled_at"]
        )
        for schedule in schedules
    }

    generated_messages = {}
    selected_platforms = []
    selected_person_id = ""
    selected_poster = ""
    selected_tone = "Heartfelt"
    message_type = "caption"

    prepared = get_prepared_content()

    if prepared:
        generated_messages = prepared.get(
            "generated_messages", {}
        )
        selected_platforms = prepared.get(
            "platforms", []
        )
        selected_person_id = str(
            prepared.get("person_id", "")
        )
        selected_poster = prepared.get(
            "poster_path", ""
        )
        selected_tone = prepared.get(
            "tone", "Heartfelt"
        )
        message_type = prepared.get(
            "message_type", "caption"
        )

    if request.method == "POST":
        try:
            selected_person_id = request.form.get(
                "person_id", ""
            ).strip()

            selected_platforms = [
                platform
                for platform in request.form.getlist("platforms")
                if platform in PLATFORMS
            ]

            selected_poster = request.form.get(
                "poster_path", ""
            ).strip()
            selected_tone = request.form.get(
                "tone", "Heartfelt"
            )
            message_type = request.form.get(
                "message_type", "caption"
            )

            if not selected_person_id:
                raise ValueError(
                    "Please select a birthday person."
                )

            if not selected_platforms:
                raise ValueError(
                    "Select at least one platform."
                )

            if selected_tone not in TONES:
                raise ValueError(
                    "Please select a valid message tone."
                )

            if message_type not in ["caption", "message"]:
                raise ValueError(
                    "Please select a valid content type."
                )

            try:
                person_id = int(selected_person_id)
            except (TypeError, ValueError):
                raise ValueError(
                    "Invalid birthday person selection."
                )

            person = get_person(person_id)
            if not person:
                raise ValueError(
                    "Birthday record not found."
                )

            if selected_poster:
                selected_poster = validate_poster_path(
                    selected_poster
                )

            generated_messages = {}

            for platform in selected_platforms:
                message = generate_birthday_wish(
                    person["name"],
                    "Special person",
                    selected_tone,
                    platform
                )

                if not message:
                    raise ValueError(
                        f"Unable to generate content for {platform}."
                    )

                generated_messages[platform] = str(message)

            for platform, message in generated_messages.items():
                save_sharing_history(
                    person["id"],
                    person["name"],
                    platform,
                    message_type,
                    message,
                    selected_poster
                )

            session["prepared_sharing"] = {
                "person_id": person["id"],
                "person_name": person["name"],
                "platforms": selected_platforms,
                "tone": selected_tone,
                "message_type": message_type,
                "poster_path": selected_poster,
                "generated_messages": generated_messages
            }
            session.modified = True

            flash(
                "Birthday content generated successfully!",
                "success"
            )

        except Exception as error:
            clear_prepared_content()
            generated_messages = {}
            print("BIRTHDAY SHARING ERROR:", error)
            flash(str(error), "error")

    return render_template(
        "birthday_sharing.html",
        birthdays=birthdays,
        saved_posters=saved_posters,
        platforms=PLATFORMS,
        generated_messages=generated_messages,
        selected_platforms=selected_platforms,
        selected_person_id=selected_person_id,
        selected_poster=selected_poster,
        selected_tone=selected_tone,
        message_type=message_type,
        sharing_history=get_sharing_history(),
        schedules=schedules,
        schedule_notifications=get_schedule_notifications(),
        today_date=date.today().isoformat(),
        default_hour="9",
        default_minute="00",
        default_period="AM",
        schedule_time_parts=schedule_time_parts
    )


# -------------------------------------------------
# CREATE MULTIPLE SHARING SCHEDULES
# -------------------------------------------------

@sharing_bp.route(
    "/sharing/schedule",
    methods=["POST"]
)
def schedule_sharing():

    try:
        prepared = get_prepared_content()

        if not prepared:
            raise ValueError(
                "Please generate birthday content before scheduling."
            )

        person_id = int(prepared.get("person_id"))

        platforms = [
            p for p in prepared.get("platforms", [])
            if p in PLATFORMS
        ]

        generated_messages = prepared.get(
            "generated_messages", {}
        )

        poster_path = prepared.get(
            "poster_path", ""
        )

        person_name = prepared.get(
            "person_name", "Birthday person"
        )

        schedule_date = request.form.get(
            "schedule_date", ""
        ).strip()

        schedule_hour = request.form.get(
            "schedule_hour", ""
        ).strip()

        schedule_minute = request.form.get(
            "schedule_minute", ""
        ).strip()

        schedule_period = request.form.get(
            "schedule_period", ""
        ).strip()

        if (
            not schedule_date
            or not schedule_hour
            or not schedule_minute
            or not schedule_period
        ):
            raise ValueError(
                "Please select the date and complete time."
            )

        scheduled_datetime = parse_12_hour_time(
            schedule_date,
            schedule_hour,
            schedule_minute,
            schedule_period
        )

        if scheduled_datetime <= datetime.now():
            raise ValueError(
                "Please select a future date and time."
            )

        if poster_path:
            poster_path = validate_poster_path(
                poster_path
            )

        conn = get_connection()

        try:
            created_count = 0

            for platform in platforms:
                message = generated_messages.get(platform)

                if not message:
                    continue

                content_type = PLATFORM_CONTENT_TYPES.get(
                    platform
                )

                if not content_type:
                    continue

                cursor = conn.execute("""
                    INSERT INTO sharing_history (
                        person_id,
                        person_name,
                        platform,
                        content_type,
                        message,
                        poster_path,
                        status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    person_id,
                    person_name,
                    platform,
                    content_type,
                    message,
                    poster_path,
                    "Scheduled"
                ))

                history_id = cursor.lastrowid

                conn.execute("""
                    INSERT INTO sharing_schedules (
                        history_id,
                        person_id,
                        person_name,
                        platform,
                        content_type,
                        message,
                        poster_path,
                        scheduled_at,
                        status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    history_id,
                    person_id,
                    person_name,
                    platform,
                    content_type,
                    message,
                    poster_path,
                    scheduled_datetime.isoformat(),
                    "Scheduled"
                ))

                created_count += 1

            conn.commit()

        finally:
            conn.close()

        if created_count == 0:
            raise ValueError(
                "No valid messages were available to schedule."
            )

        clear_prepared_content()

        flash(
            f"Successfully scheduled {created_count} sharing task(s).",
            "success"
        )

    except Exception as error:
        print("SCHEDULE SHARING ERROR:", error)
        flash(str(error), "error")

    return redirect(url_for("sharing.birthday_sharing"))


# -------------------------------------------------
# EDIT SCHEDULE
# -------------------------------------------------

@sharing_bp.route(
    "/sharing/schedule/<int:schedule_id>/edit",
    methods=["POST"]
)
def edit_sharing_schedule(schedule_id):

    schedule_date = request.form.get(
        "schedule_date", ""
    ).strip()

    schedule_hour = request.form.get(
        "schedule_hour", ""
    ).strip()

    schedule_minute = request.form.get(
        "schedule_minute", ""
    ).strip()

    schedule_period = request.form.get(
        "schedule_period", ""
    ).strip()

    try:
        if (
            not schedule_date
            or not schedule_hour
            or not schedule_minute
            or not schedule_period
        ):
            raise ValueError(
                "Please select the date and complete time."
            )

        scheduled_datetime = parse_12_hour_time(
            schedule_date,
            schedule_hour,
            schedule_minute,
            schedule_period
        )

        if scheduled_datetime <= datetime.now():
            raise ValueError(
                "Please select a future date and time."
            )

        conn = get_connection()

        try:
            schedule = conn.execute("""
                SELECT *
                FROM sharing_schedules
                WHERE id = ?
            """, (schedule_id,)).fetchone()

            if not schedule:
                raise ValueError(
                    "Schedule not found."
                )

            if schedule["status"] != "Scheduled":
                raise ValueError(
                    "Only pending schedules can be edited."
                )

            conn.execute("""
                UPDATE sharing_schedules
                SET scheduled_at = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (
                scheduled_datetime.isoformat(),
                schedule_id
            ))

            conn.execute("""
                DELETE FROM sharing_schedule_notifications
                WHERE schedule_id = ?
            """, (schedule_id,))

            conn.commit()

        finally:
            conn.close()

        flash(
            "Sharing schedule updated successfully.",
            "success"
        )

    except Exception as error:
        print(
            "EDIT SCHEDULE ERROR:",
            error
        )

        flash(str(error), "error")

    return redirect(
        url_for("sharing.birthday_sharing")
    )


# -------------------------------------------------
# CANCEL SCHEDULE
# -------------------------------------------------

@sharing_bp.route(
    "/sharing/schedule/<int:schedule_id>/cancel",
    methods=["POST"]
)
def cancel_sharing_schedule(schedule_id):

    conn = get_connection()

    try:
        schedule = conn.execute("""
            SELECT *
            FROM sharing_schedules
            WHERE id = ?
        """, (schedule_id,)).fetchone()

        if not schedule:
            flash(
                "Schedule not found.",
                "error"
            )

        elif schedule["status"] != "Scheduled":
            flash(
                "This schedule cannot be cancelled.",
                "error"
            )

        else:
            conn.execute("""
                UPDATE sharing_schedules
                SET status = 'Cancelled',
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (schedule_id,))

            if schedule["history_id"]:
                conn.execute("""
                    UPDATE sharing_history
                    SET status = 'Cancelled',
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                """, (schedule["history_id"],))

            conn.execute("""
                DELETE FROM sharing_schedule_notifications
                WHERE schedule_id = ?
            """, (schedule_id,))

            conn.commit()

            flash(
                "Sharing schedule cancelled.",
                "success"
            )

    finally:
        conn.close()

    return redirect(
        url_for("sharing.birthday_sharing")
    )


# -------------------------------------------------
# MARK SCHEDULE AS COMPLETED
# -------------------------------------------------

@sharing_bp.route(
    "/sharing/schedule/<int:schedule_id>/complete",
    methods=["POST"]
)
def complete_sharing_schedule(schedule_id):

    conn = get_connection()

    try:
        schedule = conn.execute("""
            SELECT *
            FROM sharing_schedules
            WHERE id = ?
        """, (schedule_id,)).fetchone()

        if not schedule:
            flash(
                "Schedule not found.",
                "error"
            )

        elif schedule["status"] != "Scheduled":
            flash(
                "This schedule is already completed or cancelled.",
                "error"
            )

        else:
            conn.execute("""
                UPDATE sharing_schedules
                SET status = 'Completed',
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (schedule_id,))

            if schedule["history_id"]:
                conn.execute("""
                    UPDATE sharing_history
                    SET status = 'Confirmed Shared',
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                """, (schedule["history_id"],))

            conn.execute("""
                DELETE FROM sharing_schedule_notifications
                WHERE schedule_id = ?
            """, (schedule_id,))

            conn.commit()

            flash(
                "Sharing marked as completed.",
                "success"
            )

    finally:
        conn.close()

    return redirect(
        url_for("sharing.birthday_sharing")
    )


# -------------------------------------------------
# DELETE INDIVIDUAL SHARING REMINDER
# -------------------------------------------------

@sharing_bp.route(
    "/sharing/reminder/<int:notification_id>/delete",
    methods=["POST"]
)
def delete_sharing_reminder(notification_id):

    conn = get_connection()

    try:
        reminder = conn.execute("""
            SELECT id
            FROM sharing_schedule_notifications
            WHERE id = ?
        """, (notification_id,)).fetchone()

        if not reminder:
            flash(
                "Reminder not found.",
                "error"
            )

        else:
            conn.execute("""
                DELETE FROM sharing_schedule_notifications
                WHERE id = ?
            """, (notification_id,))

            conn.commit()

            flash(
                "Reminder deleted successfully.",
                "success"
            )

    finally:
        conn.close()

    return redirect(
        url_for("sharing.birthday_sharing")
    )


# -------------------------------------------------
# DELETE SCHEDULE
# -------------------------------------------------

@sharing_bp.route(
    "/sharing/schedule/<int:schedule_id>/delete",
    methods=["POST"]
)
def delete_sharing_schedule(schedule_id):

    conn = get_connection()

    try:
        schedule = conn.execute("""
            SELECT *
            FROM sharing_schedules
            WHERE id = ?
        """, (schedule_id,)).fetchone()

        if not schedule:
            flash(
                "Schedule not found.",
                "error"
            )

        else:
            conn.execute("""
                DELETE FROM sharing_schedule_notifications
                WHERE schedule_id = ?
            """, (schedule_id,))

            conn.execute("""
                DELETE FROM sharing_schedules
                WHERE id = ?
            """, (schedule_id,))

            if schedule["history_id"]:
                conn.execute("""
                    UPDATE sharing_history
                    SET status = 'Cancelled',
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                """, (schedule["history_id"],))

            conn.commit()

            flash(
                "Schedule deleted successfully.",
                "success"
            )

    finally:
        conn.close()

    return redirect(
        url_for("sharing.birthday_sharing")
    )


# -------------------------------------------------
# DELETE SHARING HISTORY
# -------------------------------------------------

@sharing_bp.route(
    "/sharing/history/<int:history_id>/delete",
    methods=["POST"]
)
def delete_sharing_history(history_id):

    conn = get_connection()

    try:
        history = conn.execute("""
            SELECT *
            FROM sharing_history
            WHERE id = ?
        """, (history_id,)).fetchone()

        if not history:
            flash(
                "History record not found.",
                "error"
            )

        else:
            schedules = conn.execute("""
                SELECT id
                FROM sharing_schedules
                WHERE history_id = ?
            """, (history_id,)).fetchall()

            for schedule in schedules:
                conn.execute("""
                    DELETE FROM sharing_schedule_notifications
                    WHERE schedule_id = ?
                """, (schedule["id"],))

            conn.execute("""
                DELETE FROM sharing_schedules
                WHERE history_id = ?
            """, (history_id,))

            conn.execute("""
                DELETE FROM sharing_history
                WHERE id = ?
            """, (history_id,))

            conn.commit()

            flash(
                "Sharing history deleted successfully.",
                "success"
            )

    finally:
        conn.close()

    return redirect(
        url_for("sharing.birthday_sharing")
    )


# -------------------------------------------------
# WHATSAPP COMPATIBILITY ROUTE
# -------------------------------------------------

@sharing_bp.route("/share/whatsapp")
def share_whatsapp():

    message = request.args.get(
        "message", ""
    ).strip()

    if not message:

        flash(
            "There is no message to share.",
            "error"
        )

        return redirect(
            url_for("sharing.birthday_sharing")
        )

    return redirect(
        "https://wa.me/?text=" + quote(message)
    )