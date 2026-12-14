import os
import uuid
import json
from PIL import Image, ImageDraw, ImageFont, ImageOps

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_FOLDER = os.path.join(BASE_DIR, "static", "generated_posts")
os.makedirs(OUTPUT_FOLDER, exist_ok=True)


def get_font(size, emoji=False):
    paths = (
        ["C:/Windows/Fonts/seguiemj.ttf", "C:/Windows/Fonts/arial.ttf"]
        if emoji else
        ["C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/segoeui.ttf"]
    )

    for path in paths:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass

    return ImageFont.load_default()


def _text_width(draw, text, font):
    box = draw.textbbox((0, 0), text, font=font)
    return box[2] - box[0]


def _wrap_text(draw, text, font, max_width):
    lines = []

    for paragraph in str(text).splitlines() or [""]:
        words = paragraph.split()

        if not words:
            lines.append("")
            continue

        current = ""

        for word in words:
            candidate = f"{current} {word}".strip()

            if current and _text_width(draw, candidate, font) > max_width:
                lines.append(current)
                current = word
            else:
                current = candidate

        if current:
            lines.append(current)

    return lines


def _draw_centered_text(draw, xy, text, font, fill):
    try:
        draw.text(
            xy,
            text,
            font=font,
            fill=fill,
            anchor="mm",
            embedded_color=True
        )
    except (TypeError, ValueError):
        draw.text(
            xy,
            text,
            font=font,
            fill=fill,
            anchor="mm"
        )


def _gradient_background(size, top, bottom):
    width, height = size

    image = Image.new("RGB", size)
    pixels = image.load()

    for y in range(height):
        ratio = y / max(1, height - 1)

        color = tuple(
            int(top[i] * (1 - ratio) + bottom[i] * ratio)
            for i in range(3)
        )

        for x in range(width):
            pixels[x, y] = color

    return image


def _draw_rounded_photo(canvas, photo_path, box, radius=35):
    x, y, width, height = box

    if not photo_path or not os.path.exists(photo_path):
        return False

    try:
        with Image.open(photo_path) as source:

            photo = ImageOps.exif_transpose(source).convert("RGB")

            photo = ImageOps.fit(
                photo,
                (width, height),
                method=Image.Resampling.LANCZOS,
                centering=(0.5, 0.5)
            )

        mask = Image.new("L", (width, height), 0)

        ImageDraw.Draw(mask).rounded_rectangle(
            (0, 0, width - 1, height - 1),
            radius=radius,
            fill=255
        )

        canvas.paste(photo, (x, y), mask)

        return True

    except Exception as error:
        print("Photo processing error:", error)
        return False


