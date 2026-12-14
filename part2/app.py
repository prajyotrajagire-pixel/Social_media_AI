import os
import traceback
from datetime import datetime

from flask import (
    Flask, render_template, request, redirect,
    url_for, flash, send_from_directory, jsonify
)

from werkzeug.utils import secure_filename
from apscheduler.schedulers.background import BackgroundScheduler

from database import get_connection, create_table
from reminder import (
    check_reminders,
    get_notifications,
    dismiss_notification
)
from wish_generator import generate_birthday_wish
from post_generator import generate_person_poster
from poster_editor import (
    save_edited_poster,
    delete_saved_poster as delete_manifest_poster
)
from sharing import sharing_bp


# --------------------------------------------------
# FLASK CONFIGURATION
# --------------------------------------------------

app = Flask(__name__)
app.secret_key = "socialmediaai_birthday_secret_key"

# Register Birthday Sharing & Messaging module.
app.register_blueprint(sharing_bp)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

BIRTHDAY_PHOTO_FOLDER = os.path.join(
    BASE_DIR, "uploads", "friends_photos"
)

GENERATED_POST_FOLDER = os.path.join(
    BASE_DIR, "static", "generated_posts"
)

EDITED_POST_FOLDER = os.path.join(
    BASE_DIR, "static", "edited_posts"
)

STATIC_FOLDER = os.path.join(BASE_DIR, "static")

os.makedirs(BIRTHDAY_PHOTO_FOLDER, exist_ok=True)
os.makedirs(GENERATED_POST_FOLDER, exist_ok=True)
os.makedirs(EDITED_POST_FOLDER, exist_ok=True)

app.config["UPLOAD_FOLDER"] = BIRTHDAY_PHOTO_FOLDER

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}


# --------------------------------------------------
# DATABASE INITIALIZATION
# --------------------------------------------------

create_table()


def create_posters_table():

    conn = get_connection()

    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS saved_posters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                person_id INTEGER,
                person_name TEXT,
                poster_path TEXT NOT NULL UNIQUE,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.commit()

    finally:
        conn.close()


create_posters_table()


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def allowed_file(filename):

    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def get_birthday_by_id(person_id):

    conn = get_connection()

    try:
        return conn.execute(
            "SELECT * FROM birthdays WHERE id = ?",
            (person_id,)
        ).fetchone()

    finally:
        conn.close()


def get_photo_path(filename):

    if not filename:
        return None

    return os.path.join(
        BIRTHDAY_PHOTO_FOLDER,
        os.path.basename(filename)
    )


def normalize_poster_path(path):

    if not path:
        raise ValueError("Poster path is empty.")

    path = os.fspath(path).replace("\\", "/")

    if os.path.isabs(path):

        absolute_path = os.path.abspath(path)

        if os.path.commonpath(
            [STATIC_FOLDER, absolute_path]
        ) != STATIC_FOLDER:

            raise ValueError(
                "Poster must be inside the static folder."
            )

        relative_path = os.path.relpath(
            absolute_path,
            STATIC_FOLDER
        )

    else:

        path = path.lstrip("/")

        if path.startswith("static/"):
            path = path[len("static/"):]

        relative_path = path

    relative_path = relative_path.replace("\\", "/")

    absolute_path = os.path.abspath(
        os.path.join(STATIC_FOLDER, relative_path)
    )

    if os.path.commonpath(
        [STATIC_FOLDER, absolute_path]
    ) != STATIC_FOLDER:

        raise ValueError("Invalid poster location.")

    if not os.path.isfile(absolute_path):

        raise FileNotFoundError(
            f"Poster file not found: {relative_path}"
        )

    return relative_path


def save_poster_record(person_id, poster_path):

    relative_path = normalize_poster_path(poster_path)

    person = get_birthday_by_id(person_id)

    if not person:
        raise ValueError("Birthday record not found.")

    conn = get_connection()

    try:

        conn.execute("""
            INSERT OR IGNORE INTO saved_posters
            (person_id, person_name, poster_path)
            VALUES (?, ?, ?)
        """, (
            person_id,
            person["name"],
            relative_path
        ))

        conn.commit()

    finally:
        conn.close()

    return relative_path


