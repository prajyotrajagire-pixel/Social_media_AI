import os
import json
import uuid
import base64
import binascii
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

OUTPUT_FOLDER = os.path.join(
    BASE_DIR,
    "static",
    "edited_posts"
)

DATA_FOLDER = os.path.join(
    BASE_DIR,
    "data"
)

MANIFEST_FILE = os.path.join(
    DATA_FOLDER,
    "saved_posters.json"
)

MAX_IMAGE_BYTES = 15 * 1024 * 1024
MAX_COMPOSITION_BYTES = 20 * 1024 * 1024

os.makedirs(OUTPUT_FOLDER, exist_ok=True)
os.makedirs(DATA_FOLDER, exist_ok=True)


# --------------------------------------------------
# MANIFEST MANAGEMENT
# --------------------------------------------------

def load_posters():
    """Load saved poster records from the JSON manifest."""

    if not os.path.isfile(MANIFEST_FILE):
        return []

    try:
        with open(
            MANIFEST_FILE,
            "r",
            encoding="utf-8"
        ) as file:

            data = json.load(file)

        return data if isinstance(data, list) else []

    except (OSError, json.JSONDecodeError):
        return []


def save_manifest(posters):
    """Save manifest safely using an atomic replacement."""

    os.makedirs(DATA_FOLDER, exist_ok=True)

    temp_path = MANIFEST_FILE + ".tmp"

    with open(
        temp_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            posters,
            file,
            ensure_ascii=False,
            indent=2
        )

    os.replace(temp_path, MANIFEST_FILE)


def remove_manifest_poster_by_filename(filename):
    """
    Remove a manifest entry using its poster filename.

    This does not delete the actual poster image.
    """

    if not filename:
        return False

    filename = os.path.basename(filename)

    posters = load_posters()

    updated_posters = [
        poster
        for poster in posters
        if os.path.basename(
            str(poster.get("filename", ""))
        ) != filename
    ]

    if len(updated_posters) == len(posters):
        return False

    save_manifest(updated_posters)

    return True


# --------------------------------------------------
# IMAGE DATA VALIDATION
# --------------------------------------------------

def _extract_image(image_data):
    """Decode and validate a PNG or JPG data URL."""

    if not isinstance(image_data, str) or not image_data:
        raise ValueError(
            "Poster image data is missing."
        )

    if "," not in image_data:
        raise ValueError(
            "Invalid poster image data."
        )

    header, encoded = image_data.split(",", 1)

    header = header.lower()

    if "image/png" in header:
        extension = "png"

    elif (
        "image/jpeg" in header
        or "image/jpg" in header
    ):
        extension = "jpg"

    else:
        raise ValueError(
            "Only PNG and JPG poster images are supported."
        )

    try:
        raw = base64.b64decode(
            encoded,
            validate=True
        )

    except (binascii.Error, ValueError):
        raise ValueError(
            "Poster image data is not valid base64."
        )

    if not raw:
        raise ValueError(
            "Poster image is empty."
        )

    if len(raw) > MAX_IMAGE_BYTES:
        raise ValueError(
            "Poster image is too large. Maximum size is 15 MB."
        )

    # Validate the actual image signature.

    if extension == "png":

        if not raw.startswith(
            b"\x89PNG\r\n\x1a\n"
        ):
            raise ValueError(
                "The uploaded data is not a valid PNG image."
            )

    elif extension == "jpg":

        if not raw.startswith(b"\xff\xd8\xff"):
            raise ValueError(
                "The uploaded data is not a valid JPG image."
            )

    return raw, extension


# --------------------------------------------------
# COMPOSITION VALIDATION
# --------------------------------------------------

def _get_composition_from_request():
    """
    Read editable composition from the current Flask request.

    This keeps compatibility with the existing app.py call.
    """

    try:

        from flask import (
            has_request_context,
            request
        )

        if has_request_context():

            payload = request.get_json(
                silent=True
            ) or {}

            return payload.get("composition")

    except Exception:
        pass

    return None


def _validate_composition(composition):
    """Validate editable poster composition data."""

    if composition is None:
        return None

    if not isinstance(composition, dict):
        raise ValueError(
            "Editable composition must be a JSON object."
        )

    try:

        serialized = json.dumps(
            composition,
            ensure_ascii=False
        )

    except (TypeError, ValueError):
        raise ValueError(
            "Editable composition contains invalid data."
        )

    if (
        len(serialized.encode("utf-8"))
        > MAX_COMPOSITION_BYTES
    ):
        raise ValueError(
            "Editable composition is too large."
        )

    return composition


