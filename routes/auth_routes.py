from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from database.db import get_db
from services.auth import (
    get_current_user,
    get_or_create_cart_session_key,
    hash_password,
    login_required,
    merge_guest_cart_to_user,
    verify_csrf_or_abort,
    verify_password,
)
from services.shipping import INDONESIAN_PROVINCES


auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if get_current_user():
        return redirect(url_for("storefront.home"))

    if request.method == "POST":
        verify_csrf_or_abort()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        next_url = request.form.get("next") or request.args.get("next") or ""

        db = get_db()
        user = db.execute("SELECT * FROM users WHERE LOWER(email) = ?", (email,)).fetchone()
        if not user or not user["is_active"] or not verify_password(password, user["password_hash"]):
            flash("Email atau kata sandi salah.", "error")
            return render_template("auth/login.html", next_url=next_url), 401

        skey = get_or_create_cart_session_key()
        session["user_id"] = user["id"]
        session["user_role"] = user["role"]
        merge_guest_cart_to_user(db, skey, user["id"])

        flash(f"Selamat datang kembali, {user['name']}!", "success")
        if next_url and next_url.startswith("/"):
            return redirect(next_url)
        if user["role"] == "admin":
            return redirect(url_for("admin.dashboard"))
        return redirect(url_for("storefront.home"))

    return render_template("auth/login.html", next_url=request.args.get("next", ""))


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if get_current_user():
        return redirect(url_for("storefront.home"))

    if request.method == "POST":
        verify_csrf_or_abort()
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        phone = (request.form.get("phone") or "").strip()
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm_password") or ""

        if not name or not email or not password:
            flash("Nama, email, dan kata sandi wajib diisi.", "error")
            return render_template("auth/register.html"), 400
        if len(password) < 6:
            flash("Kata sandi minimal 6 karakter.", "error")
            return render_template("auth/register.html"), 400
        if password != confirm:
            flash("Konfirmasi kata sandi tidak cocok.", "error")
            return render_template("auth/register.html"), 400

        db = get_db()
        exists = db.execute("SELECT id FROM users WHERE LOWER(email) = ?", (email,)).fetchone()
        if exists:
            flash("Email sudah terdaftar. Silakan login.", "error")
            return render_template("auth/register.html"), 409

        cur = db.execute(
            "INSERT INTO users (name, email, password_hash, phone, role) VALUES (?, ?, ?, ?, 'customer')",
            (name, email, hash_password(password), phone),
        )
        user_id = cur.lastrowid
        db.commit()

        skey = get_or_create_cart_session_key()
        session["user_id"] = user_id
        session["user_role"] = "customer"
        merge_guest_cart_to_user(db, skey, user_id)

        flash("Akun berhasil dibuat! Selamat berbelanja di BEM SSMI Store.", "success")
        return redirect(url_for("storefront.home"))

    return render_template("auth/register.html")


@auth_bp.route("/logout", methods=["POST"])
def logout():
    verify_csrf_or_abort()
    session.pop("user_id", None)
    session.pop("user_role", None)
    flash("Anda telah keluar dari akun.", "success")
    return redirect(url_for("storefront.home"))


@auth_bp.route("/akun")
@login_required
def account():
    db = get_db()
    user = get_current_user()
    orders = db.execute(
        "SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC",
        (user["id"],),
    ).fetchall()
    addresses = db.execute(
        "SELECT * FROM user_addresses WHERE user_id = ? ORDER BY is_default DESC, id DESC",
        (user["id"],),
    ).fetchall()
    wishlist = db.execute(
        """
        SELECT p.*, c.name AS category_name
        FROM wishlists w
        JOIN products p ON p.id = w.product_id
        JOIN categories c ON c.id = p.category_id
        WHERE w.user_id = ? AND p.is_active = 1
        ORDER BY w.created_at DESC
        """,
        (user["id"],),
    ).fetchall()
    return render_template(
        "auth/account.html",
        orders=orders,
        addresses=addresses,
        wishlist=wishlist,
        provinces=INDONESIAN_PROVINCES,
    )


@auth_bp.route("/akun/profil", methods=["POST"])
@login_required
def update_profile():
    verify_csrf_or_abort()
    user = get_current_user()
    name = (request.form.get("name") or "").strip()
    phone = (request.form.get("phone") or "").strip()
    if not name:
        flash("Nama tidak boleh kosong.", "error")
        return redirect(url_for("auth.account"))

    db = get_db()
    db.execute(
        "UPDATE users SET name = ?, phone = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
        (name, phone, user["id"]),
    )
    db.commit()
    flash("Profil berhasil diperbarui.", "success")
    return redirect(url_for("auth.account"))


@auth_bp.route("/akun/alamat", methods=["POST"])
@login_required
def add_address():
    verify_csrf_or_abort()
    user = get_current_user()
    label = (request.form.get("label") or "Alamat").strip()
    recipient_name = (request.form.get("recipient_name") or "").strip()
    phone = (request.form.get("phone") or "").strip()
    province = (request.form.get("province") or "").strip()
    city = (request.form.get("city") or "").strip()
    district = (request.form.get("district") or "").strip()
    postal_code = (request.form.get("postal_code") or "").strip()
    full_address = (request.form.get("full_address") or "").strip()
    is_default = 1 if request.form.get("is_default") == "1" else 0

    if not all([recipient_name, phone, province, city, full_address]):
        flash("Lengkapi semua kolom wajib alamat pengiriman.", "error")
        return redirect(url_for("auth.account"))

    db = get_db()
    if is_default:
        db.execute("UPDATE user_addresses SET is_default = 0 WHERE user_id = ?", (user["id"],))
    db.execute(
        """
        INSERT INTO user_addresses (user_id, label, recipient_name, phone, province, city, district, postal_code, full_address, is_default)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (user["id"], label, recipient_name, phone, province, city, district, postal_code, full_address, is_default),
    )
    db.commit()
    flash("Alamat baru berhasil disimpan.", "success")
    return redirect(url_for("auth.account"))


@auth_bp.route("/akun/alamat/<int:addr_id>/hapus", methods=["POST"])
@login_required
def delete_address(addr_id: int):
    verify_csrf_or_abort()
    user = get_current_user()
    db = get_db()
    db.execute("DELETE FROM user_addresses WHERE id = ? AND user_id = ?", (addr_id, user["id"]))
    db.commit()
    flash("Alamat berhasil dihapus.", "success")
    return redirect(url_for("auth.account"))