def get_saved_posters():

    conn = get_connection()

    try:

        return conn.execute("""
            SELECT *
            FROM saved_posters
            ORDER BY id DESC
        """).fetchall()

    finally:
        conn.close()


def get_saved_poster_by_path(person_id, poster_path):

    conn = get_connection()

    try:

        return conn.execute("""
            SELECT *
            FROM saved_posters
            WHERE person_id = ?
            AND poster_path = ?
            LIMIT 1
        """, (
            person_id,
            poster_path
        )).fetchone()

    finally:
        conn.close()


def get_latest_saved_poster(person_id):

    conn = get_connection()

    try:

        return conn.execute("""
            SELECT *
            FROM saved_posters
            WHERE person_id = ?
            ORDER BY id DESC
            LIMIT 1
        """, (person_id,)).fetchone()

    finally:
        conn.close()


# --------------------------------------------------
# DASHBOARD
# --------------------------------------------------

@app.route("/")
def home():

    birthdays = []
    notifications = []
    saved_posters = []

    try:
        check_reminders()

    except Exception as error:
        print("REMINDER CHECK ERROR:", error)
        traceback.print_exc()

    try:

        conn = get_connection()

        birthdays = conn.execute(
            "SELECT * FROM birthdays ORDER BY name"
        ).fetchall()

        conn.close()

    except Exception as error:

        print("DASHBOARD DATABASE ERROR:", error)
        traceback.print_exc()

        flash(
            f"Unable to load birthdays: {error}",
            "error"
        )

    try:
        notifications = get_notifications() or []

    except Exception as error:

        print("NOTIFICATION ERROR:", error)
        traceback.print_exc()

    try:
        saved_posters = get_saved_posters()

    except Exception as error:

        print("SAVED POSTER ERROR:", error)
        traceback.print_exc()

    return render_template(
        "index.html",
        birthdays=birthdays,
        notifications=notifications,
        saved_posters=saved_posters
    )


# --------------------------------------------------
# ADD BIRTHDAY
# --------------------------------------------------

@app.route("/add", methods=["POST"])
def add_birthday():

    photo_filename = None

    try:

        name = request.form.get("name", "").strip()

        birthday = (
            request.form.get("birth_date")
            or request.form.get("birthday")
            or ""
        ).strip()

        relationship = request.form.get(
            "relationship", "Friend"
        ).strip() or "Friend"

        if not name or not birthday:

            flash(
                "Please enter name and birthday.",
                "error"
            )

            return redirect(url_for("home"))

        photo = request.files.get("photo")

        if photo and photo.filename:

            if not allowed_file(photo.filename):

                flash(
                    "Invalid photograph format.",
                    "error"
                )

                return redirect(url_for("home"))

            extension = secure_filename(
                photo.filename
            ).rsplit(".", 1)[1].lower()

            photo_filename = (
                f"birthday_{datetime.now().strftime('%Y%m%d%H%M%S%f')}.{extension}"
            )

            photo.save(
                os.path.join(
                    BIRTHDAY_PHOTO_FOLDER,
                    photo_filename
                )
            )

        conn = get_connection()

        try:

            columns = {
                row["name"]
                for row in conn.execute(
                    "PRAGMA table_info(birthdays)"
                ).fetchall()
            }

            fields = ["name", "birthday"]
            values = [name, birthday]

            if "birth_date" in columns:
                fields.append("birth_date")
                values.append(birthday)

            if "relationship" in columns:
                fields.append("relationship")
                values.append(relationship)

            if "photo" in columns:
                fields.append("photo")
                values.append(photo_filename)

            placeholders = ", ".join(
                ["?"] * len(fields)
            )

            conn.execute(
                f"""
                INSERT INTO birthdays ({", ".join(fields)})
                VALUES ({placeholders})
                """,
                values
            )

            conn.commit()

        finally:
            conn.close()

        flash(
            f"Birthday for {name} added successfully!",
            "success"
        )

    except Exception as error:

        print("ADD BIRTHDAY ERROR:", error)
        traceback.print_exc()

        if photo_filename:

            path = get_photo_path(photo_filename)

            if path and os.path.exists(path):
                os.remove(path)

        flash(
            f"Unable to add birthday: {error}",
            "error"
        )

    return redirect(url_for("home"))


