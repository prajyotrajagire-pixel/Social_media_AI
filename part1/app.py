import os
import json
import requests
import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from flask import session, redirect
from dotenv import load_dotenv

from database import save_social_account
from publishers.publisher_manager import publish_to_selected_platforms
from flask import (
    Flask,
    render_template,
    request,
    jsonify,
    send_from_directory
)
from werkzeug.utils import secure_filename
from account_manager import get_connected_accounts, update_account_status

from database import (
    create_database,
    add_post,
    get_posts,
    update_engagement
)

from ai_generator import generate_content


app = Flask(__name__)
load_dotenv()

app.secret_key = os.getenv("FLASK_SECRET_KEY")

if not app.secret_key:
    raise ValueError("FLASK_SECRET_KEY is missing in .env")


# =========================================================
# DATABASE
# =========================================================

create_database()


# =========================================================
# HOME
# =========================================================

@app.route("/")
def home():
    return render_template("index.html")
@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    upload_folder = os.path.abspath("uploads")

    return send_from_directory(
        upload_folder,
        filename
    )


# =========================================================
# GENERATOR PAGE
# =========================================================

@app.route("/generator")
def generator():
    return render_template("generator.html")


# =========================================================
# ANALYTICS PAGE
# =========================================================

@app.route("/analytics")
def analytics():

    posts = get_posts()

    total_posts = len(posts)

    total_likes = sum(post[3] for post in posts)
    total_comments = sum(post[4] for post in posts)
    total_shares = sum(post[5] for post in posts)

    if total_posts > 0:

        engagement = (
            total_likes +
            total_comments +
            total_shares
        ) / total_posts

    else:

        engagement = 0

    # Temporary value.
    # Later we can calculate this automatically.
    best_time = "7:00 PM"

    return render_template(
        "analytics.html",
        total_posts=total_posts,
        total_likes=total_likes,
        total_comments=total_comments,
        total_shares=total_shares,
        engagement=round(engagement, 2),
        best_time=best_time,
        posts=posts
    )


# =========================================================
# SCHEDULER PAGE
# =========================================================

@app.route("/scheduler")
def scheduler():
    return render_template("scheduler.html")


# =========================================================
# SCHEDULE POST
# =========================================================

@app.route("/schedule", methods=["POST"])
def schedule():

    data = request.get_json()

    post = data.get("post", "")
    schedule_time = data.get("schedule_time", "")

    if not post:
        return jsonify({
            "error": "Please enter post content."
        }), 400

    if not schedule_time:
        return jsonify({
            "error": "Please select a schedule time."
        }), 400

    add_post(
        post,
        schedule_time
    )

    return jsonify({
        "success": True,
        "message": "✅ Post scheduled and saved successfully!"
    })


# =========================================================
# UPDATE ENGAGEMENT
# =========================================================

@app.route("/update-engagement", methods=["POST"])
def update_engagement_data():

    data = request.get_json()

    post_id = data.get("post_id")

    likes = int(
        data.get("likes", 0)
    )

    comments = int(
        data.get("comments", 0)
    )

    shares = int(
        data.get("shares", 0)
    )

    update_engagement(
        post_id,
        likes,
        comments,
        shares
    )

    return jsonify({
        "success": True,
        "message": "✅ Engagement data updated successfully!"
    })
@app.route("/generate", methods=["POST"])
def generate():

    user_request = request.form.get("topic", "").strip()

    platforms_text = request.form.get("platforms", "[]")

    try:
        platforms = json.loads(platforms_text)
    except:
        platforms = []

    content_type = request.form.get("content_type", "post")
    publish_mode = request.form.get("publish_mode", "now")
    schedule_date = request.form.get("schedule_date", "")
    schedule_time = request.form.get("schedule_time", "")

    if not user_request:
        return jsonify({
            "success": False,
            "error": "Please enter your request."
        }), 400

    if not platforms:
        return jsonify({
            "success": False,
            "error": "Please select at least one platform."
        }), 400

    # Handle uploaded media
    media_path = None

    if "media" in request.files:

        media = request.files["media"]

        if media and media.filename:

            filename = secure_filename(media.filename)

            upload_folder = "uploads"

            os.makedirs(upload_folder, exist_ok=True)

            media_path = os.path.join(
                upload_folder,
                filename
            )

            media.save(media_path)

    try:

        results = generate_content(
            user_request,
            platforms
        )

        return jsonify({
            "success": True,
            "content": results,
            "content_type": content_type,
            "publish_mode": publish_mode,
            "schedule_date": schedule_date,
            "schedule_time": schedule_time,
            "media_path": media_path
        })

    except Exception as e:

        print("AI ERROR:", e)

        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

