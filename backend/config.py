"""Application settings, read from environment variables (or a .env file)."""
import os
from pathlib import Path

try:  # optional: load .env if python-dotenv is installed
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "mysql+pymysql://root:password@localhost:3306/sapp?charset=utf8mb4",
)
SECRET_KEY = os.getenv("SECRET_KEY", "change-this-secret-key-before-deployment")
ALGORITHM = "HS256"
SESSION_TIMEOUT_MINUTES = 15  # NFR-5: auto-logout after 15 minutes of inactivity