# --------------------------------------------------
# EDIT BIRTHDAY
# --------------------------------------------------

@app.route("/edit/<int:id>", methods=["GET", "POST"])
def edit_birthday(id):

    person = get_birthday_by_id(id)

    if not person:

        flash(
            "Birthday record not found.",
            "error"
        )

        return redirect(url_for("home"))

    if request.method == "POST":

        new_photo_filename = None

        try:

            name = request.form.get("name", "").strip()

            birthday = (
                request.form.get("birth_date")
                or request.form.get("birthday")
                or ""
            ).strip()

            relationship = request.form.get(
                "relationship", "Friend"
            ).strip() or "Friend"

            if not name or not birthday:

                flash(
                    "Name and birthday are required.",
                    "error"
                )

                return redirect(
                    url_for("edit_birthday", id=id)
                )

            photo_filename = person["photo"]

            photo = request.files.get("photo")

            if photo and photo.filename:

                if not allowed_file(photo.filename):

                    flash(
                        "Invalid photograph format.",
                        "error"
                    )

                    return redirect(
                        url_for("edit_birthday", id=id)
                    )

                extension = secure_filename(
                    photo.filename
                ).rsplit(".", 1)[1].lower()

                new_photo_filename = (
                    f"birthday_{datetime.now().strftime('%Y%m%d%H%M%S%f')}.{extension}"
                )

                photo.save(
                    os.path.join(
                        BIRTHDAY_PHOTO_FOLDER,
                        new_photo_filename
                    )
                )

                photo_filename = new_photo_filename

            conn = get_connection()

            try:

                columns = {
                    row["name"]
                    for row in conn.execute(
                        "PRAGMA table_info(birthdays)"
                    ).fetchall()
                }

                updates = ["name = ?", "birthday = ?"]
                values = [name, birthday]

                if "birth_date" in columns:
                    updates.append("birth_date = ?")
                    values.append(birthday)

                if "relationship" in columns:
                    updates.append("relationship = ?")
                    values.append(relationship)

                if "photo" in columns:
                    updates.append("photo = ?")
                    values.append(photo_filename)

                values.append(id)

                conn.execute(
                    f"""
                    UPDATE birthdays
                    SET {", ".join(updates)}
                    WHERE id = ?
                    """,
                    values
                )

                conn.commit()

            finally:
                conn.close()

            if new_photo_filename and person["photo"]:

                old_path = get_photo_path(person["photo"])

                if old_path and os.path.exists(old_path):
                    os.remove(old_path)

            flash(
                "Birthday updated successfully!",
                "success"
            )

            return redirect(url_for("home"))

        except Exception as error:

            print("EDIT BIRTHDAY ERROR:", error)
            traceback.print_exc()

            if new_photo_filename:

                new_path = get_photo_path(
                    new_photo_filename
                )

                if new_path and os.path.exists(new_path):
                    os.remove(new_path)

            flash(
                f"Unable to update birthday: {error}",
                "error"
            )

    return render_template(
        "edit.html",
        person=person
    )


# --------------------------------------------------
# DELETE BIRTHDAY
# --------------------------------------------------

@app.route("/delete/<int:id>", methods=["GET", "POST"])
def delete_birthday(id):

    try:

        person = get_birthday_by_id(id)

        if not person:

            flash(
                "Birthday record not found.",
                "error"
            )

            return redirect(url_for("home"))

        conn = get_connection()

        try:

            conn.execute(
                "DELETE FROM birthdays WHERE id = ?",
                (id,)
            )

            conn.commit()

        finally:
            conn.close()

        if person["photo"]:

            photo_path = get_photo_path(
                person["photo"]
            )

            if photo_path and os.path.exists(photo_path):
                os.remove(photo_path)

        flash(
            "Birthday record deleted successfully.",
            "success"
        )

    except Exception as error:

        print("DELETE BIRTHDAY ERROR:", error)
        traceback.print_exc()

        flash(
            f"Unable to delete birthday: {error}",
            "error"
        )

    return redirect(url_for("home"))


