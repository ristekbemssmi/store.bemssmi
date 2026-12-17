import json
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from database.db import get_db, get_store_settings
from services.auth import get_current_user, get_or_create_cart_session_key
from services.commerce import format_rupiah, get_cart_summary
from services.doku import DOKU_PAYMENT_CHANNELS, resolve_doku_credentials
from services.shipping import INDONESIAN_PROVINCES, calculate_shipping_options


storefront_bp = Blueprint("storefront", __name__)


def _user_wishlist_ids(db, user: dict | None) -> set[int]:
    if not user:
        return set()
    rows = db.execute("SELECT product_id FROM wishlists WHERE user_id = ?", (user["id"],)).fetchall()
    return {int(r["product_id"]) for r in rows}


@storefront_bp.route("/")
def home():
    db = get_db()
    user = get_current_user()
    categories = db.execute(
        """
        SELECT c.*, COUNT(p.id) AS product_count
        FROM categories c
        LEFT JOIN products p ON p.category_id = c.id AND p.is_active = 1
        WHERE c.is_active = 1
        GROUP BY c.id
        ORDER BY c.sort_order ASC, c.id ASC
        """
    ).fetchall()

    flash_products = db.execute(
        """
        SELECT p.*, c.name AS category_name, c.slug AS category_slug
        FROM products p
        JOIN categories c ON c.id = p.category_id
        WHERE p.is_active = 1 AND p.is_flash_sale = 1
        ORDER BY p.sold_count DESC
        LIMIT 8
        """
    ).fetchall()

    featured_products = db.execute(
        """
        SELECT p.*, c.name AS category_name, c.slug AS category_slug
        FROM products p
        JOIN categories c ON c.id = p.category_id
        WHERE p.is_active = 1 AND p.is_featured = 1
        ORDER BY p.sold_count DESC, p.id DESC
        LIMIT 8
        """
    ).fetchall()

    newest_products = db.execute(
        """
        SELECT p.*, c.name AS category_name, c.slug AS category_slug
        FROM products p
        JOIN categories c ON c.id = p.category_id
        WHERE p.is_active = 1
        ORDER BY p.created_at DESC, p.id DESC
        LIMIT 8
        """
    ).fetchall()

    vouchers = db.execute(
        "SELECT * FROM vouchers WHERE is_active = 1 AND used_count < usage_limit ORDER BY id ASC LIMIT 4"
    ).fetchall()

    reviews = db.execute(
        """
        SELECT r.*, p.name AS product_name, p.slug AS product_slug
        FROM product_reviews r
        JOIN products p ON p.id = r.product_id
        WHERE r.is_visible = 1 AND r.rating >= 4
        ORDER BY r.created_at DESC
        LIMIT 4
        """
    ).fetchall()

    return render_template(
        "storefront/home.html",
        categories=categories,
        flash_products=flash_products,
        featured_products=featured_products,
        newest_products=newest_products,
        vouchers=vouchers,
        reviews=reviews,
        wishlist_ids=_user_wishlist_ids(db, user),
    )


