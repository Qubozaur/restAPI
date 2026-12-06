import os

from dotenv import load_dotenv

load_dotenv()

SECRET_KEY = os.environ["SECRET_KEY"]
ALGORITHM = os.environ.get("ALGORITHM", "HS256")
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///users.db")
TOKEN_EXPIRES_MINUTES = 30
