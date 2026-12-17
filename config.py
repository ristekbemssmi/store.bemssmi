import os
from datetime import timedelta
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent


def load_dotenv_file(env_path: Path) -> None:
    """Load simple KEY=VALUE pairs from .env into os.environ if not already set."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        os.environ.setdefault(key, val)


load_dotenv_file(BASE_DIR / ".env")

DEFAULT_DEV_SECRET_KEY = "bem-ssmi-ecommerce-dev-secret-2026"
PLACEHOLDER_SECRET_KEYS = {
    "",
    DEFAULT_DEV_SECRET_KEY,
    "ganti-dengan-secret-key-acak-yang-aman",
    "change-me",
}


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    """Central application configuration."""

    BASE_DIR = BASE_DIR
    APP_ENV = os.environ.get("APP_ENV", "development").strip().lower()
    IS_PRODUCTION = APP_ENV == "production"

    SECRET_KEY = os.environ.get("SECRET_KEY", DEFAULT_DEV_SECRET_KEY)
    TRUST_PROXY = _env_bool("TRUST_PROXY", IS_PRODUCTION)
    SHOW_DEMO_ACCOUNTS = _env_bool("SHOW_DEMO_ACCOUNTS", not IS_PRODUCTION)
    DOKU_ALLOW_SIMULATOR = _env_bool("DOKU_ALLOW_SIMULATOR", not IS_PRODUCTION)

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _env_bool("SESSION_COOKIE_SECURE", IS_PRODUCTION)
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)
    SEND_FILE_MAX_AGE_DEFAULT = 86400 if IS_PRODUCTION else 0

    DATABASE_PATH = str(
        Path(os.environ.get("DATABASE_PATH", BASE_DIR / "database" / "ecommerce.db"))
        if os.path.isabs(os.environ.get("DATABASE_PATH", ""))
        else (BASE_DIR / os.environ.get("DATABASE_PATH", "database/ecommerce.db"))
    )
    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER") or str(BASE_DIR / "static" / "uploads")
    PRODUCT_IMAGE_FOLDER = str(BASE_DIR / "static" / "images" / "products")
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB max upload
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}

    # DOKU Checkout defaults (overridable via Admin Settings in DB)
    DOKU_MODE = os.environ.get("DOKU_MODE", "simulator").lower()
    DOKU_CLIENT_ID = os.environ.get("DOKU_CLIENT_ID", "")
    DOKU_SECRET_KEY = os.environ.get("DOKU_SECRET_KEY", "")
    DOKU_CALLBACK_BASE_URL = os.environ.get("DOKU_CALLBACK_BASE_URL", "http://127.0.0.1:5000")
    DOKU_SIMULATOR_CLIENT_ID = "MCH-SIMULATOR-BEMSSMI"
    DOKU_SIMULATOR_SECRET_KEY = "SK-SIMULATOR-BEM-SSMI-2026"
    DOKU_SANDBOX_BASE_URL = "https://api-sandbox.doku.com"
    DOKU_PRODUCTION_BASE_URL = "https://api.doku.com"
    DOKU_JOKUL_JS_SANDBOX = "https://sandbox.doku.com/jokul-checkout-js/v1/jokul-checkout-1.0.0.js"
    DOKU_JOKUL_JS_PRODUCTION = "https://jokul.doku.com/jokul-checkout-js/v1/jokul-checkout-1.0.0.js"
