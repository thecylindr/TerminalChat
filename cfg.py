import os
from dotenv import load_dotenv
from cryptography.fernet import Fernet

load_dotenv()

SERVER_HOST = os.getenv("SERVER_HOST", "127.0.0.1")
SERVER_PORT = int(os.getenv("SERVER_PORT", 9999))

# инфо для дб
DB_NAME = os.getenv("DB_NAME", "chatdb")
DB_USER = os.getenv("DB_USER", "chatuser")
DB_PASSWORD = os.getenv("DB_PASSWORD", "secret")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", 5432))

version = os.getenv("VERSION")

# 44 символа обязательны
ENCRYPTION_KEY = b'b257cIkgE1jDG6v_keDlH7BDK4753Z9v1dGdOPB9YIk='

URL_CREATOR = os.getenv("URL_CREATOR")
CREATOR = os.getenv("CREATOR")

location = os.getenv("LOCATION")
account_limit = int(os.getenv("ACCOUNT_LIMIT"))