# --------------------------------------------------
# SAFE FILE WRITING
# --------------------------------------------------

def _write_file_atomically(file_path, data, binary=True):
    """
    Write a file using a temporary file.

    The final file is replaced only after writing succeeds.
    """

    temp_path = file_path + ".tmp"

    try:

        if binary:

            with open(temp_path, "wb") as file:
                file.write(data)

        else:

            with open(
                temp_path,
                "w",
                encoding="utf-8"
            ) as file:

                file.write(data)

        os.replace(
            temp_path,
            file_path
        )

    except Exception:

        if os.path.isfile(temp_path):
            os.remove(temp_path)

        raise


# --------------------------------------------------
# SAVE EDITED POSTER
# --------------------------------------------------

def save_edited_poster(
    image_data,
    person_id=None,
    name="Birthday",
    composition_data=None
):
    """
    Save an edited poster and its editable JSON composition.

    Existing app.py calls remain compatible.

    If composition_data is not provided, it is read
    automatically from the current Flask JSON request.
    """

    raw, extension = _extract_image(image_data)

    if composition_data is None:
        composition_data = _get_composition_from_request()

    composition_data = _validate_composition(
        composition_data
    )

    poster_id = uuid.uuid4().hex

    filename = f"edited_{poster_id}.{extension}"

    output_path = os.path.join(
        OUTPUT_FOLDER,
        filename
    )

    composition_filename = None

    composition_path = None

    try:

        # Save flattened poster image.

        _write_file_atomically(
            output_path,
            raw,
            binary=True
        )

        # Save editable composition separately.

        if composition_data is not None:

            composition_filename = (
                f"edited_{poster_id}.json"
            )

            composition_path = os.path.join(
                OUTPUT_FOLDER,
                composition_filename
            )

            composition_json = json.dumps(
                composition_data,
                ensure_ascii=False,
                indent=2
            )

            _write_file_atomically(
                composition_path,
                composition_json,
                binary=False
            )

        # Add poster information to manifest.

        posters = load_posters()

        poster = {
            "id": poster_id,

            "person_id": person_id,

            "name": str(
                name or "Birthday"
            ),

            "filename": filename,

            "composition_filename": (
                composition_filename
            ),

            "created_at": datetime.now().isoformat(
                timespec="seconds"
            )
        }

        posters.insert(0, poster)

        save_manifest(posters)

        return poster

    except Exception:

        # Clean up incomplete files if saving fails.

        if os.path.isfile(output_path):
            os.remove(output_path)

        if (
            composition_path
            and os.path.isfile(composition_path)
        ):
            os.remove(composition_path)

        raise


# --------------------------------------------------
# DELETE SAVED POSTER
# --------------------------------------------------

def delete_saved_poster(poster_id):
    """
    Delete an edited poster and its composition file.

    This function manages the JSON manifest.
    """

    posters = load_posters()

    match = next(
        (
            item
            for item in posters
            if str(item.get("id")) == str(poster_id)
        ),
        None
    )

    if not match:
        return False

    filename = os.path.basename(
        str(match.get("filename", ""))
    )

    if filename:

        image_path = os.path.abspath(
            os.path.join(
                OUTPUT_FOLDER,
                filename
            )
        )

        if (
            os.path.commonpath(
                [
                    os.path.abspath(OUTPUT_FOLDER),
                    image_path
                ]
            )
            == os.path.abspath(OUTPUT_FOLDER)
            and os.path.isfile(image_path)
        ):

            os.remove(image_path)

    composition_filename = os.path.basename(
        str(
            match.get(
                "composition_filename",
                ""
            )
        )
    )

    if composition_filename:

        composition_path = os.path.abspath(
            os.path.join(
                OUTPUT_FOLDER,
                composition_filename
            )
        )

        if (
            os.path.commonpath(
                [
                    os.path.abspath(OUTPUT_FOLDER),
                    composition_path
                ]
            )
            == os.path.abspath(OUTPUT_FOLDER)
            and os.path.isfile(composition_path)
        ):

            os.remove(composition_path)

    else:

        # Compatibility with older manifest entries.

        stem = os.path.splitext(filename)[0]

        possible_path = os.path.join(
            OUTPUT_FOLDER,
            stem + ".json"
        )

        if os.path.isfile(possible_path):
            os.remove(possible_path)

    updated_posters = [
        item
        for item in posters
        if str(item.get("id")) != str(poster_id)
    ]

    save_manifest(updated_posters)

    return True


# --------------------------------------------------
# GET SAVED POSTERS
# --------------------------------------------------

def get_saved_posters():
    """Return all posters stored in the editor manifest."""

    return load_posters()