def create_birthday_poster(photo_path, name, wish):

    """
    Creates the birthday poster PNG and its editable JSON composition.

    Returns a path relative to static/.
    """

    width = 1080
    height = 1350

    name = str(name or "Special Person").strip() or "Special Person"

    wish = str(wish or "").strip() or (
        "Wishing you happiness, success and beautiful memories!"
    )

    filename = f"birthday_{uuid.uuid4().hex}.png"

    output_path = os.path.join(
        OUTPUT_FOLDER,
        filename
    )

    composition_path = os.path.splitext(output_path)[0] + ".json"

    # ---------------------------------
    # EDITABLE POSTER COMPOSITION
    # ---------------------------------

    composition = {

        "version": 1,

        "width": width,

        "height": height,

        "background": {
            "type": "gradient",
            "top": "#efe1ff",
            "bottom": "#ffe1ef"
        },

        "photo": {
            "x": 140,
            "y": 220,
            "width": 800,
            "height": 650,
            "radius": 35,
            "border": "#ffffff",
            "border_width": 12,
            "source": "uploaded"
        },

        "texts": [

            {
                "id": "birthday_heading",
                "text": "🎉 HAPPY BIRTHDAY 🎂",
                "x": 540,
                "y": 59,
                "font_size": 48,
                "font_family": "Segoe UI Emoji",
                "color": "#7138a8",
                "align": "center",
                "bold": True,
                "italic": False,
                "rotation": 0,
                "line_spacing": 1.15,
                "letter_spacing": 0,
                "max_width": 1000
            },

            {
                "id": "birthday_subheading",
                "text": "A SPECIAL DAY FOR YOU!",
                "x": 540,
                "y": 144,
                "font_size": 38,
                "font_family": "Arial",
                "color": "#70419a",
                "align": "center",
                "bold": False,
                "italic": False,
                "rotation": 0,
                "line_spacing": 1.15,
                "letter_spacing": 0,
                "max_width": 1000
            },

            {
                "id": "person_name",
                "text": name,
                "x": 540,
                "y": 947,
                "font_size": 64,
                "font_family": "Arial",
                "color": "#7138a8",
                "align": "center",
                "bold": False,
                "italic": False,
                "rotation": 0,
                "line_spacing": 1.15,
                "letter_spacing": 0,
                "max_width": 980
            },

            {
                "id": "birthday_wish",
                "text": wish,
                "x": 540,
                "y": 1120,
                "font_size": 35,
                "font_family": "Segoe UI Emoji",
                "color": "#49345d",
                "align": "center",
                "bold": False,
                "italic": False,
                "rotation": 0,
                "line_spacing": 1.35,
                "letter_spacing": 0,
                "max_width": 900,
                "max_lines": 5
            },

            {
                "id": "footer",
                "text": "💖 Made with love 💖",
                "x": 540,
                "y": 1285,
                "font_size": 30,
                "font_family": "Segoe UI Emoji",
                "color": "#a33c87",
                "align": "center",
                "bold": False,
                "italic": False,
                "rotation": 0,
                "line_spacing": 1.15,
                "letter_spacing": 0,
                "max_width": 700
            }

        ],

        "divider": {
            "x": 300,
            "y": 1000,
            "width": 480,
            "height": 7,
            "radius": 5,
            "color": "#d59acd"
        }

    }

    # ---------------------------------
    # CREATE BACKGROUND
    # ---------------------------------

    poster = _gradient_background(
        (width, height),
        (239, 225, 255),
        (255, 225, 239)
    )

    draw = ImageDraw.Draw(poster)

    # ---------------------------------
    # ADD PHOTOGRAPH
    # ---------------------------------

    photo = composition["photo"]

    has_photo = _draw_rounded_photo(
        poster,
        photo_path,
        (
            photo["x"],
            photo["y"],
            photo["width"],
            photo["height"]
        ),
        photo["radius"]
    )

    if has_photo:

        draw.rounded_rectangle(
            (
                photo["x"] - 7,
                photo["y"] - 7,
                photo["x"] + photo["width"] + 7,
                photo["y"] + photo["height"] + 7
            ),
            radius=40,
            outline="#ffffff",
            width=12
        )

    else:

        draw.rounded_rectangle(
            (
                photo["x"],
                photo["y"],
                photo["x"] + photo["width"],
                photo["y"] + photo["height"]
            ),
            radius=35,
            fill="#e4d3f5"
        )

        _draw_centered_text(
            draw,
            (540, 545),
            "🎂 Birthday Celebration 🎂",
            get_font(38, emoji=True),
            "#70419a"
        )

    # ---------------------------------
    # ADD DIVIDER
    # ---------------------------------

    divider = composition["divider"]

    draw.rounded_rectangle(
        (
            divider["x"],
            divider["y"],
            divider["x"] + divider["width"],
            divider["y"] + divider["height"]
        ),
        radius=divider["radius"],
        fill=divider["color"]
    )

    # ---------------------------------
    # ADD TEXT LAYERS
    # ---------------------------------

    for item in composition["texts"]:

        font_size = item["font_size"]

        font = get_font(
            font_size,
            emoji=("Emoji" in item["font_family"])
        )

        max_width = item["max_width"]

        lines = _wrap_text(
            draw,
            item["text"],
            font,
            max_width
        )

        if item.get("max_lines"):
            lines = lines[:item["max_lines"]]

        line_height = int(
            font_size * item.get("line_spacing", 1.15)
        )

        total_height = len(lines) * line_height

        start_y = item["y"] - total_height // 2

        for index, line in enumerate(lines):

            _draw_centered_text(
                draw,
                (
                    item["x"],
                    start_y + index * line_height + line_height // 2
                ),
                line,
                font,
                item["color"]
            )

    # ---------------------------------
    # SAVE POSTER
    # ---------------------------------

    poster.save(
        output_path,
        format="PNG"
    )

    # ---------------------------------
    # SAVE EDITABLE COMPOSITION
    # ---------------------------------

    composition["photo"]["has_photo"] = bool(
        photo_path and os.path.exists(photo_path)
    )

    with open(
        composition_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            composition,
            file,
            ensure_ascii=False,
            indent=2
        )

    return os.path.join(
        "generated_posts",
        filename
    ).replace("\\", "/")