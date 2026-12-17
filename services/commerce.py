import json
import sqlite3
import uuid
from datetime import datetime
from typing import Any

from database.db import get_store_settings, log_audit
from services.doku import initiate_doku_checkout, resolve_doku_credentials, verify_webhook_signature
from services.shipping import find_shipping_rate


def format_rupiah(value: int | float | None) -> str:
    """Format numeric value as Indonesian Rupiah, e.g., Rp 185.000."""
    num = int(round(value or 0))
    return f"Rp {num:,}".replace(",", ".")


def get_cart_summary(db: sqlite3.Connection, session_key: str, user_id: int | None) -> dict[str, Any]:
    """Fetch cart items with live product/variant pricing and stock metadata."""
    if user_id:
        rows = db.execute(
            """
            SELECT
                c.id AS cart_id,
                c.quantity,
                c.note,
                p.id AS product_id,
                p.name,
                p.slug,
                p.sku AS product_sku,
                p.price AS base_price,
                p.compare_at_price,
                p.weight_grams,
                p.stock AS product_stock,
                p.image_url,
                p.is_active AS product_active,
                v.id AS variant_id,
                v.variant_name,
                v.variant_value,
                v.sku AS variant_sku,
                v.price_diff,
                v.stock AS variant_stock
            FROM cart_items c
            JOIN products p ON p.id = c.product_id
            LEFT JOIN product_variants v ON v.id = c.variant_id
            WHERE (c.user_id = ? OR (c.session_key = ? AND c.user_id IS NULL))
            ORDER BY c.created_at DESC, c.id DESC
            """,
            (user_id, session_key),
        ).fetchall()
    else:
        rows = db.execute(
            """
            SELECT
                c.id AS cart_id,
                c.quantity,
                c.note,
                p.id AS product_id,
                p.name,
                p.slug,
                p.sku AS product_sku,
                p.price AS base_price,
                p.compare_at_price,
                p.weight_grams,
                p.stock AS product_stock,
                p.image_url,
                p.is_active AS product_active,
                v.id AS variant_id,
                v.variant_name,
                v.variant_value,
                v.sku AS variant_sku,
                v.price_diff,
                v.stock AS variant_stock
            FROM cart_items c
            JOIN products p ON p.id = c.product_id
            LEFT JOIN product_variants v ON v.id = c.variant_id
            WHERE c.session_key = ? AND c.user_id IS NULL
            ORDER BY c.created_at DESC, c.id DESC
            """,
            (session_key,),
        ).fetchall()

    items = []
    subtotal = 0
    total_qty = 0
    total_weight = 0

    for row in rows:
        if not row["product_active"]:
            continue
        unit_price = int(row["base_price"]) + int(row["price_diff"] or 0)
        avail_stock = int(row["variant_stock"] if row["variant_id"] is not None else row["product_stock"])
        qty = min(int(row["quantity"]), max(avail_stock, 1)) if avail_stock > 0 else int(row["quantity"])
        line_total = unit_price * qty
        line_weight = int(row["weight_grams"]) * qty

        subtotal += line_total
        total_qty += qty
        total_weight += line_weight

        items.append(
            {
                "cart_id": row["cart_id"],
                "product_id": row["product_id"],
                "variant_id": row["variant_id"],
                "name": row["name"],
                "slug": row["slug"],
                "sku": row["variant_sku"] or row["product_sku"],
                "variant_label": row["variant_value"] or "",
                "unit_price": unit_price,
                "unit_price_formatted": format_rupiah(unit_price),
                "quantity": qty,
                "available_stock": avail_stock,
                "weight_grams": int(row["weight_grams"]),
                "line_total": line_total,
                "line_total_formatted": format_rupiah(line_total),
                "image_url": row["image_url"],
                "note": row["note"] or "",
                "out_of_stock": avail_stock <= 0,
            }
        )

    return {
        "items": items,
        "item_count": total_qty,
        "unique_count": len(items),
        "subtotal": subtotal,
        "subtotal_formatted": format_rupiah(subtotal),
        "total_weight_grams": total_weight,
    }