# --------------------------------------------------
# VIEW PHOTOGRAPH
# --------------------------------------------------

@app.route("/photos/<filename>")
def show_photo(filename):

    filename = secure_filename(filename)

    return render_template(
        "photo_view.html",
        filename=filename
    )


@app.route("/photo-file/<filename>")
def photo_file(filename):

    filename = secure_filename(filename)

    return send_from_directory(
        BIRTHDAY_PHOTO_FOLDER,
        filename
    )


# --------------------------------------------------
# REMOVE REMINDER
# --------------------------------------------------

# --------------------------------------------------
# REMOVE REMINDER
# --------------------------------------------------

@app.route(
    "/delete-reminder/<int:notification_id>",
    methods=["GET", "POST"]
)
def delete_reminder(notification_id):

    try:

        removed = dismiss_notification(notification_id)

        if removed:

            flash(
                "Reminder removed successfully.",
                "success"
            )

        else:

            flash(
                "Reminder was not found.",
                "error"
            )

    except Exception as error:

        print("REMOVE REMINDER ERROR:", error)
        traceback.print_exc()

        flash(
            f"Unable to remove reminder: {error}",
            "error"
        )

    return redirect(url_for("home"))

# --------------------------------------------------
# AI WISH GENERATOR
# --------------------------------------------------

@app.route("/wish-generator")
def wish_generator():

    return render_template("wish_generator.html")


@app.route("/generate-wish", methods=["POST"])
def generate_wish():

    name = request.form.get(
        "friend_name",
        request.form.get("name", "")
    ).strip()

    relationship = request.form.get(
        "relationship", "Special person"
    ).strip()

    tone = request.form.get(
        "tone", "Heartfelt"
    )

    platforms = request.form.getlist("platforms")

    if not platforms:

        old_platform = request.form.get("platform")

        if old_platform:
            platforms = [old_platform]

    form_data = {
        "friend_name": name,
        "relationship": relationship,
        "tone": tone,
        "platforms": platforms
    }

    if not name or not platforms:

        return render_template(
            "wish_generator.html",
            error="Enter a name and select at least one platform.",
            form_data=form_data
        )

    try:

        wishes = {}

        for platform in platforms:

            wishes[platform] = generate_birthday_wish(
                name,
                relationship,
                tone,
                platform
            )

        return render_template(
            "wish.html",
            name=name,
            relationship=relationship,
            tone=tone,
            wishes=wishes
        )

    except Exception as error:

        print("WISH GENERATION ERROR:", error)
        traceback.print_exc()

        return render_template(
            "wish_generator.html",
            error=f"Unable to generate wishes: {error}",
            form_data=form_data
        )


# --------------------------------------------------
# GENERATE BIRTHDAY POSTER
# --------------------------------------------------

@app.route("/generate-poster/<int:person_id>")
def generate_poster(person_id):

    try:

        person = get_birthday_by_id(person_id)

        if not person:
            raise ValueError("Birthday record not found.")

        poster = generate_person_poster(person_id)

        poster = save_poster_record(
            person_id,
            poster
        )

        photo_filename = person["photo"]

        photo_url = None

        if photo_filename:

            photo_url = url_for(
                "photo_file",
                filename=os.path.basename(photo_filename)
            )

        return render_template(
            "poster_preview.html",
            poster=poster,
            person_id=person_id,
            name=person["name"],
            photo_url=photo_url,
            back_url=url_for("home")
        )

    except Exception as error:

        print("POSTER GENERATION ERROR:", error)
        traceback.print_exc()

        flash(
            f"Unable to generate poster: {error}",
            "error"
        )

        return redirect(url_for("home"))


# --------------------------------------------------
# OPEN POSTER EDITOR
# --------------------------------------------------

