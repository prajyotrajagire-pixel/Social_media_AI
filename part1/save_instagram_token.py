from getpass import getpass

from database import create_database, save_social_account


def main():
    create_database()

    token = getpass("Paste your Instagram access token: ")

    if not token:
        print("No token entered.")
        return

    save_social_account(
        "Instagram",
        "17841409596935670",
        "socia_lmedia145",
        token
    )

    print("Instagram token saved with encryption!")


if __name__ == "__main__":
    main()