def validate_voucher(db: sqlite3.Connection, code: str, subtotal: int) -> tuple[bool, dict[str, Any]]:
    """Validate voucher code against eligibility, quota, dates, and min purchase."""
    clean_code = (code or "").strip().upper()
    if not clean_code:
        return False, {"error": "Kode voucher tidak boleh kosong."}

    v = db.execute("SELECT * FROM vouchers WHERE UPPER(code) = ?", (clean_code,)).fetchone()
    if not v or not v["is_active"]:
        return False, {"error": f"Voucher '{clean_code}' tidak ditemukan atau sedang nonaktif."}

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if v["valid_from"] and now_str < v["valid_from"]:
        return False, {"error": "Periode promo voucher ini belum dimulai."}
    if v["valid_until"] and now_str > v["valid_until"]:
        return False, {"error": f"Voucher '{clean_code}' sudah kedaluwarsa."}
    if int(v["used_count"]) >= int(v["usage_limit"]):
        return False, {"error": f"Kuota penggunaan voucher '{clean_code}' sudah habis."}
    if subtotal < int(v["min_purchase"]):
        return False, {
            "error": f"Minimum belanja untuk voucher ini adalah {format_rupiah(v['min_purchase'])}."
        }

    if v["discount_type"] == "percent":
        discount = int(round(subtotal * int(v["discount_value"]) / 100.0))
        if v["max_discount"]:
            discount = min(discount, int(v["max_discount"]))
    else:
        discount = int(v["discount_value"])

    discount = min(discount, subtotal)
    return True, {
        "code": v["code"],
        "title": v["title"],
        "discount_type": v["discount_type"],
        "discount_value": int(v["discount_value"]),
        "discount_amount": discount,
        "discount_formatted": format_rupiah(discount),
    }


def generate_invoice_number() -> str:
    """Create unique readable BEM SSMI invoice code."""
    date_part = datetime.now().strftime("%Y%m%d")
    rand_part = uuid.uuid4().hex[:6].upper()
    return f"INV-SSMI-{date_part}-{rand_part}"


