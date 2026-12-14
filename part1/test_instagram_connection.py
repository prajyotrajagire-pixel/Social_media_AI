import requests
from database import get_social_account_token

API_VERSION = "v27.0"


def check_permissions():
    token = get_social_account_token("Instagram")

    if not token:
        print("Instagram token not found.")
        return

    url = f"https://graph.facebook.com/{API_VERSION}/me/permissions"

    try:
        response = requests.get(
            url,
            params={"access_token": token},
            timeout=30
        )

        data = response.json()

        if response.status_code == 200:
            print("Granted permissions:\n")

            for permission in data.get("data", []):
                print(
                    permission.get("permission"),
                    ":", permission.get("status")
                )
        else:
            print("Permission check failed.")
            print(data.get("error", {}).get("message"))

    except requests.RequestException as error:
        print("Network error:", error)


if __name__ == "__main__":
    check_permissions()