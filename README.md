# BEM SSMI Official Store — Platform E-Commerce & Payment Gateway DOKU

Platform E-Commerce lengkap dan siap pakai untuk **BEM SSMI Official Store**, dibangun dengan **Python Flask + SQLite + Jinja2 + Vanilla JS**, lengkap dengan **Database Relasional (15 Tabel)**, **Admin Dashboard & Form CRUD**, serta **Integrasi Payment Gateway DOKU (Checkout API v1 + HTTP Notification Webhook Verification + Simulator Mode)**.

---

## Fitur Utama

### 1. Storefront Pelanggan (UI Modern E-Commerce Indonesia)
- **Beranda Dinamis**: Hero promo banner, kategori pilihan dengan ikon, **Flash Sale dengan Countdown Timer**, produk terlaris, voucher promo yang bisa langsung disalin, koleksi terbaru, dan ulasan pembeli.
- **Katalog & Pencarian Canggih**: Instant Search Autocomplete (`/api/products/suggest`), filter kategori, rentang harga min/maks, filter Flash Sale & Stok Tersedia, pengurutan (Terlaris, Terbaru, Termurah, Termahal, Rating), dan paginasi.
- **Halaman Detail Produk**: Galeri foto multi-gambar, pemilih varian (ukuran/warna/paket) yang memperbarui harga, SKU, dan stok secara real-time, kalkulator estimasi ongkir provinsi, spesifikasi teknis, ulasan pembeli + form tulis ulasan, dan Wishlist.
- **Keranjang Belanja (Slide-Over Cart Drawer & Halaman Keranjang)**: Sinkronisasi otomatis ke database (mendukung pengunjung tamu maupun akun login yang otomatis digabungkan saat login).
- **Checkout Lengkap Indonesia**: Buku alamat tersimpan, hitung ongkir otomatis berbasis berat & zona provinsi (**JNE, J&T, SiCepat, AnterAja, GoSend Instant, Ambil di Sekretariat BEM**), validasi kode voucher/kupon promo, dan pemilihan kanal DOKU.
- **Lacak Pesanan & Cetak Invoice**: Pelacakan timeline status pesanan (`/lacak-pesanan`) dan halaman Invoice resmi siap cetak/PDF (`/invoice/<invoice_number>`).

### 2. Integrasi Payment Gateway DOKU (Checkout API v1)
- **Penandatanganan Kriptografi Resmi (`services/doku.py`)**:
  - `Digest`: `Base64(SHA-256(Raw JSON Body))`
  - `Signature`: `HMACSHA256=Base64(HMAC-SHA256(SecretKey, ComponentString))` dengan urutan komponen `Client-Id`, `Request-Id`, `Request-Timestamp` (UTC ISO-8601), `Request-Target`, dan `Digest`.
- **3 Mode Fleksibel**:
  1. **Simulator Lokal (`simulator`)** *(default siap pakai)*: Menampilkan halaman DOKU Checkout Simulator dengan pilihan QRIS (QR PNG di-generate lokal), Virtual Account (BCA, Mandiri, BNI, BRI), OVO/DANA/ShopeePay, Alfamart, dan Kartu Kredit. Menekan tombol bayar mengirimkan payload webhook bertanda tangan `HMACSHA256` ke `/api/doku/webhook`.
  2. **DOKU Sandbox (`sandbox`)**: Mengirim HTTPS POST langsung ke `https://api-sandbox.doku.com/checkout/v1/payment` dan mendukung popup `jokul-checkout-1.0.0.js`.
  3. **DOKU Production (`production`)**: Mengirim HTTPS POST ke `https://api.doku.com/checkout/v1/payment`.
- **Webhook Verification & Idempotensi (`/api/doku/webhook`)**: Memverifikasi `Signature` menggunakan `hmac.compare_digest` (timing-safe), memvalidasi nominal transaksi, meng-update status order secara atomik & idempoten, serta mengembalikan stok otomatis apabila transaksi `EXPIRED` / `FAILED`.

### 3. Database Relasional SQLite (`database/schema.sql`)
15 tabel ternormalisasi dengan Foreign Keys & Indexes:
- `users`, `user_addresses`, `categories`, `products`, `product_variants`, `product_images`, `product_reviews`, `wishlists`, `cart_items`, `vouchers`, `orders`, `order_items`, `doku_transactions`, `store_settings`, `audit_logs`.

