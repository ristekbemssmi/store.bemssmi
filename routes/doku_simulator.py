import json
from flask import Blueprint, Response, abort, current_app, flash, redirect, render_template, request, url_for

from database.db import get_db, get_store_settings
from services.auth import verify_csrf_or_abort
from services.commerce import handle_doku_webhook
from services.doku import build_simulator_webhook_request, generate_qris_payload, generate_va_number, resolve_doku_credentials
from services.media import generate_qris_png_bytes


doku_sim_bp = Blueprint("doku_sim", __name__)


def _ensure_simulator_enabled() -> None:
    if not current_app.config.get("DOKU_ALLOW_SIMULATOR", True):
        abort(404)


@doku_sim_bp.route("/doku-simulator/<invoice_number>")
def simulator_page(invoice_number: str):
    _ensure_simulator_enabled()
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
    creds = resolve_doku_credentials(settings)
    va_numbers = {
        "VIRTUAL_ACCOUNT_BCA": generate_va_number(invoice_number, "VIRTUAL_ACCOUNT_BCA"),
        "VIRTUAL_ACCOUNT_BANK_MANDIRI": generate_va_number(invoice_number, "VIRTUAL_ACCOUNT_BANK_MANDIRI"),
        "VIRTUAL_ACCOUNT_BNI": generate_va_number(invoice_number, "VIRTUAL_ACCOUNT_BNI"),
        "VIRTUAL_ACCOUNT_BRI": generate_va_number(invoice_number, "VIRTUAL_ACCOUNT_BRI"),
        "ONLINE_TO_OFFLINE_ALFA": generate_va_number(invoice_number, "ONLINE_TO_OFFLINE_ALFA"),
    }

    try:
        req_headers = json.loads(doku_tx["request_headers_json"]) if doku_tx else {}
    except Exception:
        req_headers = {}

    return render_template(
        "doku/simulator.html",
        order=order,
        items=items,
        doku_tx=doku_tx,
        va_numbers=va_numbers,
        req_headers=req_headers,
        creds=creds,
    )


@doku_sim_bp.route("/doku-simulator/<invoice_number>/qris.png")
def simulator_qris_png(invoice_number: str):
    _ensure_simulator_enabled()
    db = get_db()
    order = db.execute("SELECT * FROM orders WHERE invoice_number = ?", (invoice_number,)).fetchone()
    if not order:
        abort(404)
    doku_tx = db.execute(
        "SELECT qris_payload FROM doku_transactions WHERE order_id = ? ORDER BY id DESC LIMIT 1",
        (order["id"],),
    ).fetchone()
    payload = (doku_tx["qris_payload"] if doku_tx and doku_tx["qris_payload"] else None) or generate_qris_payload(
        invoice_number, int(order["total_amount"])
    )
    png_bytes = generate_qris_png_bytes(payload)
    return Response(png_bytes, mimetype="image/png")


@doku_sim_bp.route("/doku-simulator/<invoice_number>/action", methods=["POST"])
def simulator_action(invoice_number: str):
    _ensure_simulator_enabled()
    verify_csrf_or_abort()
    db = get_db()
    order = db.execute("SELECT * FROM orders WHERE invoice_number = ?", (invoice_number,)).fetchone()
    if not order:
        abort(404)

    action_status = (request.form.get("action_status") or "SUCCESS").strip().upper()
    if action_status not in {"SUCCESS", "FAILED", "EXPIRED"}:
        action_status = "SUCCESS"
    payment_method = (request.form.get("payment_method") or order["payment_method_pref"] or "QRIS").strip()
    if payment_method == "ALL":
        payment_method = "QRIS"

    settings = get_store_settings(db)
    headers, body_bytes, _payload = build_simulator_webhook_request(
        order=dict(order),
        payment_method=payment_method,
        status=action_status,
        settings=settings,
        request_target="/api/doku/webhook",
    )

    status_code, res_data = handle_doku_webhook(
        db=db,
        headers=headers,
        raw_bytes=body_bytes,
        ip_address=request.remote_addr or "",
    )

    if status_code >= 400:
        flash(f"Webhook DOKU gagal diverifikasi: {res_data.get('error', status_code)}", "error")
    elif action_status == "SUCCESS":
        flash(f"Pembayaran via {payment_method} berhasil diverifikasi melalui Webhook DOKU!", "success")
    else:
        flash(f"Simulasi status pembayaran '{action_status}' berhasil dikirim ke Webhook DOKU.", "warning")

    return redirect(url_for("storefront.payment_status_page", invoice_number=invoice_number))