@storefront_bp.route("/katalog")
def catalog():
    db = get_db()
    user = get_current_user()
    q = (request.args.get("q") or "").strip()
    category_slug = (request.args.get("kategori") or "").strip()
    sort = (request.args.get("urut") or "terlaris").strip()
    min_price = request.args.get("min_harga", type=int)
    max_price = request.args.get("max_harga", type=int)
    flash_only = request.args.get("flash") == "1"
    in_stock = request.args.get("stok") == "1"
    page = max(1, request.args.get("page", default=1, type=int))
    per_page = 12

    where = ["p.is_active = 1"]
    params: list = []

    if q:
        where.append("(p.name LIKE ? OR p.short_desc LIKE ? OR p.description LIKE ? OR p.sku LIKE ?)")
        like = f"%{q}%"
        params.extend([like, like, like, like])

    if category_slug:
        where.append("c.slug = ?")
        params.append(category_slug)

    if min_price is not None and min_price >= 0:
        where.append("p.price >= ?")
        params.append(min_price)

    if max_price is not None and max_price > 0:
        where.append("p.price <= ?")
        params.append(max_price)

    if flash_only:
        where.append("p.is_flash_sale = 1")

    if in_stock:
        where.append("p.stock > 0")

    order_map = {
        "terlaris": "p.sold_count DESC, p.id DESC",
        "terbaru": "p.created_at DESC, p.id DESC",
        "termurah": "p.price ASC, p.sold_count DESC",
        "termahal": "p.price DESC, p.sold_count DESC",
        "rating": "p.rating_avg DESC, p.review_count DESC",
    }
    order_sql = order_map.get(sort, order_map["terlaris"])
    where_sql = " AND ".join(where)

    total_count = db.execute(
        f"SELECT COUNT(*) FROM products p JOIN categories c ON c.id = p.category_id WHERE {where_sql}",
        params,
    ).fetchone()[0]

    total_pages = max(1, (total_count + per_page - 1) // per_page)
    page = min(page, total_pages)
    offset = (page - 1) * per_page

    products = db.execute(
        f"""
        SELECT p.*, c.name AS category_name, c.slug AS category_slug
        FROM products p
        JOIN categories c ON c.id = p.category_id
        WHERE {where_sql}
        ORDER BY {order_sql}
        LIMIT ? OFFSET ?
        """,
        params + [per_page, offset],
    ).fetchall()

    categories = db.execute(
        """
        SELECT c.*, COUNT(p.id) AS product_count
        FROM categories c
        LEFT JOIN products p ON p.category_id = c.id AND p.is_active = 1
        WHERE c.is_active = 1
        GROUP BY c.id
        ORDER BY c.sort_order ASC
        """
    ).fetchall()

    return render_template(
        "storefront/catalog.html",
        products=products,
        categories=categories,
        total_count=total_count,
        page=page,
        total_pages=total_pages,
        filters={
            "q": q,
            "kategori": category_slug,
            "urut": sort,
            "min_harga": min_price,
            "max_harga": max_price,
            "flash": flash_only,
            "stok": in_stock,
        },
        wishlist_ids=_user_wishlist_ids(db, user),
    )


@storefront_bp.route("/produk/<slug>")
def product_detail(slug: str):
    db = get_db()
    user = get_current_user()
    product = db.execute(
        """
        SELECT p.*, c.name AS category_name, c.slug AS category_slug
        FROM products p
        JOIN categories c ON c.id = p.category_id
        WHERE p.slug = ? AND p.is_active = 1
        """,
        (slug,),
    ).fetchone()
    if not product:
        abort(404)

    variants = db.execute(
        "SELECT * FROM product_variants WHERE product_id = ? AND is_active = 1 ORDER BY id ASC",
        (product["id"],),
    ).fetchall()
    images = db.execute(
        "SELECT * FROM product_images WHERE product_id = ? ORDER BY is_primary DESC, sort_order ASC, id ASC",
        (product["id"],),
    ).fetchall()
    reviews = db.execute(
        "SELECT * FROM product_reviews WHERE product_id = ? AND is_visible = 1 ORDER BY created_at DESC",
        (product["id"],),
    ).fetchall()
    related = db.execute(
        """
        SELECT p.*, c.name AS category_name, c.slug AS category_slug
        FROM products p
        JOIN categories c ON c.id = p.category_id
        WHERE p.category_id = ? AND p.id != ? AND p.is_active = 1
        ORDER BY p.sold_count DESC
        LIMIT 4
        """,
        (product["category_id"], product["id"]),
    ).fetchall()

    try:
        specs = json.loads(product["specifications_json"] or "{}")
    except Exception:
        specs = {}

    is_wishlisted = product["id"] in _user_wishlist_ids(db, user)
    sample_rates = calculate_shipping_options("Jawa Barat", int(product["weight_grams"]), int(product["price"]))

    return render_template(
        "storefront/product_detail.html",
        product=product,
        variants=variants,
        images=images,
        reviews=reviews,
        related=related,
        specs=specs,
        is_wishlisted=is_wishlisted,
        provinces=INDONESIAN_PROVINCES,
        sample_rates=sample_rates[:4],
        wishlist_ids=_user_wishlist_ids(db, user),
    )


@storefront_bp.route("/keranjang")
def cart_page():
    db = get_db()
    user = get_current_user()
    skey = get_or_create_cart_session_key()
    cart = get_cart_summary(db, skey, user["id"] if user else None)
    vouchers = db.execute(
        "SELECT * FROM vouchers WHERE is_active = 1 AND used_count < usage_limit ORDER BY min_purchase ASC"
    ).fetchall()
    return render_template("storefront/cart.html", cart=cart, vouchers=vouchers)


@storefront_bp.route("/checkout")
def checkout_page():
    db = get_db()
    user = get_current_user()
    skey = get_or_create_cart_session_key()
    cart = get_cart_summary(db, skey, user["id"] if user else None)
    if not cart["items"]:
        flash("Keranjang Anda masih kosong. Pilih produk terlebih dahulu.", "warning")
        return redirect(url_for("storefront.catalog"))

    addresses = []
    if user:
        addresses = db.execute(
            "SELECT * FROM user_addresses WHERE user_id = ? ORDER BY is_default DESC, id DESC",
            (user["id"],),
        ).fetchall()

    default_prov = addresses[0]["province"] if addresses else "Jawa Barat"
    shipping_options = calculate_shipping_options(
        default_prov,
        cart["total_weight_grams"],
        cart["subtotal"],
    )
    settings = get_store_settings(db)
    doku_creds = resolve_doku_credentials(settings)
    vouchers = db.execute(
        "SELECT * FROM vouchers WHERE is_active = 1 AND used_count < usage_limit ORDER BY min_purchase ASC"
    ).fetchall()

    return render_template(
        "storefront/checkout.html",
        cart=cart,
        addresses=addresses,
        provinces=INDONESIAN_PROVINCES,
        shipping_options=shipping_options,
        payment_channels=DOKU_PAYMENT_CHANNELS,
        doku_creds=doku_creds,
        vouchers=vouchers,
    )


@storefront_bp.route("/pembayaran/status/<invoice_number>")
def payment_status_page(invoice_number: str):
    db = get_db()
    order = db.execute("SELECT * FROM orders WHERE invoice_number = ?", (invoice_number,)).fetchone()
    if not order:
        abort(404)
    items = db.execute("SELECT * FROM order_items WHERE order_id = ?", (order["id"],)).fetchall()
    doku_tx = db.execute(
        "SELECT * FROM doku_transactions WHERE order_id = ? ORDER BY id DESC LIMIT 1",
        (order["id"],),
    ).fetchone()
    settings = get_store_settings(db)
    doku_creds = resolve_doku_credentials(settings)

    return render_template(
        "storefront/payment_status.html",
        order=order,
        items=items,
        doku_tx=doku_tx,
        doku_creds=doku_creds,
    )


@storefront_bp.route("/invoice/<invoice_number>")
def invoice_page(invoice_number: str):
    db = get_db()
    order = db.execute("SELECT * FROM orders WHERE invoice_number = ?", (invoice_number,)).fetchone()
    if not order:
        abort(404)
    items = db.execute("SELECT * FROM order_items WHERE order_id = ?", (order["id"],)).fetchall()
    doku_tx = db.execute(
        "SELECT * FROM doku_transactions WHERE order_id = ? ORDER BY id DESC LIMIT 1",
        (order["id"],),
    ).fetchone()
    return render_template("storefront/invoice.html", order=order, items=items, doku_tx=doku_tx)


@storefront_bp.route("/lacak-pesanan")
def track_order():
    db = get_db()
    inv = (request.args.get("invoice") or "").strip().upper()
    order = None
    items = []
    doku_tx = None
    if inv:
        order = db.execute("SELECT * FROM orders WHERE UPPER(invoice_number) = ?", (inv,)).fetchone()
        if order:
            items = db.execute("SELECT * FROM order_items WHERE order_id = ?", (order["id"],)).fetchall()
            doku_tx = db.execute(
                "SELECT * FROM doku_transactions WHERE order_id = ? ORDER BY id DESC LIMIT 1",
                (order["id"],),
            ).fetchone()
        else:
            flash(f"Pesanan dengan nomor invoice '{inv}' tidak ditemukan.", "warning")

    return render_template("storefront/track_order.html", query_invoice=inv, order=order, items=items, doku_tx=doku_tx)


@storefront_bp.route("/tentang")
def about_page():
    return render_template("storefront/about.html")
