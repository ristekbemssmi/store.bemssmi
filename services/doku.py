import base64
import hashlib
import hmac
import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import requests

from config import Config


DOKU_PAYMENT_CHANNELS = {
    "ALL": {
        "label": "Semua Metode DOKU (VA, QRIS, E-Wallet, Kartu)",
        "types": [
            "VIRTUAL_ACCOUNT_BCA",
            "VIRTUAL_ACCOUNT_BANK_MANDIRI",
            "VIRTUAL_ACCOUNT_BNI",
            "VIRTUAL_ACCOUNT_BRI",
            "VIRTUAL_ACCOUNT_PERMATA",
            "QRIS",
            "EMONEY_OVO",
            "EMONEY_DANA",
            "EMONEY_SHOPEEPAY",
            "ONLINE_TO_OFFLINE_ALFA",
            "CREDIT_CARD",
        ],
    },
    "VIRTUAL_ACCOUNT_BCA": {
        "label": "BCA Virtual Account",
        "types": ["VIRTUAL_ACCOUNT_BCA"],
    },
    "VIRTUAL_ACCOUNT_BANK_MANDIRI": {
        "label": "Mandiri Virtual Account",
        "types": ["VIRTUAL_ACCOUNT_BANK_MANDIRI"],
    },
    "VIRTUAL_ACCOUNT_BNI": {
        "label": "BNI Virtual Account",
        "types": ["VIRTUAL_ACCOUNT_BNI"],
    },
    "VIRTUAL_ACCOUNT_BRI": {
        "label": "BRI Virtual Account",
        "types": ["VIRTUAL_ACCOUNT_BRI"],
    },
    "QRIS": {
        "label": "QRIS (GoPay, OVO, DANA, ShopeePay, M-Banking)",
        "types": ["QRIS"],
    },
    "EMONEY_OVO": {
        "label": "OVO E-Wallet",
        "types": ["EMONEY_OVO"],
    },
    "EMONEY_DANA": {
        "label": "DANA E-Wallet",
        "types": ["EMONEY_DANA"],
    },
    "EMONEY_SHOPEEPAY": {
        "label": "ShopeePay",
        "types": ["EMONEY_SHOPEEPAY"],
    },
    "ONLINE_TO_OFFLINE_ALFA": {
        "label": "Alfamart / Gerai Retail",
        "types": ["ONLINE_TO_OFFLINE_ALFA"],
    },
    "CREDIT_CARD": {
        "label": "Kartu Kredit / Debit Visa & Mastercard",
        "types": ["CREDIT_CARD"],
    },
}


