import os
from flask import Flask, jsonify, render_template
from werkzeug.middleware.proxy_fix import ProxyFix

from config import Config, PLACEHOLDER_SECRET_KEYS
from database.db import close_db, get_db, get_store_settings
from database.seed import seed_database
from routes.admin import admin_bp
from routes.api import api_bp
from routes.auth_routes import auth_bp
from routes.doku_simulator import doku_sim_bp
from routes.storefront import storefront_bp
from services.auth import get_csrf_token, get_current_user, get_or_create_cart_session_key
from services.commerce import format_rupiah, get_cart_summary


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
        if "APP_ENV" in test_config and "IS_PRODUCTION" not in test_config:
            app.config["IS_PRODUCTION"] = str(test_config["APP_ENV"]).lower() == "production"
        if app.config.get("IS_PRODUCTION") and "SHOW_DEMO_ACCOUNTS" not in test_config:
            app.config["SHOW_DEMO_ACCOUNTS"] = False
        if app.config.get("IS_PRODUCTION") and "DOKU_ALLOW_SIMULATOR" not in test_config:
            app.config["DOKU_ALLOW_SIMULATOR"] = False

    app.config["TEMPLATES_AUTO_RELOAD"] = not app.config.get("IS_PRODUCTION", False)

    if (
        app.config.get("IS_PRODUCTION")
        and not app.config.get("TESTING")
        and (app.config.get("SECRET_KEY") or "").strip() in PLACEHOLDER_SECRET_KEYS
    ):
        raise RuntimeError(
            "SECRET_KEY wajib diisi dengan nilai acak yang kuat saat APP_ENV=production."
        )

    if app.config.get("TRUST_PROXY"):
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(app.config["PRODUCT_IMAGE_FOLDER"], exist_ok=True)

    # Ensure database schema and seed data exist on boot
    seed_database(app.config["DATABASE_PATH"])

    app.teardown_appcontext(close_db)

    # Register Jinja helpers
    app.jinja_env.filters["rupiah"] = format_rupiah

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.context_processor
    def inject_globals():
        db = get_db()
        user = get_current_user()
        skey = get_or_create_cart_session_key()
        cart = get_cart_summary(db, skey, user["id"] if user else None)
        settings = get_store_settings(db)
        nav_categories = db.execute(
            "SELECT id, name, slug, icon FROM categories WHERE is_active = 1 ORDER BY sort_order ASC"
        ).fetchall()
        return {
            "current_user": user,
            "csrf_token": get_csrf_token(),
            "cart_summary": cart,
            "store_settings": settings,
            "nav_categories": nav_categories,
            "show_demo_accounts": bool(app.config.get("SHOW_DEMO_ACCOUNTS", False)),
        }

    # Register blueprints
    app.register_blueprint(storefront_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(doku_sim_bp)
    app.register_blueprint(admin_bp)

    @app.route("/health")
    def healthcheck():
        try:
            db = get_db()
            db.execute("SELECT 1").fetchone()
            return jsonify({"status": "ok", "env": app.config.get("APP_ENV"), "db": "ok"}), 200
        except Exception as exc:
            return jsonify({"status": "error", "detail": str(exc)}), 500

    @app.errorhandler(404)
    def not_found(_err):
        return (
            render_template(
                "storefront/error.html",
                code=404,
                title="Halaman Tidak Ditemukan",
                message="Halaman atau produk yang Anda cari tidak tersedia.",
            ),
            404,
        )

    @app.errorhandler(403)
    def forbidden(_err):
        return (
            render_template(
                "storefront/error.html",
                code=403,
                title="Akses Ditolak",
                message="Anda tidak memiliki izin untuk mengakses halaman ini.",
            ),
            403,
        )

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    host = os.environ.get("HOST", "0.0.0.0" if app.config.get("IS_PRODUCTION") else "127.0.0.1")
    app.run(host=host, port=port, debug=False)
