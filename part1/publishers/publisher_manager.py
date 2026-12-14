
from publishers.instagram import publish_to_instagram
from publishers.facebook import publish_to_facebook
from publishers.whatsapp import publish_to_whatsapp
from publishers.linkedin import publish_to_linkedin


def publish_content(platform, content, media_path=None, content_type="post"):

    if platform == "Instagram":
        return publish_to_instagram(content, media_path, content_type)

    elif platform == "Facebook":
        return publish_to_facebook(content, media_path, content_type)

    elif platform == "WhatsApp":
        return publish_to_whatsapp(content, media_path, content_type)

    elif platform == "LinkedIn":
        return publish_to_linkedin(content, media_path, content_type)

    elif platform == "WordPress":
        return {
            "success": False,
            "platform": "WordPress",
            "message": "WordPress publishing is not connected yet."
        }

    else:
        return {
            "success": False,
            "message": f"{platform} publishing is not supported."
        }


def publish_to_selected_platforms(
    contents,
    platforms,
    media_path=None,
    content_type="post"
):

    results = {}

    for platform in platforms:

        content = contents.get(platform, "")

        results[platform] = publish_content(
            platform,
            content,
            media_path,
            content_type
        )

    return results