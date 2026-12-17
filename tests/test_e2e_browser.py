import os
import subprocess
import sys
import time
from pathlib import Path

import requests
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


PROJECT_DIR = Path(__file__).resolve().parent.parent


def test_browser_e2e_storefront_doku_and_admin(tmp_path):
    """Run live Flask server and verify full customer + DOKU + admin flow in headless Chromium."""
    db_file = tmp_path / "e2e_browser.db"
    port = 5059
    env = os.environ.copy()
    env["DATABASE_PATH"] = str(db_file)
    env["PORT"] = str(port)

    proc = subprocess.Popen(
        [sys.executable, "app.py"],
        cwd=str(PROJECT_DIR),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    driver = None
    try:
        base_url = f"http://127.0.0.1:{port}"
        for _ in range(40):
            try:
                r = requests.get(base_url, timeout=1)
                if r.status_code == 200:
                    break
            except Exception:
                time.sleep(0.25)
        else:
            raise RuntimeError("Flask server failed to start for E2E test")

        opts = Options()
        opts.add_argument("--headless=new")
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-dev-shm-usage")
        opts.add_argument("--window-size=1280,900")
        opts.binary_location = "/usr/bin/chromium"
        service = Service("/usr/bin/chromedriver")

        driver = webdriver.Chrome(service=service, options=opts)
        wait = WebDriverWait(driver, 10)

        def scroll_click(el):
            driver.execute_script("arguments[0].scrollIntoView({behavior: 'instant', block: 'center'});", el)
            time.sleep(0.05)
            el.click()

        # 1. Homepage loads with React animated hero, products, and local images
        driver.get(base_url)
        assert "BEM SSMI Official Store" in driver.title
        wait.until(lambda d: "SOROTAN PRODUK" in d.find_element(By.ID, "bem-storefront-hero-root").text)
        assert len(driver.find_elements(By.CSS_SELECTOR, ".product-card")) >= 4

        wait.until(
            lambda d: d.execute_script(
                "return Array.from(document.querySelectorAll('img')).every(i => i.complete && i.naturalWidth > 0);"
            )
        )

        # 2. Open product detail, increase quantity to 3 (so subtotal >= Rp 100.000 for BEMSSMI10), and add to cart
        scroll_click(driver.find_element(By.CSS_SELECTOR, ".product-card a.product-title"))
        wait.until(EC.presence_of_element_located((By.ID, "detail-price")))
        plus_btn = driver.find_element(By.CSS_SELECTOR, ".qty-stepper button:last-child")
        scroll_click(plus_btn)
        scroll_click(plus_btn)
        scroll_click(driver.find_element(By.XPATH, "//button[contains(., 'Tambah ke Keranjang')]"))
        wait.until(lambda d: "open" in d.find_element(By.ID, "cart-drawer").get_attribute("class"))
        assert int(driver.find_element(By.ID, "header-cart-count").text) >= 3

        # 3. Proceed to Checkout
        wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "#cart-drawer a[href='/checkout']"))).click()
        wait.until(EC.presence_of_element_located((By.ID, "checkout-form")))
        driver.find_element(By.ID, "chk-name").clear()
        driver.find_element(By.ID, "chk-name").send_keys("E2E Pembeli")
        driver.find_element(By.ID, "chk-email").clear()
        driver.find_element(By.ID, "chk-email").send_keys("e2e@mahasiswa.id")
        driver.find_element(By.ID, "chk-phone").clear()
        driver.find_element(By.ID, "chk-phone").send_keys("081299998888")
        driver.find_element(By.ID, "chk-address").clear()
        driver.find_element(By.ID, "chk-address").send_keys("Jl. E2E Kampus No. 99")

        # Apply voucher BEMSSMI10
        driver.find_element(By.ID, "voucher-input").send_keys("BEMSSMI10")
        scroll_click(driver.find_element(By.XPATH, "//button[text()='Pakai']"))
        wait.until(lambda d: "flex" in d.find_element(By.ID, "sum-discount-row").value_of_css_property("display"))

        # Submit checkout -> lands on DOKU Simulator
        scroll_click(driver.find_element(By.ID, "btn-submit-checkout"))
        wait.until(EC.url_contains("/doku-simulator/"))
        assert "DOKU Checkout Simulator Mode" in driver.page_source

        # Verify QRIS PNG loaded cleanly
        qris_ok = driver.execute_script(
            "const img = document.querySelector('#qris-preview-box img'); return !!(img && img.complete && img.naturalWidth > 50);"
        )
        assert qris_ok is True

        # Click Simulate Successful Payment -> Webhook triggers -> Payment Status shows PAID
        scroll_click(driver.find_element(By.ID, "btn-sim-pay"))
        wait.until(EC.url_contains("/pembayaran/status/"))
        assert "Pembayaran Berhasil Dikonfirmasi" in driver.page_source

        # 4. Login as Admin and verify React Corbel-inspired Dashboard & DOKU Signature Test
        driver.get(f"{base_url}/login")
        driver.find_element(By.ID, "login-email").send_keys("admin@bemssmi.id")
        driver.find_element(By.ID, "login-password").send_keys("AdminBemSSMI2026!")
        driver.find_element(By.CSS_SELECTOR, "form[action='/login'] button[type='submit']").click()
        wait.until(EC.url_contains("/admin/"))
        assert "Dashboard Analitik" in driver.page_source
        wait.until(lambda d: "Total Omzet Lunas" in d.find_element(By.ID, "bem-admin-dashboard-root").text)
        wait.until(lambda d: "Performa Operasional" in d.find_element(By.ID, "bem-admin-dashboard-root").text)

        # Verify interactive Orders tab & Fulfilment Sheet inside React Dashboard
        driver.find_element(By.XPATH, "//button[contains(., 'Pesanan') and @data-tab='orders']").click()
        wait.until(lambda d: "INV-SSMI-" in d.find_element(By.ID, "bem-admin-dashboard-root").text)
        driver.find_element(By.XPATH, "//tr[contains(., 'INV-SSMI-20261216-1003')]").click()
        wait.until(lambda d: "Update Fulfillment" in d.find_element(By.ID, "bem-admin-dashboard-root").text)

        driver.get(f"{base_url}/admin/pengaturan")
        driver.find_element(By.XPATH, "//button[contains(., 'Test Generate Signature')]").click()
        wait.until(lambda d: "HMACSHA256=" in d.find_element(By.ID, "doku-test-output").text)

        # Verify no JS severe console errors
        logs = [entry for entry in driver.get_log("browser") if entry.get("level") == "SEVERE"]
        assert logs == [], f"Severe browser errors: {logs}"
    finally:
        if driver is not None:
            driver.quit()
        proc.terminate()
        proc.wait(timeout=5)