@app.route("/edit-poster/<int:person_id>")
def edit_poster(person_id):

    try:

        person = get_birthday_by_id(person_id)

        if not person:
            raise ValueError("Birthday record not found.")

        requested_poster = request.args.get(
            "poster", ""
        ).strip()

        saved_record = None

        if requested_poster:

            original_poster = normalize_poster_path(
                requested_poster
            )

            saved_record = get_saved_poster_by_path(
                person_id,
                original_poster
            )

        else:

            saved_record = get_latest_saved_poster(
                person_id
            )

            if not saved_record:

                raise ValueError(
                    "Original poster was not found. Please generate it again."
                )

            original_poster = normalize_poster_path(
                saved_record["poster_path"]
            )

        if not saved_record:

            raise ValueError(
                "This poster is not registered in Saved Posters. "
                "Please open it from the Dashboard."
            )

        poster_record_id = saved_record["id"]

        photo_filename = person["photo"]
        photo_url = None

        if photo_filename:

            photo_path = get_photo_path(
                photo_filename
            )

            if not photo_path or not os.path.isfile(photo_path):

                raise FileNotFoundError(
                    "Birthday photograph not found."
                )

            photo_url = url_for(
                "photo_file",
                filename=os.path.basename(photo_filename)
            )

        original_poster_url = url_for(
            "static",
            filename=original_poster
        )

        wish = ""

        return render_template(
            "poster_editor.html",
            person_id=person_id,
            poster_record_id=poster_record_id,
            name=person["name"],
            wish=wish,
            photo_url=photo_url,
            original_poster=original_poster,
            original_poster_url=original_poster_url
        )

    except Exception as error:

        print("POSTER EDITOR ERROR:", error)
        traceback.print_exc()

        flash(
            f"Unable to open poster editor: {error}",
            "error"
        )

        return redirect(url_for("home"))


# --------------------------------------------------
# SAVE EDITED POSTER
# --------------------------------------------------

@app.route("/save-edited-poster", methods=["POST"])
def save_edited_poster_route():

    saved_poster = None

    try:

        data = request.get_json(silent=True) or {}

        image_data = data.get("image")
        person_id = data.get("person_id")
        poster_record_id = data.get("poster_record_id")

        if not person_id:

            return jsonify({
                "error": "Birthday record ID is missing."
            }), 400

        person = get_birthday_by_id(person_id)

        if not person:

            return jsonify({
                "error": "Birthday record not found."
            }), 404

        old_poster_path = None

        # Verify that the record being edited belongs to this person.
        if poster_record_id is not None:

            try:
                poster_record_id = int(poster_record_id)
            except (TypeError, ValueError):

                return jsonify({
                    "error": "Invalid saved poster ID."
                }), 400

            conn = get_connection()

            try:

                existing_record = conn.execute("""
                    SELECT *
                    FROM saved_posters
                    WHERE id = ?
                    AND person_id = ?
                """, (
                    poster_record_id,
                    person_id
                )).fetchone()

            finally:
                conn.close()

            if not existing_record:

                return jsonify({
                    "error": "The saved poster record was not found. "
                             "Please reopen the poster from the Dashboard."
                }), 404

            old_poster_path = existing_record["poster_path"]

        # Save the new image and its editable composition.
        saved_poster = save_edited_poster(
            image_data,
            person_id=person_id,
            name=data.get("name") or person["name"]
        )

        relative_path = os.path.join(
            "edited_posts",
            os.path.basename(saved_poster["filename"])
        ).replace("\\", "/")

        relative_path = normalize_poster_path(
            relative_path
        )

        conn = get_connection()

        try:

            if poster_record_id is not None:

                # Update the existing Dashboard record.
                conn.execute("""
                    UPDATE saved_posters
                    SET poster_path = ?,
                        person_name = ?
                    WHERE id = ?
                    AND person_id = ?
                """, (
                    relative_path,
                    person["name"],
                    poster_record_id,
                    person_id
                ))

                if conn.total_changes == 0:

                    raise ValueError(
                        "Unable to update the existing saved poster."
                    )

                saved_record_id = poster_record_id

            else:

                # Backward compatibility for a new editor session.
                cursor = conn.execute("""
                    INSERT INTO saved_posters
                    (person_id, person_name, poster_path)
                    VALUES (?, ?, ?)
                """, (
                    person_id,
                    person["name"],
                    relative_path
                ))

                saved_record_id = cursor.lastrowid

            conn.commit()

        finally:
            conn.close()

        # The new poster is now safely saved in SQLite.
        # Remove the old manifest item only when it is an edited poster.
        if old_poster_path:

            old_filename = os.path.basename(
                old_poster_path
            )

            try:

                from poster_editor import load_posters

                manifest_posters = load_posters()

                old_manifest = next(
                    (
                        item for item in manifest_posters
                        if os.path.basename(
                            item.get("filename", "")
                        ) == old_filename
                    ),
                    None
                )

                if old_manifest:

                    delete_manifest_poster(
                        old_manifest["id"]
                    )

            except Exception as cleanup_error:

                print(
                    "OLD POSTER CLEANUP WARNING:",
                    cleanup_error
                )

        return jsonify({
            "success": True,
            "message": "Poster updated successfully.",
            "poster": relative_path,
            "poster_url": url_for(
                "static",
                filename=relative_path
            ),
            "saved_poster_id": saved_poster["id"],
            "poster_record_id": saved_record_id
        })

    except Exception as error:

        print("SAVE POSTER ERROR:", error)
        traceback.print_exc()

        # If saving failed after creating a manifest item,
        # remove that incomplete new poster.
        if saved_poster:

            try:
                delete_manifest_poster(
                    saved_poster["id"]
                )
            except Exception:
                traceback.print_exc()

        return jsonify({
            "error": str(error)
        }), 500