@app.route("/connections")
def connections():
    accounts = get_connected_accounts()

    return render_template(
        "connections.html",
        accounts=accounts
    )
@app.route("/publish", methods=["POST"])
def publish():

    data = request.get_json()

    contents = data.get("contents", {})
    platforms = data.get("platforms", [])
    content_type = data.get("content_type", "post")

    if not platforms:
        return jsonify({
            "success": False,
            "error": "Please select at least one platform."
        }), 400

    try:

        results = publish_to_selected_platforms(
            contents,
            platforms,
            None,
            content_type
        )

        return jsonify({
            "success": True,
            "results": results
        })

    except Exception as e:

        print("PUBLISH ERROR:", e)

        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

    # =========================================================
# LINKEDIN OAUTH
# =========================================================

LINKEDIN_CLIENT_ID = os.getenv("LINKEDIN_CLIENT_ID")
LINKEDIN_CLIENT_SECRET = os.getenv("LINKEDIN_CLIENT_SECRET")

LINKEDIN_REDIRECT_URI = os.getenv(
    "LINKEDIN_REDIRECT_URI"
)


@app.route("/connect/linkedin")
def connect_linkedin():

    if not all([
        LINKEDIN_CLIENT_ID,
        LINKEDIN_CLIENT_SECRET,
        LINKEDIN_REDIRECT_URI
    ]):
        return "LinkedIn credentials are missing in .env", 500

    state = secrets.token_urlsafe(32)

    session["linkedin_oauth_state"] = state

    params = {
        "response_type": "code",
        "client_id": LINKEDIN_CLIENT_ID,
        "redirect_uri": LINKEDIN_REDIRECT_URI,
        "state": state,
        "scope": "openid profile w_member_social"
    }

    authorization_url = (
        "https://www.linkedin.com/oauth/v2/authorization?"
        + urlencode(params)
    )

    return redirect(authorization_url)


@app.route("/linkedin/callback")
def linkedin_callback():

    error = request.args.get("error")

    if error:
        return jsonify({
            "success": False,
            "error": error,
            "description": request.args.get("error_description")
        }), 400

    code = request.args.get("code")
    returned_state = request.args.get("state")

    saved_state = session.pop(
        "linkedin_oauth_state",
        None
    )

    if not saved_state or returned_state != saved_state:
        return "Invalid OAuth state. Please try again.", 400

    if not code:
        return "LinkedIn authorization code missing.", 400

    try:

        # Exchange authorization code for access token

        token_response = requests.post(
            "https://www.linkedin.com/oauth/v2/accessToken",
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": LINKEDIN_REDIRECT_URI,
                "client_id": LINKEDIN_CLIENT_ID,
                "client_secret": LINKEDIN_CLIENT_SECRET
            },
            headers={
                "Content-Type": "application/x-www-form-urlencoded"
            },
            timeout=30
        )

        token_response.raise_for_status()

        token_data = token_response.json()

        access_token = token_data.get("access_token")

        if not access_token:
            return "LinkedIn did not return an access token.", 400

        # Get authenticated LinkedIn member details

        profile_response = requests.get(
            "https://api.linkedin.com/v2/userinfo",
            headers={
                "Authorization": f"Bearer {access_token}"
            },
            timeout=30
        )

        profile_response.raise_for_status()

        profile = profile_response.json()

        member_id = profile.get("sub")
        username = profile.get("name", "LinkedIn User")

        if not member_id:
            return "Unable to identify LinkedIn member.", 400

        expires_in = int(token_data.get("expires_in", 0))

        expires_at = (
            datetime.now(timezone.utc)
            + timedelta(seconds=expires_in)
        ).isoformat()

        # Save encrypted token in SQLite

        save_social_account(
            "LinkedIn",
            member_id,
            username,
            access_token,
            expires_at
        )

        return """
        <h2>LinkedIn connected successfully!</h2>
        <p>Your LinkedIn account is now saved in SocialMediaAI.</p>
        <a href="/connections">Go to Connections</a>
        """

    except requests.RequestException as e:

        print("LINKEDIN API ERROR:", e)

        return jsonify({
            "success": False,
            "error": "LinkedIn authorization failed. Check the server terminal."
        }), 500

    except Exception as e:

        print("LINKEDIN ERROR:", e)

        return jsonify({
            "success": False,
            "error": "Unable to complete LinkedIn connection."
        }), 500
if __name__ == "__main__":

    app.run(
        debug=True
    )