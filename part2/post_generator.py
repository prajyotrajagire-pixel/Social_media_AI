import os

from database import get_connection
from image_processor import create_birthday_poster
from wish_generator import generate_birthday_wish


def generate_person_poster(person_id):

    # Get birthday details from database
    conn = get_connection()

    try:
        person = conn.execute(
            "SELECT * FROM birthdays WHERE id = ?",
            (person_id,)
        ).fetchone()

    finally:
        conn.close()

    if not person:
        raise ValueError("Birthday record not found.")

    # Get person's name
    name = person["name"]

    # Get uploaded photograph
    photo_path = None

    if person["photo"]:

        photo_filename = os.path.basename(person["photo"])

        photo_path = os.path.join(
            "uploads",
            "friends_photos",
            photo_filename
        )

        if not os.path.exists(photo_path):
            raise FileNotFoundError(
                "The saved birthday photograph could not be found."
            )

    # Generate AI birthday wish
    wish = generate_birthday_wish(
        name,
        "Special person",
        "Heartfelt",
        "Instagram"
    )

    if not wish:
        raise ValueError("AI could not generate the birthday wish.")

    # Create poster using photograph, name and AI wish
    poster_path = create_birthday_poster(
        photo_path,
        name,
        wish
    )

    return poster_path