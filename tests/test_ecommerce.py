import json
import os
import tempfile
from pathlib import Path

import pytest

from app import create_app
from database.db import connect_db
from services.doku import build_simulator_webhook_request, compute_digest, generate_doku_headers, verify_webhook_signature


@pytest.fixture()
def client():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = str(Path(tmpdir) / "test_ecommerce.db")
        app = create_app(
            {
                "TESTING": True,
                "DATABASE_PATH": db_path,
                "SECRET_KEY": "test-secret",
                "WTF_CSRF_ENABLED": False,
            }
        )
        with app.test_client() as test_client:
            yield test_client, app, db_path


def _extract_csrf(html_bytes: bytes) -> str:
    html = html_bytes.decode("utf-8")
    marker = 'name="csrf-token" content="'
    if marker in html:
        return html.split(marker, 1)[1].split('"', 1)[0]
    marker2 = 'name="csrf_token" value="'
    return html.split(marker2, 1)[1].split('"', 1)[0]


def test_storefront_pages_render(client):
    c, _, _ = client
    for path in [
        "/",
        "/katalog",
        "/katalog?q=Hoodie&kategori=apparel-jaket",
        "/produk/hoodie-official-kabinet-bem-ssmi-2026",
        "/keranjang",
        "/lacak-pesanan",
        "/lacak-pesanan?invoice=INV-SSMI-20261214-1001",
        "/invoice/INV-SSMI-20261214-1001",
        "/tentang",
        "/login",
        "/register",
    ]:
        resp = c.get(path)
        assert resp.status_code == 200, f"{path} failed with {resp.status_code}"


def test_doku_signature_generation_and_verification():
    payload = {"order": {"invoice_number": "INV-TEST-1", "amount": 150000}}
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    headers, comp = generate_doku_headers(
        client_id="MCH-TEST-123",
        secret_key="SK-SECRET-XYZ",
        request_target="/api/doku/webhook",
        body_bytes=raw,
    )
    assert headers["Digest"] == compute_digest(raw)
    assert headers["Signature"].startswith("HMACSHA256=")
    assert "Client-Id:MCH-TEST-123\n" in comp
    assert not comp.endswith("\n")

    ok, info = verify_webhook_signature(
        headers=headers,
        raw_body_bytes=raw,
        request_target="/api/doku/webhook",
        secret_key="SK-SECRET-XYZ",
        expected_client_id="MCH-TEST-123",
    )
    assert ok is True
    assert info["matched"] is True

    # Tampered body fails signature check
    ok_tampered, _ = verify_webhook_signature(
        headers=headers,
        raw_body_bytes=b'{"order":{"invoice_number":"INV-TEST-1","amount":1}}',
        request_target="/api/doku/webhook",
        secret_key="SK-SECRET-XYZ",
        expected_client_id="MCH-TEST-123",
    )
    assert ok_tampered is False


