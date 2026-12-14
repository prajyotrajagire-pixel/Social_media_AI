from database import get_social_accounts, save_social_account


PLATFORMS = [
    "Instagram",
    "Facebook",
    "WhatsApp",
    "LinkedIn",
    "WordPress"
]


def get_connected_accounts():

    accounts = {
        platform: False
        for platform in PLATFORMS
    }

    saved_accounts = get_social_accounts()

    for account in saved_accounts:
        platform = account[0]

        if platform in accounts:
            accounts[platform] = True

    return accounts


def update_account_status(platform, status):

    if platform not in PLATFORMS:
        return False

    if status is False:
        return True

    return False