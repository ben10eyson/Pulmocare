import bcrypt
from datetime import datetime, timezone
from bson import ObjectId
from extensions import mongo


class User:
    """
    User model — data stored in MongoDB Atlas.
    Collection: users
    """

    @staticmethod
    def create(name: str, email: str, password: str) -> dict | None:
        """Create a new user. Returns None if email already exists."""

        # Check if email already taken
        if User.find_by_email(email):
            return None

        hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())

        user_doc = {
            "name": name,
            "email": email.lower().strip(),
            "password": hashed,
            "profile_image": None,
            "created_at": datetime.now(timezone.utc)
        }

        result = mongo.db.users.insert_one(user_doc)
        user_doc["_id"] = result.inserted_id
        return user_doc

    @staticmethod
    def find_by_email(email: str) -> dict | None:
        """Find user by email."""
        return mongo.db.users.find_one({"email": email.lower().strip()})

    @staticmethod
    def find_by_id(user_id: str) -> dict | None:
        """Find user by MongoDB ObjectId."""
        try:
            return mongo.db.users.find_one({"_id": ObjectId(user_id)})
        except Exception:
            return None

    @staticmethod
    def check_password(stored_hash, plain_password: str) -> bool:
        """Compare plain password against bcrypt hash."""
        if isinstance(stored_hash, str):
            stored_hash = stored_hash.encode("utf-8")
        return bcrypt.checkpw(plain_password.encode("utf-8"), stored_hash)

    @staticmethod
    def update_profile_image(user_id: str, image_url: str) -> bool:
        """Save Cloudinary profile image URL to user."""
        result = mongo.db.users.update_one(
            {"_id": ObjectId(user_id)},
            {"$set": {"profile_image": image_url}}
        )
        return result.modified_count > 0

    @staticmethod
    def safe_user(user: dict) -> dict:
        """Strip password before sending to React."""
        return {
            "id": str(user["_id"]),
            "name": user.get("name"),
            "email": user.get("email"),
            "profile_image": user.get("profile_image"),
            "created_at": str(user.get("created_at")),
        }

    @staticmethod
    def update_password(user_id: str, new_password: str) -> None:
        hashed = bcrypt.hashpw(new_password.encode("utf-8"), bcrypt.gensalt())
        mongo.db.users.update_one(
            {"_id": ObjectId(user_id)},
            {"$set": {"password": hashed}},
        )