### 4. Admin Dashboard & Form Manajemen (`/admin`)
- **Dashboard Analitik**: KPI omzet lunas, status pesanan, grafik omzet 7 hari, peringatan stok menipis, log DOKU terbaru.
- **Form Produk Lengkap (`/admin/produk/tambah`, `/admin/produk/<id>/edit`)**: Upload foto utama & galeri multi-file, builder varian dinamis (ukuran/warna/SKU/selisih harga/stok), builder spesifikasi teknis, dan toggle Flash Sale / Aktif.
- **Manajemen Kategori, Pesanan + Input Resi + Cetak Label Pengiriman, Voucher Promo, Pelanggan & Moderasi Ulasan**.
- **Form Pengaturan Toko & DOKU (`/admin/pengaturan`)**: Pengaturan profil toko, mode DOKU, `Client-Id`, `Secret-Key`, dan alat diagnostic **Test Generate Signature**.
- **Log Transaksi & Webhook DOKU (`/admin/doku-logs`)**: Audit trail lengkap seluruh transaksi & verifikasi signature.

---

## Cara Menjalankan

```bash
cd "/home/zaelabs/Downloads/Project/E-Commerce BEM SSMI"
chmod +x run.sh
./run.sh
```
Atau langsung:
```bash
python3 app.py
```
Buka browser ke: **http://127.0.0.1:5000**

### Akun Demo Siap Pakai
| Peran | Email | Kata Sandi |
|---|---|---|
| **Administrator** | `admin@bemssmi.id` | `AdminBemSSMI2026!` |
| **Pelanggan Demo** | `budi@mahasiswa.id` | `Mahasiswa2026!` |
| **Pelanggan 2** | `siti@mahasiswa.id` | `Mahasiswa2026!` |

### Kode Voucher Promo Uji Coba
- `BEMSSMI10` — Diskon 10% (Min. Rp 100.000, maks Rp 40.000)
- `MAHASISWA25` — Potongan Rp 25.000 (Min. Rp 150.000)
- `MERCHBARU` — Diskon 15% (Min. Rp 200.000, maks Rp 60.000)
- `ONGKIRHEMAT` — Potongan Rp 15.000 (Min. Rp 75.000)

---

## Menjalankan Pengujian Otomatis
```bash
pytest -v
```

---

## Panduan Deploy Produksi

Aplikasi sudah dilengkapi `Procfile`, `Dockerfile`, `docker-compose.yml`, `.env`, dan endpoint healthcheck `GET /health`.

### 1. Persiapan Environment Produksi
Sesuaikan nilai di `.env`:
- `APP_ENV=production`
- `SECRET_KEY` (isi string acak kuat; file `.env` awal sudah digenerate dengan key acak)
- `ADMIN_EMAIL` dan `ADMIN_PASSWORD` sebelum inisialisasi database pertama kali
- `DOKU_MODE=sandbox` atau `DOKU_MODE=production`, beserta `DOKU_CLIENT_ID`, `DOKU_SECRET_KEY`, dan `DOKU_CALLBACK_BASE_URL=https://domain-anda.com`
- Pada dashboard DOKU Merchant, arahkan **HTTP Notification (Webhook) URL** ke `https://domain-anda.com/api/doku/webhook`

> Saat `APP_ENV=production`:
> - Kotak akun demo di `/login` otomatis disembunyikan (`SHOW_DEMO_ACCOUNTS=0`)
> - Route `/doku-simulator/*` otomatis dinonaktifkan (`DOKU_ALLOW_SIMULATOR=0`)
> - Cookie sesi otomatis memakai `HttpOnly`, `SameSite=Lax`, dan `Secure` (`SESSION_COOKIE_SECURE=1`, aktifkan `SESSION_COOKIE_SECURE=0` hanya jika uji coba HTTP tanpa TLS)
> - Middleware `ProxyFix` aktif untuk membaca HTTPS dan IP asli di belakang Nginx/Cloudflare/PaaS

### 2. Deploy dengan Docker Compose (Disarankan untuk VPS)
```bash
docker compose up -d --build
```
Volume `store_db` (`/app/data`) dan `store_uploads` (`/app/static/uploads`) tersimpan persisten antar rebuild/restart.

### 3. Deploy ke PaaS (Railway / Render / Coolify / Heroku) atau VPS Gunicorn
- Start command otomatis terbaca dari `Procfile`:
  ```bash
  gunicorn --workers 2 --threads 4 --worker-class gthread --preload --timeout 60 --bind 0.0.0.0:${PORT:-5000} app:app
  ```
- Healthcheck endpoint: `GET /health` (mengembalikan HTTP `200` JSON `{"status":"ok","db":"ok"}`).
- Pastikan direktori `DATABASE_PATH` dan `static/uploads/` berada pada persistent disk/volume agar data pesanan dan foto produk tidak hilang saat redeploy.
