
import os
from cryptography.fernet import Fernet
from dotenv import load_dotenv

load_dotenv()


def get_fernet():
    encryption_key = os.getenv("FERNET_KEY")

    if not encryption_key:
        raise ValueError(
            "FERNET_KEY tidak dijumpai dalam .env"
        )

    return Fernet(encryption_key.encode())


def encrypt_api_key(api_key):
    if not api_key:
        raise ValueError("API Key tidak boleh kosong.")

    encrypted_key = get_fernet().encrypt(
        api_key.encode()
    )

    return encrypted_key.decode()


def decrypt_api_key(encrypted_api_key):
    decrypted_key = get_fernet().decrypt(
        encrypted_api_key.encode()
    )

    return decrypted_key.decode()
