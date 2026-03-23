import os
from dotenv import load_dotenv
from datetime import timedelta

# ─── Load .env from Backend folder explicitly ───────
basedir = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(basedir, ".env"))

class Config:
    # ─── Flask Core ──────────────────────────────────
    SECRET_KEY = os.getenv("SECRET_KEY", "fallback-secret-key")
    DEBUG = os.getenv("FLASK_DEBUG", "False") == "True"

    # ─── JWT Configuration ───────────────────────────
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "fallback-jwt-secret")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        hours=int(os.getenv("JWT_ACCESS_TOKEN_EXPIRES_HOURS", 24))
    )
    JWT_TOKEN_LOCATION = ["headers"]
    JWT_HEADER_NAME = "Authorization"
    JWT_HEADER_TYPE = "Bearer"

    # ─── MongoDB ─────────────────────────────────────
    MONGO_URI = os.getenv("MONGO_URI")

    # ─── Cloudinary (Media Storage) ──────────────────
    CLOUDINARY_CLOUD_NAME = os.getenv("CLOUDINARY_CLOUD_NAME")
    CLOUDINARY_API_KEY = os.getenv("CLOUDINARY_API_KEY")
    CLOUDINARY_API_SECRET = os.getenv("CLOUDINARY_API_SECRET")

    # ─── CORS / Frontend ─────────────────────────────
    FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000")

    # ─── Optional Debug Print (remove later) ─────────
    print("Loaded FRONTEND_URL:", FRONTEND_URL)