def test_full_checkout_doku_webhook_and_stock_integrity(client):
    c, _, db_path = client
    home_resp = c.get("/")
    csrf = _extract_csrf(home_resp.data)

    # Check initial stock of hoodie variant M (id 1)
    conn = connect_db(db_path)
    p_row = conn.execute("SELECT id, stock FROM products WHERE sku = 'BEM-HD-001'").fetchone()
    v_row = conn.execute("SELECT id, stock FROM product_variants WHERE product_id = ? LIMIT 1", (p_row["id"],)).fetchone()
    initial_p_stock = int(p_row["stock"])
    initial_v_stock = int(v_row["stock"])
    conn.close()

    # Add 2 units to cart
    res = c.post(
        "/api/cart/add",
        json={"product_id": p_row["id"], "variant_id": v_row["id"], "quantity": 2},
        headers={"X-CSRF-Token": csrf},
    )
    assert res.status_code == 200
    data = res.get_json()
    assert data["ok"] is True
    assert data["cart"]["item_count"] == 2

    # Validate voucher BEMSSMI10
    v_res = c.post(
        "/api/vouchers/check",
        json={"code": "BEMSSMI10"},
        headers={"X-CSRF-Token": csrf},
    )
    assert v_res.status_code == 200
    assert v_res.get_json()["voucher"]["discount_amount"] == 37000  # 10% of 2*185000 = 37000

    # Submit checkout
    chk_res = c.post(
        "/api/checkout",
        json={
            "customer_name": "Tester BEM",
            "customer_email": "tester@bemssmi.id",
            "customer_phone": "081200001111",
            "shipping_province": "Jawa Barat",
            "shipping_city": "Depok",
            "shipping_district": "Beji",
            "shipping_postal_code": "16424",
            "shipping_address": "Jl. Kampus Baru No. 1",
            "courier_option": "JNE::REG (Reguler)",
            "voucher_code": "BEMSSMI10",
            "payment_method_pref": "QRIS",
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert chk_res.status_code == 200
    chk_json = chk_res.get_json()
    assert chk_json["ok"] is True
    inv = chk_json["invoice_number"]
    assert chk_json["payment_url"] == f"/doku-simulator/{inv}"

    # Verify stock decremented immediately upon order reservation
    conn = connect_db(db_path)
    p_after = conn.execute("SELECT stock FROM products WHERE id = ?", (p_row["id"],)).fetchone()["stock"]
    v_after = conn.execute("SELECT stock FROM product_variants WHERE id = ?", (v_row["id"],)).fetchone()["stock"]
    order = dict(conn.execute("SELECT * FROM orders WHERE invoice_number = ?", (inv,)).fetchone())
    conn.close()
    assert p_after == initial_p_stock - 2
    assert v_after == initial_v_stock - 2
    assert order["status"] == "pending_payment"

    # Reject forged webhook with invalid signature
    forged = c.post(
        "/api/doku/webhook",
        data=json.dumps({"order": {"invoice_number": inv, "amount": order["total_amount"]}, "transaction": {"status": "SUCCESS"}}),
        headers={
            "Client-Id": "MCH-SIMULATOR-BEMSSMI",
            "Request-Id": "bad-id",
            "Request-Timestamp": "2026-12-16T00:00:00Z",
            "Signature": "HMACSHA256=INVALID==",
        },
        content_type="application/json",
    )
    assert forged.status_code == 401

    # Send authentic signed DOKU Simulator webhook
    sim_resp = c.post(
        f"/doku-simulator/{inv}/action",
        data={"csrf_token": csrf, "payment_method": "QRIS", "action_status": "SUCCESS"},
        follow_redirects=False,
    )
    assert sim_resp.status_code == 302

    # Verify order is now PAID and DOKU transaction signature_verified=1
    conn = connect_db(db_path)
    updated_order = conn.execute("SELECT status, payment_channel FROM orders WHERE invoice_number = ?", (inv,)).fetchone()
    tx = conn.execute("SELECT status, signature_verified FROM doku_transactions WHERE invoice_number = ?", (inv,)).fetchone()
    conn.close()
    assert updated_order["status"] == "paid"
    assert updated_order["payment_channel"] == "QRIS"
    assert tx["status"] == "SUCCESS"
    assert tx["signature_verified"] == 1


def test_admin_auth_and_product_crud(client):
    c, _, db_path = client
    # Unauthenticated access to /admin redirects to login
    unauth = c.get("/admin/", follow_redirects=False)
    assert unauth.status_code == 302

    login_page = c.get("/login")
    csrf = _extract_csrf(login_page.data)

    # Login as Admin
    login_resp = c.post(
        "/login",
        data={"csrf_token": csrf, "email": "admin@bemssmi.id", "password": "AdminBemSSMI2026!"},
        follow_redirects=True,
    )
    assert login_resp.status_code == 200
    assert "Dashboard Analitik" in login_resp.get_data(as_text=True)

    # Create a new product with variants via Admin Product Form
    form_page = c.get("/admin/produk/tambah")
    csrf = _extract_csrf(form_page.data)
    create_resp = c.post(
        "/admin/produk/tambah",
        data={
            "csrf_token": csrf,
            "name": "Jaket Windbreaker BEM SSMI Test",
            "sku": "BEM-WB-999",
            "category_id": "1",
            "price": "175000",
            "compare_at_price": "210000",
            "weight_grams": "400",
            "stock": "10",
            "short_desc": "Jaket windbreaker ringan tahan angin.",
            "description": "Deskripsi lengkap windbreaker test.",
            "is_active": "1",
            "is_featured": "1",
            "variant_name[]": ["Ukuran", "Ukuran"],
            "variant_value[]": ["M - Hitam", "L - Hitam"],
            "variant_sku[]": ["BEM-WB-999-M", "BEM-WB-999-L"],
            "variant_price_diff[]": ["0", "5000"],
            "variant_stock[]": ["7", "8"],
            "spec_key[]": ["Material"],
            "spec_value[]": ["Taslan Waterproof"],
        },
        follow_redirects=True,
    )
    assert create_resp.status_code == 200
    assert "Jaket Windbreaker BEM SSMI Test" in create_resp.get_data(as_text=True)

    # Verify new product is visible in storefront catalog & sum of variant stocks = 15
    conn = connect_db(db_path)
    new_prod = conn.execute("SELECT id, slug, stock FROM products WHERE sku = 'BEM-WB-999'").fetchone()
    conn.close()
    assert new_prod is not None
    assert new_prod["stock"] == 15

    detail_resp = c.get(f"/produk/{new_prod['slug']}")
    assert detail_resp.status_code == 200
    assert "Taslan Waterproof" in detail_resp.get_data(as_text=True)

    # Test DOKU Signature Diagnostic API
    sig_res = c.post("/admin/doku/test-signature", headers={"X-CSRF-Token": csrf})
    assert sig_res.status_code == 200
    assert sig_res.get_json()["headers"]["Signature"].startswith("HMACSHA256=")

    # Verify all Admin panel pages load cleanly and order tracking update works
    for admin_path in [
        "/admin/",
        "/admin/produk",
        "/admin/kategori",
        "/admin/pesanan",
        "/admin/pesanan/INV-SSMI-20261216-1003",
        "/admin/pesanan/INV-SSMI-20261216-1003/label",
        "/admin/voucher",
        "/admin/pelanggan",
        "/admin/pengaturan",
        "/admin/doku-logs",
    ]:
        aresp = c.get(admin_path)
        assert aresp.status_code == 200, f"{admin_path} failed with {aresp.status_code}"

    # Update order status & resi via Admin form
    ord_page = c.get("/admin/pesanan/INV-SSMI-20261216-1003")
    csrf = _extract_csrf(ord_page.data)
    upd = c.post(
        "/admin/pesanan/INV-SSMI-20261216-1003",
        data={"csrf_token": csrf, "status": "shipped", "tracking_number": "RESI-TEST-7788", "notes": "Dikirim via Test"},
        follow_redirects=True,
    )
    assert upd.status_code == 200
    assert "RESI-TEST-7788" in upd.get_data(as_text=True)

    # Verify React Dashboard API endpoints & mutations
    dash_html = c.get("/admin/").get_data(as_text=True)
    assert "bem-admin-dashboard-root" in dash_html
    assert "bem-dashboard-bootstrap" in dash_html

    api_dash = c.get("/admin/api/dashboard")
    assert api_dash.status_code == 200
    dash_json = api_dash.get_json()
    assert dash_json["store"]["name"] == "BEM SSMI Official Store"
    assert len(dash_json["revenue_series"]["labels"]) == 7
    assert len(dash_json["heatmap"]["all"]) == 4

    api_ord = c.post(
        "/admin/api/orders/INV-SSMI-20261216-1003/update",
        json={"status": "completed", "tracking_number": "RESI-API-2026", "notes": "Selesai via React Dashboard"},
        headers={"X-CSRF-Token": csrf},
    )
    assert api_ord.status_code == 200
    ord_res = api_ord.get_json()
    assert ord_res["ok"] is True
    updated_item = next(o for o in ord_res["dashboard"]["orders"] if o["invoice_number"] == "INV-SSMI-20261216-1003")
    assert updated_item["status"] == "completed"
    assert updated_item["tracking_number"] == "RESI-API-2026"

    api_tog = c.post(
        f"/admin/api/products/{new_prod['id']}/toggle",
        json={"field": "is_flash_sale"},
        headers={"X-CSRF-Token": csrf},
    )
    assert api_tog.status_code == 200
    assert api_tog.get_json()["ok"] is True

    api_set = c.post(
        "/admin/api/settings",
        json={"name": "BEM SSMI Store Updated"},
        headers={"X-CSRF-Token": csrf},
    )
    assert api_set.status_code == 200
    assert api_set.get_json()["dashboard"]["store"]["name"] == "BEM SSMI Store Updated"


def test_health_and_production_hardening(client):
    c, _, _ = client
    health = c.get("/health")
    assert health.status_code == 200
    hdata = health.get_json()
    assert hdata["status"] == "ok"
    assert hdata["db"] == "ok"
    assert health.headers.get("X-Content-Type-Options") == "nosniff"
    assert health.headers.get("X-Frame-Options") == "SAMEORIGIN"

    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = str(Path(tmpdir) / "prod_test.db")
        with pytest.raises(RuntimeError):
            create_app(
                {
                    "APP_ENV": "production",
                    "SECRET_KEY": "ganti-dengan-secret-key-acak-yang-aman",
                    "DATABASE_PATH": db_path,
                }
            )

        prod_app = create_app(
            {
                "APP_ENV": "production",
                "SECRET_KEY": "prod-super-random-secret-key-for-tests-2026",
                "DATABASE_PATH": db_path,
            }
        )
        with prod_app.test_client() as pc:
            login_html = pc.get("/login").get_data(as_text=True)
            assert "AdminBemSSMI2026!" not in login_html
            assert pc.get("/doku-simulator/INV-SSMI-20261214-1001").status_code == 404
            assert pc.get("/health").status_code == 200