# --------------------------------------------------
# DELETE SAVED POSTER
# --------------------------------------------------

@app.route(
    "/delete-saved-poster/<int:poster_id>",
    methods=["POST"]
)
def delete_saved_poster(poster_id):

    try:

        conn = get_connection()

        try:

            poster = conn.execute(
                "SELECT * FROM saved_posters WHERE id = ?",
                (poster_id,)
            ).fetchone()

            if not poster:

                flash(
                    "Saved poster not found.",
                    "error"
                )

                return redirect(url_for("home"))

            relative_path = poster["poster_path"]

            absolute_path = os.path.abspath(
                os.path.join(
                    STATIC_FOLDER,
                    relative_path
                )
            )

            if os.path.commonpath(
                [STATIC_FOLDER, absolute_path]
            ) != STATIC_FOLDER:

                raise ValueError(
                    "Invalid poster location."
                )

            conn.execute(
                "DELETE FROM saved_posters WHERE id = ?",
                (poster_id,)
            )

            conn.commit()

        finally:
            conn.close()

        edited_filename = os.path.basename(
            absolute_path
        )

        manifest_posters = []

        try:

            from poster_editor import load_posters

            manifest_posters = load_posters()

        except Exception:
            manifest_posters = []

        matching_manifest = next(
            (
                item for item in manifest_posters
                if os.path.basename(
                    item.get("filename", "")
                ) == edited_filename
            ),
            None
        )

        if matching_manifest:

            delete_manifest_poster(
                matching_manifest["id"]
            )

        elif os.path.isfile(absolute_path):

            os.remove(absolute_path)

        flash(
            "Poster deleted successfully.",
            "success"
        )

    except Exception as error:

        print("DELETE SAVED POSTER ERROR:", error)
        traceback.print_exc()

        flash(
            f"Unable to delete poster: {error}",
            "error"
        )

    return redirect(url_for("home"))


# --------------------------------------------------
# REMINDER SCHEDULER
# --------------------------------------------------

scheduler = BackgroundScheduler(
    timezone="Asia/Kolkata"
)

scheduler.add_job(
    func=check_reminders,
    trigger="cron",
    hour=9,
    minute=0,
    id="birthday_reminder_job",
    replace_existing=True
)

if not scheduler.running:
    scheduler.start()


# --------------------------------------------------
# RUN APPLICATION
# --------------------------------------------------

if __name__ == "__main__":

    try:

        print("-----------------------------------")
        print(" SOCIAL MEDIA AUTOMATION")
        print(" BIRTHDAY AUTOMATION MODULE")
        print("-----------------------------------")
        print("Server starting...")
        print("Open http://127.0.0.1:5000")
        print("-----------------------------------")

        app.run(
            debug=True,
            use_reloader=False
        )

    finally:

        if scheduler.running:
            scheduler.shutdown()