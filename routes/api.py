import json
from flask import Blueprint, flash, jsonify, redirect, request, url_for

from database.db import get_db
from services.auth import get_current_user, get_or_create_cart_session_key, login_required, verify_csrf_or_abort
from services.commerce import (
    create_order_and_doku_session,
    format_rupiah,
    get_cart_summary,
    handle_doku_webhook,
    validate_voucher,
)
from services.shipping import calculate_shipping_options


api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.route("/products/suggest")
def suggest_products():
    q = (request.args.get("q") or "").strip()
    if len(q) < 2:
        return jsonify({"items": []})
    db = get_db()
    like = f"%{q}%"
    rows = db.execute(
        """
        SELECT p.id, p.name, p.slug, p.price, p.image_url, c.name AS category_name
        FROM products p
        JOIN categories c ON c.id = p.category_id
        WHERE p.is_active = 1 AND (p.name LIKE ? OR p.short_desc LIKE ? OR c.name LIKE ?)
        ORDER BY p.sold_count DESC
        LIMIT 6
        """,
        (like, like, like),
    ).fetchall()
    return jsonify(
        {
            "items": [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "slug": r["slug"],
                    "price": r["price"],
                    "price_formatted": format_rupiah(r["price"]),
                    "image_url": r["image_url"],
                    "category_name": r["category_name"],
                }
                for r in rows
            ]
        }
    )


@api_bp.route("/cart", methods=["GET"])
def get_cart():
    db = get_db()
    user = get_current_user()
    skey = get_or_create_cart_session_key()
    return jsonify({"ok": True, "cart": get_cart_summary(db, skey, user["id"] if user else None)})


