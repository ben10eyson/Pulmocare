from flask import Flask, jsonify
from flask_cors import CORS
from config import Config
from extensions import mongo, jwt, init_cloudinary
from middlewares.auth_middleware import handle_jwt_errors
from routes.auth import auth_bp
from routes.upload import upload_bp
from routes.predict import predict_bp
from routes.doctors import doctors_bp


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # ── Allow React frontend ──────────────────────────
    CORS(app, resources={
        r"/api/*": {
            "origins": [app.config["FRONTEND_URL"]],
            "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization"]
        }
    })

    # ── Initialize extensions ─────────────────────────
    mongo.init_app(app)       # MongoDB
    jwt.init_app(app)         # JWT
    init_cloudinary(app)      # Cloudinary
    handle_jwt_errors(jwt)    # JWT error messages

    # ── Register routes ───────────────────────────────
    app.register_blueprint(auth_bp)      # /api/auth/*
    app.register_blueprint(upload_bp)    # /api/upload/*
    app.register_blueprint(predict_bp)   # /api/predict/*
    app.register_blueprint(doctors_bp)

    # ── Health check ─────────────────────────────────
    @app.route("/api/health", methods=["GET"])
    def health():
        return jsonify({
            "status": "ok",
            "database": "MongoDB Atlas",
            "media": "Cloudinary"
        }), 200

    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"error": "Route not found"}), 404

    @app.errorhandler(500)
    def server_error(e):
        return jsonify({"error": "Internal server error"}), 500

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=5000, debug=True)