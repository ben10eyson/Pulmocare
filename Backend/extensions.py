import cloudinary
from flask_pymongo import PyMongo
from flask_jwt_extended import JWTManager

# These are initialized in app.py
mongo = PyMongo()
jwt = JWTManager()

def init_cloudinary(app):
    """Configure Cloudinary — used for media files only (images, audio)"""
    cloudinary.config(
        cloud_name=app.config["CLOUDINARY_CLOUD_NAME"],
        api_key=app.config["CLOUDINARY_API_KEY"],
        api_secret=app.config["CLOUDINARY_API_SECRET"],
        secure=True
    )