@api_bp.route("/cart/add", methods=["POST"])
def add_to_cart():
    verify_csrf_or_abort()
    data = request.get_json(silent=True) or request.form
    product_id = int(data.get("product_id") or 0)
    variant_id = data.get("variant_id")
    variant_id = int(variant_id) if variant_id not in (None, "", "null") else None
    quantity = max(1, int(data.get("quantity") or 1))
    note = (data.get("note") or "").strip()[:200]

    db = get_db()
    user = get_current_user()
    skey = get_or_create_cart_session_key()
    user_id = user["id"] if user else None

    product = db.execute("SELECT * FROM products WHERE id = ? AND is_active = 1", (product_id,)).fetchone()
    if not product:
        return jsonify({"ok": False, "error": "Produk tidak ditemukan."}), 404

    if variant_id is None:
        first_var = db.execute(
            "SELECT id, stock FROM product_variants WHERE product_id = ? AND is_active = 1 AND stock > 0 ORDER BY id ASC LIMIT 1",
            (product_id,),
        ).fetchone()
        if first_var:
            variant_id = int(first_var["id"])

    if variant_id is not None:
        var_row = db.execute(
            "SELECT * FROM product_variants WHERE id = ? AND product_id = ? AND is_active = 1",
            (variant_id, product_id),
        ).fetchone()
        if not var_row:
            return jsonify({"ok": False, "error": "Varian produk tidak ditemukan."}), 404
        avail_stock = int(var_row["stock"])
    else:
        avail_stock = int(product["stock"])

    if avail_stock <= 0:
        return jsonify({"ok": False, "error": "Stok produk sedang habis."}), 400

    if user_id:
        existing = db.execute(
            """
            SELECT id, quantity FROM cart_items
            WHERE user_id = ? AND product_id = ? AND (variant_id IS ? OR variant_id = ?)
            """,
            (user_id, product_id, variant_id, variant_id),
        ).fetchone()
    else:
        existing = db.execute(
            """
            SELECT id, quantity FROM cart_items
            WHERE session_key = ? AND user_id IS NULL AND product_id = ? AND (variant_id IS ? OR variant_id = ?)
            """,
            (skey, product_id, variant_id, variant_id),
        ).fetchone()

    new_qty = min(avail_stock, (int(existing["quantity"]) if existing else 0) + quantity)
    if existing:
        db.execute(
            "UPDATE cart_items SET quantity = ?, note = COALESCE(NULLIF(?, ''), note), updated_at = datetime('now', 'localtime') WHERE id = ?",
            (new_qty, note, existing["id"]),
        )
    else:
        db.execute(
            """
            INSERT INTO cart_items (session_key, user_id, product_id, variant_id, quantity, note)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (skey, user_id, product_id, variant_id, new_qty, note),
        )
    db.commit()

    cart = get_cart_summary(db, skey, user_id)
    return jsonify({"ok": True, "message": "Produk ditambahkan ke keranjang.", "cart": cart})


@api_bp.route("/cart/update", methods=["POST"])
def update_cart_item():
    verify_csrf_or_abort()
    data = request.get_json(silent=True) or request.form
    cart_id = int(data.get("cart_id") or 0)
    quantity = int(data.get("quantity") or 0)

    db = get_db()
    user = get_current_user()
    skey = get_or_create_cart_session_key()
    user_id = user["id"] if user else None

    if user_id:
        row = db.execute(
            "SELECT * FROM cart_items WHERE id = ? AND (user_id = ? OR (session_key = ? AND user_id IS NULL))",
            (cart_id, user_id, skey),
        ).fetchone()
    else:
        row = db.execute(
            "SELECT * FROM cart_items WHERE id = ? AND session_key = ? AND user_id IS NULL",
            (cart_id, skey),
        ).fetchone()

    if not row:
        return jsonify({"ok": False, "error": "Item keranjang tidak ditemukan."}), 404

    if quantity <= 0:
        db.execute("DELETE FROM cart_items WHERE id = ?", (cart_id,))
    else:
        if row["variant_id"]:
            avail = db.execute("SELECT stock FROM product_variants WHERE id = ?", (row["variant_id"],)).fetchone()["stock"]
        else:
            avail = db.execute("SELECT stock FROM products WHERE id = ?", (row["product_id"],)).fetchone()["stock"]
        final_qty = min(quantity, max(1, int(avail)))
        db.execute(
            "UPDATE cart_items SET quantity = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
            (final_qty, cart_id),
        )
    db.commit()

    return jsonify({"ok": True, "cart": get_cart_summary(db, skey, user_id)})


@api_bp.route("/cart/remove", methods=["POST"])
def remove_cart_item():
    verify_csrf_or_abort()
    data = request.get_json(silent=True) or request.form
    cart_id = int(data.get("cart_id") or 0)
    db = get_db()
    user = get_current_user()
    skey = get_or_create_cart_session_key()
    user_id = user["id"] if user else None

    if user_id:
        db.execute(
            "DELETE FROM cart_items WHERE id = ? AND (user_id = ? OR (session_key = ? AND user_id IS NULL))",
            (cart_id, user_id, skey),
        )
    else:
        db.execute("DELETE FROM cart_items WHERE id = ? AND session_key = ? AND user_id IS NULL", (cart_id, skey))
    db.commit()
    return jsonify({"ok": True, "cart": get_cart_summary(db, skey, user_id)})


@api_bp.route("/wishlist/toggle", methods=["POST"])
@login_required
def toggle_wishlist():
    verify_csrf_or_abort()
    data = request.get_json(silent=True) or request.form
    product_id = int(data.get("product_id") or 0)
    user = get_current_user()
    db = get_db()

    exists = db.execute(
        "SELECT id FROM wishlists WHERE user_id = ? AND product_id = ?",
        (user["id"], product_id),
    ).fetchone()
    if exists:
        db.execute("DELETE FROM wishlists WHERE id = ?", (exists["id"],))
        saved = False
    else:
        db.execute("INSERT OR IGNORE INTO wishlists (user_id, product_id) VALUES (?, ?)", (user["id"], product_id))
        saved = True
    db.commit()
    return jsonify({"ok": True, "saved": saved})


@api_bp.route("/shipping/rates")
def shipping_rates():
    province = (request.args.get("province") or "Jawa Barat").strip()
    weight = max(100, request.args.get("weight", default=500, type=int))
    subtotal = max(0, request.args.get("subtotal", default=0, type=int))
    options = calculate_shipping_options(province, weight, subtotal)
    for o in options:
        o["cost_formatted"] = "GRATIS" if o["cost"] == 0 else format_rupiah(o["cost"])
    return jsonify({"ok": True, "options": options})


@api_bp.route("/vouchers/check", methods=["POST"])
def check_voucher():
    verify_csrf_or_abort()
    data = request.get_json(silent=True) or request.form
    code = (data.get("code") or "").strip()
    db = get_db()
    user = get_current_user()
    skey = get_or_create_cart_session_key()
    cart = get_cart_summary(db, skey, user["id"] if user else None)
    subtotal = int(data.get("subtotal") or cart["subtotal"])
    ok, res = validate_voucher(db, code, subtotal)
    if not ok:
        return jsonify({"ok": False, "error": res["error"]}), 400
    return jsonify({"ok": True, "voucher": res})


@api_bp.route("/checkout", methods=["POST"])
def submit_checkout():
    verify_csrf_or_abort()
    is_json = request.is_json
    data = request.get_json(silent=True) if is_json else request.form.to_dict()
    db = get_db()
    user = get_current_user()
    skey = get_or_create_cart_session_key()
    base_url = request.host_url.rstrip("/")

    try:
        result = create_order_and_doku_session(
            db=db,
            session_key=skey,
            user=user,
            form_data=data or {},
            base_url=base_url,
            ip_address=request.remote_addr or "",
        )
    except (ValueError, RuntimeError) as exc:
        if is_json:
            return jsonify({"ok": False, "error": str(exc)}), 400
        flash(str(exc), "error")
        return redirect(url_for("storefront.checkout_page"))

    payment_url = result["doku"]["payment_url"]
    invoice_number = result["order"]["invoice_number"]
    if is_json:
        return jsonify(
            {
                "ok": True,
                "invoice_number": invoice_number,
                "payment_url": payment_url,
                "status_url": url_for("storefront.payment_status_page", invoice_number=invoice_number),
                "mode": result["doku"]["mode"],
            }
        )
    return redirect(payment_url)


@api_bp.route("/doku/webhook", methods=["POST"])
def doku_webhook():
    """
    Official DOKU HTTP Notification (Webhook) endpoint.
    Verifies HMAC-SHA256 signature over Client-Id, Request-Id, Request-Timestamp, Request-Target, and Digest.
    """
    raw_bytes = request.get_data(cache=True)
    db = get_db()
    req_headers = {k: v for k, v in request.headers.items()}
    status_code, body = handle_doku_webhook(
        db=db,
        headers=req_headers,
        raw_bytes=raw_bytes,
        ip_address=request.remote_addr or "",
    )
    return jsonify(body), status_code


@api_bp.route("/doku/status/<invoice_number>")
def doku_payment_status(invoice_number: str):
    db = get_db()
    order = db.execute("SELECT invoice_number, status, payment_channel, paid_at, total_amount FROM orders WHERE invoice_number = ?", (invoice_number,)).fetchone()
    if not order:
        return jsonify({"ok": False, "error": "Order not found"}), 404
    return jsonify({"ok": True, **dict(order)})


@api_bp.route("/reviews", methods=["POST"])
def submit_review():
    verify_csrf_or_abort()
    data = request.get_json(silent=True) or request.form
    product_id = int(data.get("product_id") or 0)
    rating = max(1, min(5, int(data.get("rating") or 5)))
    comment = (data.get("comment") or "").strip()
    user = get_current_user()
    reviewer_name = (user["name"] if user else (data.get("reviewer_name") or "Pembeli Tamu")).strip()

    if not comment or len(comment) < 5:
        return jsonify({"ok": False, "error": "Ulasan minimal 5 karakter."}), 400

    db = get_db()
    product = db.execute("SELECT id FROM products WHERE id = ? AND is_active = 1", (product_id,)).fetchone()
    if not product:
        return jsonify({"ok": False, "error": "Produk tidak ditemukan."}), 404

    db.execute(
        """
        INSERT INTO product_reviews (product_id, user_id, reviewer_name, rating, comment, is_verified, is_visible)
        VALUES (?, ?, ?, ?, ?, ?, 1)
        """,
        (product_id, user["id"] if user else None, reviewer_name, rating, comment, 1 if user else 0),
    )
    agg = db.execute(
        "SELECT ROUND(AVG(rating), 1) AS avg_r, COUNT(*) AS cnt FROM product_reviews WHERE product_id = ? AND is_visible = 1",
        (product_id,),
    ).fetchone()
    db.execute(
        "UPDATE products SET rating_avg = ?, review_count = ? WHERE id = ?",
        (agg["avg_r"] or 5.0, agg["cnt"], product_id),
    )
    db.commit()
    return jsonify({"ok": True, "message": "Terima kasih! Ulasan Anda berhasil ditambahkan."})