def create_order_and_doku_session(
    db: sqlite3.Connection,
    session_key: str,
    user: dict | None,
    form_data: dict[str, Any],
    base_url: str,
    ip_address: str = "",
) -> dict[str, Any]:
    """
    Atomically verify stock, compute server-side totals, create order + order_items,
    clear cart, and initiate DOKU Checkout payment session.
    """
    user_id = user["id"] if user else None
    cart = get_cart_summary(db, session_key, user_id)
    if not cart["items"]:
        raise ValueError("Keranjang belanja Anda masih kosong.")

    customer_name = (form_data.get("customer_name") or "").strip()
    customer_email = (form_data.get("customer_email") or "").strip()
    customer_phone = (form_data.get("customer_phone") or "").strip()
    province = (form_data.get("shipping_province") or "").strip()
    city = (form_data.get("shipping_city") or "").strip()
    district = (form_data.get("shipping_district") or "").strip()
    postal_code = (form_data.get("shipping_postal_code") or "").strip()
    address = (form_data.get("shipping_address") or "").strip()
    courier_choice = (form_data.get("courier_option") or "").strip()
    voucher_code = (form_data.get("voucher_code") or "").strip().upper()
    payment_pref = (form_data.get("payment_method_pref") or "ALL").strip()
    notes = (form_data.get("notes") or "").strip()

    if not all([customer_name, customer_email, customer_phone, province, city, address]):
        raise ValueError("Lengkapi seluruh data penerima dan alamat pengiriman terlebih dahulu.")

    if "::" not in courier_choice:
        raise ValueError("Pilih layanan ekspedisi / pengiriman terlebih dahulu.")
    courier_code, courier_service = courier_choice.split("::", 1)

    shipping_opt = find_shipping_rate(
        province_name=province,
        total_weight_grams=cart["total_weight_grams"],
        courier_code=courier_code,
        courier_service=courier_service,
        subtotal=cart["subtotal"],
    )
    if not shipping_opt:
        raise ValueError("Layanan pengiriman yang dipilih tidak tersedia untuk tujuan ini.")

    discount_amount = 0
    applied_voucher = ""
    if voucher_code:
        ok, vres = validate_voucher(db, voucher_code, cart["subtotal"])
        if not ok:
            raise ValueError(vres["error"])
        discount_amount = int(vres["discount_amount"])
        applied_voucher = vres["code"]

    shipping_cost = int(shipping_opt["cost"])
    total_amount = max(1000, cart["subtotal"] - discount_amount + shipping_cost)
    invoice_number = generate_invoice_number()

    # Begin atomic stock reservation & order insertion
    db.execute("BEGIN IMMEDIATE;")
    try:
        verified_items = []
        for item in cart["items"]:
            pid = item["product_id"]
            vid = item["variant_id"]
            qty = int(item["quantity"])
            p_row = db.execute("SELECT id, name, sku, price, stock, is_active FROM products WHERE id = ?", (pid,)).fetchone()
            if not p_row or not p_row["is_active"]:
                raise ValueError(f"Produk '{item['name']}' sedang tidak tersedia.")

            if vid is not None:
                v_row = db.execute(
                    "SELECT id, variant_value, sku, price_diff, stock, is_active FROM product_variants WHERE id = ? AND product_id = ?",
                    (vid, pid),
                ).fetchone()
                if not v_row or not v_row["is_active"]:
                    raise ValueError(f"Varian '{item['variant_label']}' untuk {p_row['name']} tidak tersedia.")
                if int(v_row["stock"]) < qty:
                    raise ValueError(f"Stok varian '{v_row['variant_value']}' ({p_row['name']}) hanya tersisa {v_row['stock']}.")
                unit_price = int(p_row["price"]) + int(v_row["price_diff"])
                db.execute("UPDATE product_variants SET stock = stock - ? WHERE id = ?", (qty, vid))
                db.execute("UPDATE products SET stock = MAX(0, stock - ?), updated_at = datetime('now', 'localtime') WHERE id = ?", (qty, pid))
                v_label = v_row["variant_value"]
                item_sku = v_row["sku"]
            else:
                if int(p_row["stock"]) < qty:
                    raise ValueError(f"Stok '{p_row['name']}' hanya tersisa {p_row['stock']}.")
                unit_price = int(p_row["price"])
                db.execute("UPDATE products SET stock = stock - ?, updated_at = datetime('now', 'localtime') WHERE id = ?", (qty, pid))
                v_label = ""
                item_sku = p_row["sku"]

            verified_items.append(
                {
                    "product_id": pid,
                    "variant_id": vid,
                    "product_name": p_row["name"],
                    "variant_label": v_label,
                    "sku": item_sku,
                    "image_url": item["image_url"],
                    "unit_price": unit_price,
                    "quantity": qty,
                    "subtotal": unit_price * qty,
                }
            )

        if applied_voucher:
            db.execute(
                "UPDATE vouchers SET used_count = used_count + 1 WHERE code = ? AND used_count < usage_limit",
                (applied_voucher,),
            )

        cur = db.execute(
            """
            INSERT INTO orders (
                invoice_number, user_id, customer_name, customer_email, customer_phone,
                shipping_province, shipping_city, shipping_district, shipping_postal_code, shipping_address,
                courier_code, courier_service, shipping_cost, subtotal, discount_amount, voucher_code,
                total_amount, payment_method_pref, status, notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending_payment', ?)
            """,
            (
                invoice_number,
                user_id,
                customer_name,
                customer_email,
                customer_phone,
                province,
                city,
                district,
                postal_code,
                address,
                shipping_opt["code"],
                shipping_opt["service"],
                shipping_cost,
                cart["subtotal"],
                discount_amount,
                applied_voucher,
                total_amount,
                payment_pref,
                notes,
            ),
        )
        order_id = cur.lastrowid

        for vi in verified_items:
            db.execute(
                """
                INSERT INTO order_items (
                    order_id, product_id, variant_id, product_name, variant_label,
                    sku, image_url, unit_price, quantity, subtotal
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id,
                    vi["product_id"],
                    vi["variant_id"],
                    vi["product_name"],
                    vi["variant_label"],
                    vi["sku"],
                    vi["image_url"],
                    vi["unit_price"],
                    vi["quantity"],
                    vi["subtotal"],
                ),
            )

        if user_id:
            db.execute("DELETE FROM cart_items WHERE user_id = ? OR (session_key = ? AND user_id IS NULL)", (user_id, session_key))
        else:
            db.execute("DELETE FROM cart_items WHERE session_key = ? AND user_id IS NULL", (session_key,))

        db.commit()
    except Exception:
        db.rollback()
        raise

    # Initiate DOKU Checkout session
    order_row = dict(db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone())
    settings = get_store_settings(db)
    doku_session = initiate_doku_checkout(
        order=order_row,
        order_items=verified_items,
        settings=settings,
        base_url=base_url,
    )

    db.execute(
        """
        INSERT INTO doku_transactions (
            order_id, invoice_number, request_id, doku_uuid, mode, payment_url,
            payment_method, va_number, qris_payload, status, amount,
            request_headers_json, request_body_json, response_body_json, expired_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING', ?, ?, ?, ?, ?)
        """,
        (
            order_id,
            invoice_number,
            doku_session["request_id"],
            doku_session["doku_uuid"],
            doku_session["mode"],
            doku_session["payment_url"],
            payment_pref,
            doku_session.get("va_number", ""),
            doku_session.get("qris_payload", ""),
            total_amount,
            json.dumps(doku_session["request_headers"], ensure_ascii=False),
            json.dumps(doku_session["request_body"], ensure_ascii=False),
            json.dumps(doku_session["response_body"], ensure_ascii=False),
            doku_session["expired_at"],
        ),
    )
    log_audit(
        db,
        actor_type="customer" if user_id else "guest",
        actor_id=str(user_id or customer_email),
        action="CREATE_ORDER_DOKU",
        target_type="order",
        target_id=invoice_number,
        details_json=json.dumps({"total": total_amount, "mode": doku_session["mode"], "payment_url": doku_session["payment_url"]}),
        ip_address=ip_address,
    )
    db.commit()

    return {
        "order": order_row,
        "doku": doku_session,
    }


def apply_doku_webhook_result(
    db: sqlite3.Connection,
    payload: dict[str, Any],
    headers: dict[str, str],
    signature_verified: bool,
    ip_address: str = "",
) -> dict[str, Any]:
    """
    Idempotently apply DOKU HTTP Notification webhook result to order and doku_transactions.
    Restores stock if transaction fails/expires from pending_payment.
    """
    order_obj = payload.get("order") or {}
    tx_obj = payload.get("transaction") or {}
    channel_obj = payload.get("channel") or payload.get("acquirer") or {}

    invoice_number = (order_obj.get("invoice_number") or "").strip()
    tx_status = (tx_obj.get("status") or order_obj.get("status") or "").strip().upper()
    payment_method = (
        tx_obj.get("payment_method")
        or channel_obj.get("id")
        or "DOKU_CHECKOUT"
    )
    paid_amount = int(order_obj.get("amount") or 0)

    if not invoice_number:
        raise ValueError("Payload webhook DOKU tidak memiliki order.invoice_number")

    order = db.execute("SELECT * FROM orders WHERE invoice_number = ?", (invoice_number,)).fetchone()
    if not order:
        raise LookupError(f"Pesanan {invoice_number} tidak ditemukan.")

    if paid_amount and paid_amount != int(order["total_amount"]):
        raise ValueError(f"Nominal webhook ({paid_amount}) tidak sesuai total pesanan ({order['total_amount']}).")

    doku_tx = db.execute(
        "SELECT * FROM doku_transactions WHERE invoice_number = ? ORDER BY id DESC LIMIT 1",
        (invoice_number,),
    ).fetchone()

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    headers_json = json.dumps(dict(headers), ensure_ascii=False)
    body_json = json.dumps(payload, ensure_ascii=False)

    # Idempotency check: already finalized as paid/processing/shipped/completed
    if order["status"] in {"paid", "processing", "shipped", "completed"} and tx_status == "SUCCESS":
        return {"invoice_number": invoice_number, "status": order["status"], "idempotent": True}

    db.execute("BEGIN IMMEDIATE;")
    try:
        if tx_status == "SUCCESS":
            db.execute(
                """
                UPDATE orders
                SET status = 'paid',
                    payment_channel = ?,
                    paid_at = COALESCE(paid_at, ?),
                    updated_at = ?
                WHERE id = ?
                """,
                (payment_method, now_str, now_str, order["id"]),
            )
            if doku_tx:
                db.execute(
                    """
                    UPDATE doku_transactions
                    SET status = 'SUCCESS',
                        payment_method = ?,
                        webhook_headers_json = ?,
                        webhook_body_json = ?,
                        signature_verified = ?,
                        paid_at = COALESCE(paid_at, ?),
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (payment_method, headers_json, body_json, int(signature_verified), now_str, now_str, doku_tx["id"]),
                )
            # Increment sold_count on products
            items = db.execute("SELECT product_id, quantity FROM order_items WHERE order_id = ?", (order["id"],)).fetchall()
            for it in items:
                if it["product_id"]:
                    db.execute(
                        "UPDATE products SET sold_count = sold_count + ? WHERE id = ?",
                        (int(it["quantity"]), it["product_id"]),
                    )
            new_status = "paid"
        elif tx_status in {"EXPIRED", "FAILED", "CANCELLED"}:
            mapped_order_status = "expired" if tx_status == "EXPIRED" else "cancelled"
            mapped_tx_status = "EXPIRED" if tx_status == "EXPIRED" else "FAILED"
            if order["status"] == "pending_payment":
                # Restore reserved stock
                items = db.execute(
                    "SELECT product_id, variant_id, quantity FROM order_items WHERE order_id = ?",
                    (order["id"],),
                ).fetchall()
                for it in items:
                    qty = int(it["quantity"])
                    if it["variant_id"]:
                        db.execute("UPDATE product_variants SET stock = stock + ? WHERE id = ?", (qty, it["variant_id"]))
                    if it["product_id"]:
                        db.execute("UPDATE products SET stock = stock + ? WHERE id = ?", (qty, it["product_id"]))

                db.execute(
                    "UPDATE orders SET status = ?, updated_at = ? WHERE id = ?",
                    (mapped_order_status, now_str, order["id"]),
                )
            if doku_tx:
                db.execute(
                    """
                    UPDATE doku_transactions
                    SET status = ?,
                        webhook_headers_json = ?,
                        webhook_body_json = ?,
                        signature_verified = ?,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (mapped_tx_status, headers_json, body_json, int(signature_verified), now_str, doku_tx["id"]),
                )
            new_status = mapped_order_status
        else:
            new_status = order["status"]

        log_audit(
            db,
            actor_type="doku_webhook",
            actor_id=payment_method,
            action=f"DOKU_WEBHOOK_{tx_status}",
            target_type="order",
            target_id=invoice_number,
            details_json=json.dumps({"signature_verified": signature_verified, "new_status": new_status}),
            ip_address=ip_address,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {"invoice_number": invoice_number, "status": new_status, "idempotent": False}


def handle_doku_webhook(
    db: sqlite3.Connection,
    headers: dict[str, str],
    raw_bytes: bytes,
    ip_address: str = "",
) -> tuple[int, dict[str, Any]]:
    """Verify incoming DOKU webhook HMAC signature and idempotently settle order."""
    settings = get_store_settings(db)
    creds = resolve_doku_credentials(settings)
    is_valid, verify_info = verify_webhook_signature(
        headers=headers,
        raw_body_bytes=raw_bytes,
        request_target="/api/doku/webhook",
        secret_key=creds["secret_key"],
        expected_client_id=creds["client_id"],
    )
    if not is_valid:
        log_audit(
            db,
            actor_type="doku_webhook",
            action="DOKU_WEBHOOK_INVALID_SIGNATURE",
            details_json=json.dumps(verify_info, ensure_ascii=False),
            ip_address=ip_address,
        )
        db.commit()
        return 401, {"ok": False, "error": "Signature DOKU tidak valid.", "detail": verify_info}

    try:
        payload = json.loads(raw_bytes.decode("utf-8"))
    except Exception:
        return 400, {"ok": False, "error": "Invalid JSON body."}

    try:
        result = apply_doku_webhook_result(
            db=db,
            payload=payload,
            headers=headers,
            signature_verified=True,
            ip_address=ip_address,
        )
    except LookupError as exc:
        return 404, {"ok": False, "error": str(exc)}
    except ValueError as exc:
        return 400, {"ok": False, "error": str(exc)}

    return 200, {"ok": True, **result}
