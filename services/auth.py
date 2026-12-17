import hashlib
import hmac
import secrets
from functools import wraps
from typing import Callable

from flask import abort, flash, jsonify, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from database.db import get_db


def hash_password(password: str) -> str:
    """Hash a plaintext password using Werkzeug PBKDF2-SHA256."""
    return generate_password_hash(password, method="pbkdf2:sha256:260000")


def verify_password(password: str, password_hash: str) -> bool:
    """Verify password against stored hash."""
    return check_password_hash(password_hash, password)


def get_or_create_cart_session_key() -> str:
    """Ensure every visitor has a stable cart session key."""
    key = session.get("cart_session_key")
    if not key:
        key = secrets.token_hex(16)
        session["cart_session_key"] = key
    return key


def get_csrf_token() -> str:
    """Return or create a per-session CSRF token."""
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def validate_csrf_token(token: str | None) -> bool:
    """Validate submitted CSRF token against session."""
    expected = session.get("_csrf_token")
    if not expected or not token:
        return False
    return hmac.compare_digest(expected, token)


def verify_csrf_or_abort() -> None:
    """Abort with 403 if CSRF token is invalid on POST/PUT/DELETE forms."""
    submitted = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
    if not validate_csrf_token(submitted):
        if request.path.startswith("/api/"):
            abort(403, description="Token keamanan (CSRF) tidak valid. Muat ulang halaman.")
        flash("Sesi formulir kedaluwarsa atau tidak valid. Silakan coba lagi.", "error")
        abort(403)


def get_current_user() -> dict | None:
    """Fetch currently logged-in user row as dict or None."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    db = get_db()
    row = db.execute(
        "SELECT id, name, email, phone, role, is_active, created_at FROM users WHERE id = ? AND is_active = 1",
        (user_id,),
    ).fetchone()
    if row is None:
        session.pop("user_id", None)
        session.pop("user_role", None)
        return None
    return dict(row)


def merge_guest_cart_to_user(db, session_key: str, user_id: int) -> None:
    """Merge guest cart items into logged-in user's persistent cart."""
    guest_items = db.execute(
        "SELECT id, product_id, variant_id, quantity, note FROM cart_items WHERE session_key = ? AND user_id IS NULL",
        (session_key,),
    ).fetchall()
    for item in guest_items:
        existing = db.execute(
            """
            SELECT id, quantity FROM cart_items
            WHERE user_id = ? AND product_id = ? AND (variant_id IS ? OR variant_id = ?)
            """,
            (user_id, item["product_id"], item["variant_id"], item["variant_id"]),
        ).fetchone()
        if existing:
            db.execute(
                "UPDATE cart_items SET quantity = quantity + ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
                (item["quantity"], existing["id"]),
            )
            db.execute("DELETE FROM cart_items WHERE id = ?", (item["id"],))
        else:
            db.execute(
                "UPDATE cart_items SET user_id = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
                (user_id, item["id"]),
            )
    db.commit()


def login_required(fn: Callable) -> Callable:
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user:
            if request.path.startswith("/api/"):
                return jsonify({"ok": False, "error": "Silakan login terlebih dahulu."}), 401
            flash("Silakan login terlebih dahulu untuk mengakses halaman ini.", "warning")
            return redirect(url_for("auth.login", next=request.full_path))
        return fn(*args, **kwargs)

    return wrapper


def admin_required(fn: Callable) -> Callable:
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if not user or user["role"] != "admin":
            if request.path.startswith("/api/"):
                return jsonify({"ok": False, "error": "Akses ditolak. Memerlukan hak Admin."}), 403
            flash("Akses khusus Administrator. Silakan login dengan akun Admin.", "error")
            return redirect(url_for("auth.login", next=request.full_path))
        return fn(*args, **kwargs)

    return wrapper
