import os
from dotenv import load_dotenv
from cryptography.fernet import Fernet

load_dotenv()

ENCRYPTION_KEY = os.getenv("TOKEN_ENCRYPTION_KEY")


def get_cipher():
    if not ENCRYPTION_KEY:
        raise ValueError("TOKEN_ENCRYPTION_KEY is missing in .env")

    return Fernet(ENCRYPTION_KEY.encode())


def encrypt_token(token):
    cipher = get_cipher()

    encrypted_token = cipher.encrypt(
        token.encode()
    )

    return encrypted_token.decode()


def decrypt_token(encrypted_token):
    cipher = get_cipher()

    decrypted_token = cipher.decrypt(
        encrypted_token.encode()
    )

    return decrypted_token.decode()