def utc_timestamp_iso() -> str:
    """Return UTC timestamp formatted per DOKU spec: YYYY-MM-DDTHH:MM:SSZ."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def compute_digest(body_bytes: bytes) -> str:
    """Compute Base64(SHA-256(body_bytes)) per DOKU Checkout API spec."""
    sha256_raw = hashlib.sha256(body_bytes).digest()
    return base64.b64encode(sha256_raw).decode("ascii")


def build_component_string(
    client_id: str,
    request_id: str,
    request_timestamp: str,
    request_target: str,
    digest: str,
) -> str:
    """Assemble exact newline-delimited component string without trailing newline."""
    return (
        f"Client-Id:{client_id}\n"
        f"Request-Id:{request_id}\n"
        f"Request-Timestamp:{request_timestamp}\n"
        f"Request-Target:{request_target}\n"
        f"Digest:{digest}"
    )


def compute_signature(component_string: str, secret_key: str) -> str:
    """Generate HMACSHA256=<Base64> signature using DOKU Secret Key."""
    mac = hmac.new(
        secret_key.encode("utf-8"),
        component_string.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return f"HMACSHA256={base64.b64encode(mac).decode('ascii')}"


def generate_doku_headers(
    client_id: str,
    secret_key: str,
    request_target: str,
    body_bytes: bytes,
    request_id: str | None = None,
    request_timestamp: str | None = None,
) -> tuple[dict[str, str], str]:
    """Generate complete DOKU headers and return (headers_dict, component_string)."""
    req_id = request_id or str(uuid.uuid4())
    req_ts = request_timestamp or utc_timestamp_iso()
    digest = compute_digest(body_bytes)
    component_str = build_component_string(
        client_id=client_id,
        request_id=req_id,
        request_timestamp=req_ts,
        request_target=request_target,
        digest=digest,
    )
    signature = compute_signature(component_str, secret_key)
    headers = {
        "Client-Id": client_id,
        "Request-Id": req_id,
        "Request-Timestamp": req_ts,
        "Digest": digest,
        "Signature": signature,
        "Content-Type": "application/json",
    }
    return headers, component_str


def verify_webhook_signature(
    headers: dict[str, str],
    raw_body_bytes: bytes,
    request_target: str,
    secret_key: str,
    expected_client_id: str = "",
) -> tuple[bool, dict[str, Any]]:
    """
    Verify incoming DOKU Non-SNAP HTTP Notification signature.
    Uses timing-safe comparison via hmac.compare_digest.
    """
    lowered = {k.lower(): v for k, v in headers.items()}
    client_id = lowered.get("client-id", "").strip()
    request_id = lowered.get("request-id", "").strip()
    request_timestamp = lowered.get("request-timestamp", "").strip()
    received_signature = lowered.get("signature", "").strip()

    if not all([client_id, request_id, request_timestamp, received_signature]):
        return False, {"reason": "Header DOKU tidak lengkap (Client-Id/Request-Id/Request-Timestamp/Signature)"}

    if expected_client_id and not hmac.compare_digest(client_id, expected_client_id):
        return False, {
            "reason": "Client-Id tidak cocok dengan konfigurasi toko",
            "received_client_id": client_id,
            "expected_client_id": expected_client_id,
        }

    computed_digest = compute_digest(raw_body_bytes)
    component_str = build_component_string(
        client_id=client_id,
        request_id=request_id,
        request_timestamp=request_timestamp,
        request_target=request_target,
        digest=computed_digest,
    )
    expected_signature = compute_signature(component_str, secret_key)
    is_valid = hmac.compare_digest(expected_signature, received_signature)

    return is_valid, {
        "client_id": client_id,
        "request_id": request_id,
        "request_timestamp": request_timestamp,
        "request_target": request_target,
        "computed_digest": computed_digest,
        "expected_signature": expected_signature,
        "received_signature": received_signature,
        "matched": is_valid,
    }


def resolve_doku_credentials(settings: dict[str, str]) -> dict[str, str]:
    """Resolve active DOKU mode and credentials from DB settings with Config fallbacks."""
    mode = (settings.get("doku_mode") or Config.DOKU_MODE or "simulator").strip().lower()
    if mode not in {"simulator", "sandbox", "production"}:
        mode = "simulator"

    client_id = (settings.get("doku_client_id") or Config.DOKU_CLIENT_ID or "").strip()
    secret_key = (settings.get("doku_secret_key") or Config.DOKU_SECRET_KEY or "").strip()

    if mode == "simulator":
        client_id = client_id or Config.DOKU_SIMULATOR_CLIENT_ID
        secret_key = secret_key or Config.DOKU_SIMULATOR_SECRET_KEY

    base_callback = (settings.get("doku_callback_base_url") or Config.DOKU_CALLBACK_BASE_URL or "http://127.0.0.1:5000").rstrip("/")
    due_minutes = int(settings.get("doku_payment_due_minutes") or "60")

    api_base = Config.DOKU_SANDBOX_BASE_URL if mode != "production" else Config.DOKU_PRODUCTION_BASE_URL
    jokul_js = Config.DOKU_JOKUL_JS_SANDBOX if mode != "production" else Config.DOKU_JOKUL_JS_PRODUCTION

    return {
        "mode": mode,
        "client_id": client_id,
        "secret_key": secret_key,
        "base_callback": base_callback,
        "due_minutes": str(due_minutes),
        "api_base": api_base,
        "jokul_js": jokul_js,
    }


def build_checkout_payload(
    order: dict[str, Any],
    order_items: list[dict[str, Any]],
    callback_url: str,
    payment_due_minutes: int = 60,
    payment_pref: str = "ALL",
) -> dict[str, Any]:
    """Build standard DOKU Checkout v1 payment payload."""
    line_items = [
        {
            "name": (
                f"{item['product_name']} ({item['variant_label']})"
                if item.get("variant_label")
                else item["product_name"]
            )[:100],
            "price": int(item["unit_price"]),
            "quantity": int(item["quantity"]),
        }
        for item in order_items
    ]
    if int(order["shipping_cost"]) > 0:
        line_items.append(
            {
                "name": f"Ongkir {order['courier_code']} - {order['courier_service']}"[:100],
                "price": int(order["shipping_cost"]),
                "quantity": 1,
            }
        )
    if int(order["discount_amount"]) > 0:
        # Note: DOKU line_items sum must match or discount can be reflected cleanly;
        # keep line_items informational or adjust cleanly when discount applies.
        pass

    channel_cfg = DOKU_PAYMENT_CHANNELS.get(payment_pref, DOKU_PAYMENT_CHANNELS["ALL"])

    payload: dict[str, Any] = {
        "order": {
            "amount": int(order["total_amount"]),
            "invoice_number": order["invoice_number"],
            "currency": "IDR",
            "callback_url": callback_url,
            "line_items": line_items,
        },
        "payment": {
            "payment_due_date": int(payment_due_minutes),
            "payment_method_types": channel_cfg["types"],
        },
        "customer": {
            "id": f"CUST-{order.get('user_id') or 'GUEST'}",
            "name": order["customer_name"][:100],
            "email": order["customer_email"][:100],
            "phone": order["customer_phone"][:20],
            "address": order["shipping_address"][:200],
            "country": "ID",
        },
    }
    return payload


def generate_va_number(invoice_number: str, channel: str = "VIRTUAL_ACCOUNT_BCA") -> str:
    """Create deterministic realistic Virtual Account number for simulator."""
    prefix_map = {
        "VIRTUAL_ACCOUNT_BCA": "19088",
        "VIRTUAL_ACCOUNT_BANK_MANDIRI": "89008",
        "VIRTUAL_ACCOUNT_BNI": "88088",
        "VIRTUAL_ACCOUNT_BRI": "26215",
        "VIRTUAL_ACCOUNT_PERMATA": "87708",
        "ONLINE_TO_OFFLINE_ALFA": "88888",
    }
    prefix = prefix_map.get(channel, "88899")
    digits = "".join(ch for ch in hashlib.sha256(invoice_number.encode()).hexdigest() if ch.isdigit())
    suffix = (digits + "123456789012")[:11]
    return f"{prefix}{suffix}"


def generate_qris_payload(invoice_number: str, amount: int, merchant_name: str = "BEM SSMI STORE") -> str:
    """Generate realistic QRIS EMVCo-formatted payload string for QR rendering."""
    clean_name = merchant_name.upper()[:25]
    inv_tag = invoice_number[-12:]
    return (
        f"00020101021226590014ID.CO.DOKU.WWW01189360089800001234560215{inv_tag:0<15}"
        f"520459995303360540{len(str(amount)):02d}{amount}5802ID"
        f"59{len(clean_name):02d}{clean_name}6007JAKARTA6105101106304A1B2"
    )


def initiate_doku_checkout(
    order: dict[str, Any],
    order_items: list[dict[str, Any]],
    settings: dict[str, str],
    base_url: str,
) -> dict[str, Any]:
    """
    Create a DOKU Checkout v1 payment session.
    - In 'sandbox' or 'production' mode: performs real HTTPS POST to DOKU Checkout API.
    - In 'simulator' mode: creates real signed payload + headers locally and returns simulator URL.
    """
    creds = resolve_doku_credentials(settings)
    mode = creds["mode"]
    effective_base = base_url.rstrip("/") if base_url else creds["base_callback"]
    callback_url = f"{effective_base}/pembayaran/status/{order['invoice_number']}"
    due_minutes = int(creds["due_minutes"])

    payload = build_checkout_payload(
        order=order,
        order_items=order_items,
        callback_url=callback_url,
        payment_due_minutes=due_minutes,
        payment_pref=order.get("payment_method_pref") or "ALL",
    )
    body_str = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    body_bytes = body_str.encode("utf-8")

    request_target = "/checkout/v1/payment"
    headers, component_str = generate_doku_headers(
        client_id=creds["client_id"],
        secret_key=creds["secret_key"],
        request_target=request_target,
        body_bytes=body_bytes,
    )

    expired_at = (datetime.now() + timedelta(minutes=due_minutes)).strftime("%Y-%m-%d %H:%M:%S")

    if mode in {"sandbox", "production"}:
        if not creds["client_id"] or not creds["secret_key"]:
            raise ValueError(
                f"Mode DOKU '{mode}' membutuhkan Client-Id dan Secret-Key pada Pengaturan DOKU atau .env."
            )
        endpoint = f"{creds['api_base']}{request_target}"
        resp = requests.post(endpoint, headers=headers, data=body_bytes, timeout=20)
        try:
            resp_json = resp.json()
        except Exception:
            resp_json = {"raw_text": resp.text}

        if resp.status_code >= 400:
            error_msg = resp_json.get("error", {}).get("message") if isinstance(resp_json, dict) else resp.text
            raise RuntimeError(f"DOKU API Error ({resp.status_code}): {error_msg or resp.text}")

        payment_url = (
            resp_json.get("response", {}).get("payment", {}).get("url")
            or resp_json.get("payment", {}).get("url")
            or ""
        )
        doku_uuid = (
            resp_json.get("response", {}).get("uuid")
            or resp_json.get("uuid")
            or ""
        )
        if not payment_url:
            raise RuntimeError(f"Respon DOKU tidak mengembalikan payment.url: {resp_json}")

        return {
            "mode": mode,
            "request_id": headers["Request-Id"],
            "doku_uuid": doku_uuid,
            "payment_url": payment_url,
            "va_number": "",
            "qris_payload": "",
            "expired_at": expired_at,
            "request_headers": headers,
            "request_body": payload,
            "response_body": resp_json,
            "component_string": component_str,
        }

    # Simulator Mode: locally emulates DOKU Checkout v1 response while keeping exact real signing
    sim_uuid = str(uuid.uuid4())
    sim_url = f"/doku-simulator/{order['invoice_number']}"
    pref = order.get("payment_method_pref") or "VIRTUAL_ACCOUNT_BCA"
    va_number = generate_va_number(order["invoice_number"], pref if pref != "ALL" else "VIRTUAL_ACCOUNT_BCA")
    qris_payload = generate_qris_payload(
        order["invoice_number"],
        int(order["total_amount"]),
        settings.get("store_name", "BEM SSMI STORE"),
    )
    sim_response = {
        "message": ["SUCCESS (DOKU Simulator Mode)"],
        "response": {
            "order": {
                "amount": str(int(order["total_amount"])),
                "invoice_number": order["invoice_number"],
                "currency": "IDR",
            },
            "payment": {
                "payment_method_types": payload["payment"]["payment_method_types"],
                "payment_due_date": due_minutes,
                "token_id": sim_uuid,
                "url": sim_url,
            },
            "uuid": sim_uuid,
        },
        "uuid": sim_uuid,
        "payment": {"url": sim_url},
    }

    return {
        "mode": "simulator",
        "request_id": headers["Request-Id"],
        "doku_uuid": sim_uuid,
        "payment_url": sim_url,
        "va_number": va_number,
        "qris_payload": qris_payload,
        "expired_at": expired_at,
        "request_headers": headers,
        "request_body": payload,
        "response_body": sim_response,
        "component_string": component_str,
    }


def build_simulator_webhook_request(
    order: dict[str, Any],
    payment_method: str,
    status: str,
    settings: dict[str, str],
    request_target: str = "/api/doku/webhook",
) -> tuple[dict[str, str], bytes, dict[str, Any]]:
    """Build an authentic signed DOKU HTTP Notification webhook payload + headers."""
    creds = resolve_doku_credentials(settings)
    reference = f"DOKU-{datetime.now().strftime('%y%m%d')}-{uuid.uuid4().hex[:8].upper()}"

    payload = {
        "service": {"id": "ONLINE_PAYMENT", "name": "DOKU Checkout"},
        "acquirer": {"id": payment_method, "name": payment_method.replace("_", " ")},
        "channel": {"id": payment_method, "name": payment_method.replace("_", " ")},
        "order": {
            "invoice_number": order["invoice_number"],
            "amount": int(order["total_amount"]),
            "currency": "IDR",
        },
        "transaction": {
            "status": status,  # SUCCESS | FAILED | EXPIRED
            "date": utc_timestamp_iso(),
            "original_request_id": str(uuid.uuid4()),
            "payment_method": payment_method,
            "reference": reference,
        },
        "customer": {
            "name": order["customer_name"],
            "email": order["customer_email"],
        },
    }

    body_bytes = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    headers, _ = generate_doku_headers(
        client_id=creds["client_id"],
        secret_key=creds["secret_key"],
        request_target=request_target,
        body_bytes=body_bytes,
    )
    return headers, body_bytes, payload
