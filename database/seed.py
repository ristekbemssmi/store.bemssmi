import json
import os
from datetime import datetime, timedelta

from config import Config
from database.db import connect_db, init_schema
from services.auth import hash_password
from services.doku import generate_qris_payload, generate_va_number
from services.media import ensure_product_artwork


def seed_database(db_path: str) -> None:
    """Idempotently initialize schema and populate rich BEM SSMI e-commerce data."""
    init_schema(db_path)
    conn = connect_db(db_path)
    try:
        existing_products = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        if existing_products > 0:
            return

        flash_end = (datetime.now() + timedelta(hours=36)).strftime("%Y-%m-%d %H:%M:%S")
        default_settings = {
            "store_name": "BEM SSMI Official Store",
            "store_tagline": "Merchandise Resmi, Perlengkapan Mahasiswa & Tiket Event Kampus SSMI",
            "store_email": "store@bemssmi.id",
            "store_phone": "0812-8800-2026",
            "store_whatsapp": "6281288002026",
            "store_address": "Gedung Pusat Kegiatan Mahasiswa Lt. 2, Ruang Sekretariat BEM SSMI, Depok, Jawa Barat 16424",
            "store_origin_city": "Depok, Jawa Barat",
            "doku_mode": Config.DOKU_MODE or "simulator",
            "doku_client_id": Config.DOKU_CLIENT_ID or "",
            "doku_secret_key": Config.DOKU_SECRET_KEY or "",
            "doku_callback_base_url": Config.DOKU_CALLBACK_BASE_URL or "http://127.0.0.1:5000",
            "doku_payment_due_minutes": "60",
            "flash_sale_title": "BEM SSMI Payday & Awal Semester Flash Sale",
            "flash_sale_end": flash_end,
            "announcement_text": "Gratis Subsidi Ongkir s.d Rp 15.000 untuk belanja min. Rp 350.000 • Gunakan kode BEMSSMI10 untuk diskon 10%!",
        }
        for k, v in default_settings.items():
            conn.execute(
                "INSERT OR IGNORE INTO store_settings (key, value) VALUES (?, ?)",
                (k, v),
            )

        # Users (initial admin credentials overridable via environment variables)
        admin_email = (os.environ.get("ADMIN_EMAIL") or "admin@bemssmi.id").strip().lower()
        admin_password = os.environ.get("ADMIN_PASSWORD") or "AdminBemSSMI2026!"
        users = [
            ("Admin BEM SSMI", admin_email, hash_password(admin_password), "081288002026", "admin"),
            ("Budi Santoso", "budi@mahasiswa.id", hash_password("Mahasiswa2026!"), "081234567890", "customer"),
            ("Siti Rahmawati", "siti@mahasiswa.id", hash_password("Mahasiswa2026!"), "085611223344", "customer"),
        ]
        conn.executemany(
            "INSERT INTO users (name, email, password_hash, phone, role) VALUES (?, ?, ?, ?, ?)",
            users,
        )
        budi_id = conn.execute("SELECT id FROM users WHERE email = 'budi@mahasiswa.id'").fetchone()[0]
        siti_id = conn.execute("SELECT id FROM users WHERE email = 'siti@mahasiswa.id'").fetchone()[0]

        conn.execute(
            """
            INSERT INTO user_addresses (user_id, label, recipient_name, phone, province, city, district, postal_code, full_address, is_default)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (
                budi_id,
                "Kos Dekat Kampus",
                "Budi Santoso",
                "081234567890",
                "Jawa Barat",
                "Depok",
                "Beji",
                "16424",
                "Jl. Kukusan Teknik No. 18, Kel. Kukusan, Kec. Beji",
            ),
        )
        conn.execute(
            """
            INSERT INTO user_addresses (user_id, label, recipient_name, phone, province, city, district, postal_code, full_address, is_default)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
            """,
            (
                budi_id,
                "Rumah Keluarga",
                "Budi Santoso",
                "081234567890",
                "DKI Jakarta",
                "Jakarta Selatan",
                "Tebet",
                "12820",
                "Jl. Tebet Barat Dalam IV No. 9",
            ),
        )

        # Categories
        categories = [
            ("Apparel & Jaket", "apparel-jaket", "shirt", "Jaket varsity, hoodie, kaos, dan polo resmi BEM SSMI", 1),
            ("Aksesoris Kampus", "aksesoris-kampus", "badge", "Lanyard, tumbler stainless, pin, dan stiker pack", 2),
            ("Tas & Perlengkapan", "tas-perlengkapan", "bag", "Totebag kanvas, ransel laptop, dan pouch organizer", 3),
            ("Teknologi & Gadget", "teknologi-gadget", "laptop", "Aksesori meja belajar, TWS, dan perlengkapan produktivitas", 4),
            ("Buku & Modul Akademik", "buku-modul", "book", "Modul praktikum, planner kuliah, dan panduan karier", 5),
            ("Tiket Event & Seminar", "tiket-event", "ticket", "Tiket seminar nasional, workshop teknologi, dan konser kampus", 6),
        ]
        conn.executemany(
            "INSERT INTO categories (name, slug, icon, description, sort_order) VALUES (?, ?, ?, ?, ?)",
            categories,
        )
        cat_map = {
            row["slug"]: row["id"]
            for row in conn.execute("SELECT id, slug FROM categories").fetchall()
        }

        products_data = [
            {
                "cat": "apparel-jaket",
                "sku": "BEM-HD-001",
                "name": "Hoodie Official Kabinet BEM SSMI 2026",
                "slug": "hoodie-official-kabinet-bem-ssmi-2026",
                "short_desc": "Cotton Fleece 330gsm premium dengan bordir emblem resmi BEM SSMI.",
                "description": (
                    "Hoodie edisi resmi Kabinet Sinergi BEM SSMI 2026 dibuat dari bahan Cotton Fleece 330gsm yang lembut, "
                    "tebal namun tetap adem dipakai harian di ruang ber-AC maupun berkendara malam.\n\n"
                    "Keunggulan produk:\n"
                    "• Bordir komputer presisi tinggi pada emblem dada & punggung\n"
                    "• Tali hoodie ujung metal matte & kantong kanguru luas\n"
                    "• Jahitan rantai standar distro, tahan cuci berkali-kali\n"
                    "• Gratis stiker pack eksklusif BEM SSMI di setiap paket"
                ),
                "specs": {
                    "Bahan": "100% Cotton Fleece 330 GSM",
                    "Teknik Logo": "Bordir Komputer High-Density",
                    "Cutting": "Unisex Regular-Oversize",
                    "Perawatan": "Cuci dingin, jangan setrika langsung di bordir",
                },
                "price": 185000,
                "compare_at_price": 235000,
                "cost_price": 120000,
                "weight_grams": 550,
                "sold_count": 148,
                "is_featured": 1,
                "is_flash_sale": 1,
                "art": ("hoodie-bem-2026.png", "Hoodie Official 2026", "OFFICIAL MERCH", "hoodie", "#ECFDF5", "#0F766E"),
                "art_alt": ("hoodie-bem-2026-alt.png", "Detail Bordir Hoodie", "PREMIUM FLEECE", "hoodie", "#F1F5F9", "#1E293B"),
                "variants": [
                    ("Ukuran & Warna", "M - Emerald Green", "BEM-HD-001-M-EM", 0, 18),
                    ("Ukuran & Warna", "L - Emerald Green", "BEM-HD-001-L-EM", 0, 24),
                    ("Ukuran & Warna", "XL - Emerald Green", "BEM-HD-001-XL-EM", 10000, 12),
                    ("Ukuran & Warna", "L - Midnight Slate", "BEM-HD-001-L-SL", 0, 15),
                ],
                "reviews": [
                    (budi_id, "Budi Santoso", 5, "Bahannya tebal banget dan bordir emblem BEM SSMI-nya rapi! Dipakai ke kampus nyaman poll."),
                    (siti_id, "Siti Rahmawati", 5, "Pengiriman cepat, packing aman, bonus stikernya juga keren."),
                ],
            },
            {
                "cat": "apparel-jaket",
                "sku": "BEM-VR-002",
                "name": "Jaket Varsity Executive BEM SSMI",
                "slug": "jaket-varsity-executive-bem-ssmi",
                "short_desc": "Jaket Varsity klasik dengan lengan kulit sintetis & patch chenille.",
                "description": (
                    "Tampil berwibawa dan stylish di acara kampus maupun kegiatan organisasi dengan Jaket Varsity Executive BEM SSMI. "
                    "Menggunakan kombinasi fleece premium dan faux leather lembut di bagian lengan serta kancing snap logam anti karat."
                ),
                "specs": {
                    "Bahan Badan": "Cotton Fleece Taiwan 300 GSM",
                    "Bahan Lengan": "Oscar / Faux Leather Grade A",
                    "Furing": "Quilting Satin Adem",
                    "Model": "Varsity Bomber Unisex",
                },
                "price": 265000,
                "compare_at_price": 320000,
                "cost_price": 175000,
                "weight_grams": 700,
                "sold_count": 89,
                "is_featured": 1,
                "is_flash_sale": 0,
                "art": ("varsity-bem.png", "Varsity Executive", "LIMITED EDITION", "varsity", "#FEF3C7", "#B45309"),
                "art_alt": ("varsity-bem-alt.png", "Varsity Patch View", "QUILTED LINING", "varsity", "#F8FAFC", "#0F172A"),
                "variants": [
                    ("Ukuran", "M - Navy Gold", "BEM-VR-002-M", 0, 10),
                    ("Ukuran", "L - Navy Gold", "BEM-VR-002-L", 0, 14),
                    ("Ukuran", "XL - Navy Gold", "BEM-VR-002-XL", 15000, 8),
                ],
                "reviews": [
                    (budi_id, "Budi Santoso", 5, "Kualitas varsity-nya di atas ekspektasi untuk harga segini. Patch chenille timbul!"),
                ],
            },
            {
                "cat": "apparel-jaket",
                "sku": "BEM-TS-003",
                "name": "Kaos Combed 24s SSMI Tech Movement",
                "slug": "kaos-combed-24s-ssmi-tech-movement",
                "short_desc": "Kaos katun combed 24s sablon plastisol ink high-detail anti retak.",
                "description": (
                    "Kaos harian mahasiswa dengan grafis tipografi modern SSMI Tech Movement. "
                    "Menyerap keringat dengan baik, tidak menerawang, dan cocok untuk aktivitas perkuliahan maupun kepanitiaan."
                ),
                "specs": {
                    "Bahan": "100% Cotton Combed 24s",
                    "Sablon": "Plastisol Ink Matte Finish",
                    "Kerapatan": "185 GSM",
                },
                "price": 89000,
                "compare_at_price": 115000,
                "cost_price": 52000,
                "weight_grams": 220,
                "sold_count": 264,
                "is_featured": 1,
                "is_flash_sale": 1,
                "art": ("kaos-ssmi.png", "Kaos Combed 24s", "BEST SELLER", "shirt", "#EFF6FF", "#1D4ED8"),
                "art_alt": ("kaos-ssmi-alt.png", "Kaos Hitam Minimal", "COTTON 24S", "shirt", "#F1F5F9", "#334155"),
                "variants": [
                    ("Ukuran & Warna", "M - Putih Bersih", "BEM-TS-003-M-W", 0, 30),
                    ("Ukuran & Warna", "L - Putih Bersih", "BEM-TS-003-L-W", 0, 35),
                    ("Ukuran & Warna", "L - Hitam Jet", "BEM-TS-003-L-B", 0, 28),
                    ("Ukuran & Warna", "XL - Hitam Jet", "BEM-TS-003-XL-B", 5000, 18),
                ],
                "reviews": [
                    (siti_id, "Siti Rahmawati", 5, "Adem dipakai seharian di kampus, sablonnya halus dan tidak kaku."),
                ],
            },
            {
                "cat": "apparel-jaket",
                "sku": "BEM-PL-004",
                "name": "Polo Shirt Panitia & Pengurus BEM SSMI",
                "slug": "polo-shirt-panitia-pengurus-bem-ssmi",
                "short_desc": "Kaos kerah Lacoste Pique rapi untuk acara formal & kunjungan industri.",
                "description": (
                    "Polo shirt berkerah bahan Lacoste CVC Pique yang memberikan kesan profesional saat rapat kerja, "
                    "kunjungan industri, maupun bertugas sebagai panitia seminar."
                ),
                "specs": {
                    "Bahan": "Lacoste CVC Pique 220 GSM",
                    "Kerah": "Rib Rajut Anti Melar",
                    "Kancing": "2 Kancing Depan",
                },
                "price": 119000,
                "compare_at_price": 149000,
                "cost_price": 75000,
                "weight_grams": 280,
                "sold_count": 112,
                "is_featured": 0,
                "is_flash_sale": 0,
                "art": ("polo-bem.png", "Polo Shirt Resmi", "FORMAL WEAR", "polo", "#ECFDF5", "#047857"),
                "art_alt": None,
                "variants": [
                    ("Ukuran", "M - Forest Teal", "BEM-PL-004-M", 0, 20),
                    ("Ukuran", "L - Forest Teal", "BEM-PL-004-L", 0, 22),
                    ("Ukuran", "XL - Forest Teal", "BEM-PL-004-XL", 5000, 15),
                ],
                "reviews": [],
            },
            {
                "cat": "aksesoris-kampus",
                "sku": "BEM-LY-005",
                "name": "Lanyard + ID Card Holder Kulit BEM SSMI",
                "slug": "lanyard-id-card-holder-kulit-bem-ssmi",
                "short_desc": "Tali lanyard tissue halus 2 sisi + card holder kulit sintetis 2 slot.",
                "description": (
                    "Paket lengkap Lanyard KTM / ID Card mahasiswa & pengurus BEM SSMI. "
                    "Printing sublimasi full color anti pudar dengan pengait metal swivel premium serta stopper lepasan."
                ),
                "specs": {
                    "Lebar Tali": "2 cm (Bahan Tissue Lembut)",
                    "Panjang": "90 cm + Stopper Lepas Pasang",
                    "Card Holder": "PU Leather 2 Slot + Mika Pelindung",
                },
                "price": 39000,
                "compare_at_price": 55000,
                "cost_price": 19000,
                "weight_grams": 90,
                "sold_count": 430,
                "is_featured": 1,
                "is_flash_sale": 1,
                "art": ("lanyard-ssmi.png", "Lanyard & Card Holder", "TERLARIS #1", "lanyard", "#F0FDFA", "#0D9488"),
                "art_alt": None,
                "variants": [
                    ("Edisi", "Emerald Pattern + Holder Hitam", "BEM-LY-005-EM", 0, 60),
                    ("Edisi", "Slate Minimal + Holder Coklat", "BEM-LY-005-SL", 0, 45),
                ],
                "reviews": [
                    (budi_id, "Budi Santoso", 5, "Tali tissue-nya lembut banget di leher, holder-nya muat KTM + kartu e-money."),
                    (siti_id, "Siti Rahmawati", 4, "Desain elegan, teman sekelas pada ikut beli."),
                ],
            },
            {
                "cat": "aksesoris-kampus",
                "sku": "BEM-TM-006",
                "name": "Tumbler Stainless Vacuum 500ml Edisi Kampus",
                "slug": "tumbler-stainless-vacuum-500ml-edisi-kampus",
                "short_desc": "Tumbler double-wall SUS 304 tahan panas & dingin hingga 12 jam.",
                "description": (
                    "Dukung gerakan kampus ramah lingkungan tanpa botol plastik sekali pakai! "
                    "Tumbler vacuum insulated berbahan Stainless Steel SUS 304 Food Grade dengan grafir laser logo BEM SSMI."
                ),
                "specs": {
                    "Kapasitas": "500 ml",
                    "Material": "Stainless Steel SUS 304 Double Wall",
                    "Ketahanan Suhu": "Panas 10 jam / Dingin 12 jam",
                    "Finishing": "Powder Coating Matte Anti Gores",
                },
                "price": 95000,
                "compare_at_price": 125000,
                "cost_price": 55000,
                "weight_grams": 340,
                "sold_count": 175,
                "is_featured": 1,
                "is_flash_sale": 0,
                "art": ("tumbler-ssmi.png", "Tumbler Vacuum 500ml", "ECO CAMPUS", "tumbler", "#ECFEFF", "#0891B2"),
                "art_alt": None,
                "variants": [
                    ("Warna", "Matte Teal", "BEM-TM-006-TL", 0, 26),
                    ("Warna", "Matte Charcoal", "BEM-TM-006-CH", 0, 22),
                    ("Warna", "Cream Sand", "BEM-TM-006-CR", 0, 14),
                ],
                "reviews": [
                    (siti_id, "Siti Rahmawati", 5, "Es batu masih awet dari pagi sampai kuliah sore selesai!"),
                ],
            },
            {
                "cat": "tas-perlengkapan",
                "sku": "BEM-TB-007",
                "name": "Totebag Kanvas Tebal Muat Laptop 15 Inch",
                "slug": "totebag-kanvas-tebal-muat-laptop-15-inch",
                "short_desc": "Kanvas Twill 12oz ber-resleting + slot laptop busa & saku tumbler.",
                "description": (
                    "Totebag kuliah serbaguna dengan kompartemen khusus laptop hingga 15.6 inch berlapis busa pelindung, "
                    "penutup resleting penuh agar aman dari hujan, serta saku botol minum di bagian dalam."
                ),
                "specs": {
                    "Material": "Kanvas Marsoto / Twill 12 oz",
                    "Dimensi": "40 x 33 x 11 cm",
                    "Fitur": "Resleting Utama + Slot Laptop + Saku Dalam",
                },
                "price": 79000,
                "compare_at_price": 99000,
                "cost_price": 45000,
                "weight_grams": 320,
                "sold_count": 210,
                "is_featured": 1,
                "is_flash_sale": 1,
                "art": ("totebag-ssmi.png", "Totebag Kanvas 12oz", "MUAT LAPTOP", "tote", "#FFFBEB", "#D97706"),
                "art_alt": None,
                "variants": [
                    ("Warna", "Broken White", "BEM-TB-007-BW", 0, 32),
                    ("Warna", "Hitam Kanvas", "BEM-TB-007-BK", 0, 25),
                    ("Warna", "Army Olive", "BEM-TB-007-OL", 5000, 14),
                ],
                "reviews": [],
            },
            {
                "cat": "tas-perlengkapan",
                "sku": "BEM-BP-008",
                "name": "Ransel Tech Campus Backpack 22L Water-Repellent",
                "slug": "ransel-tech-campus-backpack-22l-water-repellent",
                "short_desc": "Tas ransel ergonomis dengan USB port, slot laptop 16 inch & bahan anti air.",
                "description": (
                    "Dirancang untuk mobilitas mahasiswa aktif dan praktisi teknologi. Dilengkapi bantalan punggung breathable, "
                    "kompartemen laptop 16 inch terpisah, rain-cover tersembunyi, dan tali koper untuk perjalanan seminar luar kota."
                ),
                "specs": {
                    "Kapasitas": "22 Liter",
                    "Bahan": "Cordura Bimo Waterproof",
                    "Kompartemen": "Laptop 16\", Tablet, Powerbank Port",
                },
                "price": 249000,
                "compare_at_price": 310000,
                "cost_price": 160000,
                "weight_grams": 780,
                "sold_count": 96,
                "is_featured": 1,
                "is_flash_sale": 0,
                "art": ("backpack-tech.png", "Backpack 22L Pro", "WATERPROOF", "backpack", "#F1F5F9", "#0F172A"),
                "art_alt": None,
                "variants": [
                    ("Warna", "Obsidian Black", "BEM-BP-008-BK", 0, 16),
                    ("Warna", "Deep Emerald", "BEM-BP-008-EM", 0, 12),
                ],
                "reviews": [
                    (budi_id, "Budi Santoso", 5, "Muat laptop gaming 15.6 inch plus charger dan buku tebal. Resleting waterproof!"),
                ],
            },
            {
                "cat": "teknologi-gadget",
                "sku": "BEM-TG-009",
                "name": "TWS Earbuds Studio ANC Wireless Bluetooth 5.3",
                "slug": "tws-earbuds-studio-anc-wireless-bluetooth-53",
                "short_desc": "Audio jernih untuk kelas online, podcast & fokus belajar dengan Active Noise Cancelling.",
                "description": (
                    "TWS Wireless Earbuds pilihan mahasiswa untuk meeting organisasi, kuliah daring, maupun mendengarkan musik saat belajar di perpustakaan. "
                    "Baterai tahan total 30 jam dengan charging case USB-C fast charging."
                ),
                "specs": {
                    "Konektivitas": "Bluetooth 5.3 Low Latency",
                    "Fitur Audio": "Active Noise Cancelling (ANC) + ENC Mic",
                    "Daya Tahan": "7 jam + 23 jam Case (USB-C)",
                    "Garansi": "Garansi Tukar Baru 6 Bulan",
                },
                "price": 199000,
                "compare_at_price": 279000,
                "cost_price": 125000,
                "weight_grams": 180,
                "sold_count": 134,
                "is_featured": 1,
                "is_flash_sale": 1,
                "art": ("tws-studio.png", "TWS Studio ANC", "GARANSI 6 BLN", "tech", "#EEF2FF", "#4F46E5"),
                "art_alt": None,
                "variants": [
                    ("Warna", "Pearl White", "BEM-TG-009-W", 0, 20),
                    ("Warna", "Graphite Black", "BEM-TG-009-B", 0, 19),
                ],
                "reviews": [],
            },
            {
                "cat": "teknologi-gadget",
                "sku": "BEM-TG-010",
                "name": "Deskmat Kulit Vegan & Mousepad XL 80x40cm",
                "slug": "deskmat-kulit-vegan-mousepad-xl-80x40cm",
                "short_desc": "Alas meja belajar estetik dua sisi waterproof untuk setup laptop rapi.",
                "description": (
                    "Ubah meja kos atau meja belajar menjadi ruang kerja produktif. Terbuat dari kulit PU matte halus dua warna yang anti air, "
                    "mudah dibersihkan dari tumpahan kopi, dan presisi untuk sensor mouse optik."
                ),
                "specs": {
                    "Ukuran": "80 x 40 cm (Ketebalan 2mm)",
                    "Material": "Dual-Sided Matte Vegan PU Leather",
                    "Fitur": "Waterproof & Anti-Slip",
                },
                "price": 69000,
                "compare_at_price": 89000,
                "cost_price": 36000,
                "weight_grams": 380,
                "sold_count": 195,
                "is_featured": 0,
                "is_flash_sale": 0,
                "art": ("deskmat-xl.png", "Deskmat XL 80x40", "DUAL COLOR", "tech", "#ECFDF5", "#059669"),
                "art_alt": None,
                "variants": [
                    ("Kombinasi Warna", "Forest Teal / Dark Grey", "BEM-TG-010-TG", 0, 28),
                    ("Kombinasi Warna", "Navy / Warm Cream", "BEM-TG-010-NC", 0, 24),
                ],
                "reviews": [],
            },
            {
                "cat": "buku-modul",
                "sku": "BEM-BK-011",
                "name": "Paket Buku Panduan Full-Stack & UI/UX + Planner 2026",
                "slug": "paket-buku-panduan-full-stack-uiux-planner-2026",
                "short_desc": "Buku cetak HVS premium + Academic Semester Planner terbitan Divisi Riset BEM SSMI.",
                "description": (
                    "Bundling eksklusif buku saku pengembangan web modern (HTML/CSS/Python/SQL/Payment API) yang disusun tim akademik & riset teknologi, "
                    "dilengkapi notebook Academic Planner 160 halaman untuk mencatat jadwal kuliah, deadline tugas, dan target IPK."
                ),
                "specs": {
                    "Isi Paket": "1 Buku Panduan 240 Hlm + 1 Planner 160 Hlm",
                    "Kertas": "Bookpaper 72gsm Nyaman di Mata",
                    "Cover": "Softcover Laminasi Doff",
                },
                "price": 98000,
                "compare_at_price": 130000,
                "cost_price": 54000,
                "weight_grams": 460,
                "sold_count": 88,
                "is_featured": 1,
                "is_flash_sale": 0,
                "art": ("buku-modul.png", "Modul & Planner", "EDISI REVISI", "book", "#FFF7ED", "#EA580C"),
                "art_alt": None,
                "variants": [
                    ("Paket", "Reguler (Buku + Planner)", "BEM-BK-011-REG", 0, 35),
                    ("Paket", "Plus Akses E-Book & Source Code", "BEM-BK-011-PRO", 20000, 40),
                ],
                "reviews": [],
            },
            {
                "cat": "tiket-event",
                "sku": "BEM-EV-012",
                "name": "Tiket Seminar Nasional Tech & Entrepreneurship SSMI 2026",
                "slug": "tiket-seminar-nasional-tech-entrepreneurship-ssmi-2026",
                "short_desc": "E-Ticket + Sertifikat SKPI Nasional + Seminar Kit (pilih kategori Reguler atau VIP).",
                "description": (
                    "Ikuti Seminar Nasional tahunan persembahan BEM SSMI bertema 'Building Digital Products & Startup Readiness in AI Era'.\n\n"
                    "Benefit peserta:\n"
                    "• E-Ticket & QR Check-in otomatis di email/invoice\n"
                    "• E-Sertifikat Resmi bernilai SKPI\n"
                    "• Snack Box, Seminar Kit (untuk kategori VIP), & Networking Session bersama praktisi industri"
                ),
                "specs": {
                    "Tanggal Event": "Sabtu, 23 Januari 2027 | 08.30 - 15.30 WIB",
                    "Lokasi": "Auditorium Utama Kampus SSMI & Live Hybrid",
                    "Pengiriman Tiket": "Instan via Invoice & Email",
                },
                "price": 55000,
                "compare_at_price": 85000,
                "cost_price": 20000,
                "weight_grams": 100,
                "sold_count": 320,
                "is_featured": 1,
                "is_flash_sale": 1,
                "art": ("tiket-semnas.png", "Tiket Semnas 2026", "E-TICKET + SKPI", "ticket", "#FDF2F8", "#BE185D"),
                "art_alt": None,
                "variants": [
                    ("Kategori Tiket", "Reguler (Seat + E-Sertifikat + Snack)", "BEM-EV-012-REG", 0, 120),
                    ("Kategori Tiket", "VIP (Front Seat + Seminar Kit + Lunch + SKPI)", "BEM-EV-012-VIP", 45000, 45),
                ],
                "reviews": [
                    (siti_id, "Siti Rahmawati", 5, "Pembayarannya gampang lewat QRIS DOKU, langsung dapat nomor invoice buat check-in!"),
                ],
            },
        ]

        product_id_map = {}
        for p in products_data:
            primary_img = ensure_product_artwork(*p["art"])
            total_stock = sum(v[4] for v in p["variants"])
            reviews = p["reviews"]
            avg_rating = round(sum(r[2] for r in reviews) / len(reviews), 1) if reviews else 4.9
            rev_count = len(reviews)

            cur = conn.execute(
                """
                INSERT INTO products (
                    category_id, sku, name, slug, short_desc, description, specifications_json,
                    price, compare_at_price, cost_price, weight_grams, stock, sold_count,
                    rating_avg, review_count, image_url, is_featured, is_flash_sale, is_active
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    cat_map[p["cat"]],
                    p["sku"],
                    p["name"],
                    p["slug"],
                    p["short_desc"],
                    p["description"],
                    json.dumps(p["specs"], ensure_ascii=False),
                    p["price"],
                    p["compare_at_price"],
                    p["cost_price"],
                    p["weight_grams"],
                    total_stock,
                    p["sold_count"],
                    avg_rating,
                    rev_count,
                    primary_img,
                    p["is_featured"],
                    p["is_flash_sale"],
                ),
            )
            pid = cur.lastrowid
            product_id_map[p["sku"]] = pid

            conn.execute(
                "INSERT INTO product_images (product_id, image_url, alt_text, sort_order, is_primary) VALUES (?, ?, ?, 0, 1)",
                (pid, primary_img, p["name"]),
            )
            if p["art_alt"]:
                alt_img = ensure_product_artwork(*p["art_alt"])
                conn.execute(
                    "INSERT INTO product_images (product_id, image_url, alt_text, sort_order, is_primary) VALUES (?, ?, ?, 1, 0)",
                    (pid, alt_img, f"{p['name']} - Tampilan Detail"),
                )

            for v_name, v_val, v_sku, v_diff, v_stock in p["variants"]:
                conn.execute(
                    """
                    INSERT INTO product_variants (product_id, variant_name, variant_value, sku, price_diff, stock, is_active)
                    VALUES (?, ?, ?, ?, ?, ?, 1)
                    """,
                    (pid, v_name, v_val, v_sku, v_diff, v_stock),
                )

            for uid, rname, rating, comment in reviews:
                conn.execute(
                    """
                    INSERT INTO product_reviews (product_id, user_id, reviewer_name, rating, comment, is_verified, is_visible)
                    VALUES (?, ?, ?, ?, ?, 1, 1)
                    """,
                    (pid, uid, rname, rating, comment),
                )

        # Vouchers
        vouchers = [
            ("BEMSSMI10", "Diskon 10% Khusus Mahasiswa & Umum", "percent", 10, 100000, 40000, 200, 12),
            ("MAHASISWA25", "Potongan Langsung Rp 25.000", "fixed", 25000, 150000, None, 100, 8),
            ("MERCHBARU", "Diskon 15% Koleksi Apparel Terbaru", "percent", 15, 200000, 60000, 100, 5),
            ("ONGKIRHEMAT", "Subsidi Hemat Rp 15.000", "fixed", 15000, 75000, None, 300, 19),
        ]
        conn.executemany(
            """
            INSERT INTO vouchers (code, title, discount_type, discount_value, min_purchase, max_discount, usage_limit, used_count)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            vouchers,
        )

        # Sample Orders for realistic dashboard & order history
        now = datetime.now()
        sample_orders = [
            {
                "invoice": "INV-SSMI-20261214-1001",
                "user_id": budi_id,
                "name": "Budi Santoso",
                "email": "budi@mahasiswa.id",
                "phone": "081234567890",
                "prov": "Jawa Barat",
                "city": "Depok",
                "dist": "Beji",
                "zip": "16424",
                "addr": "Jl. Kukusan Teknik No. 18, Beji",
                "courier": "JNE",
                "svc": "REG (Reguler)",
                "ship_cost": 10000,
                "resi": "JNE-018299481201",
                "subtotal": 224000,
                "discount": 22400,
                "voucher": "BEMSSMI10",
                "total": 211600,
                "channel": "QRIS",
                "status": "completed",
                "days_ago": 2,
                "items": [
                    ("BEM-HD-001", "L - Emerald Green", 185000, 1),
                    ("BEM-LY-005", "Emerald Pattern + Holder Hitam", 39000, 1),
                ],
            },
            {
                "invoice": "INV-SSMI-20261215-1002",
                "user_id": siti_id,
                "name": "Siti Rahmawati",
                "email": "siti@mahasiswa.id",
                "phone": "085611223344",
                "prov": "DKI Jakarta",
                "city": "Jakarta Selatan",
                "dist": "Pancoran",
                "zip": "12780",
                "addr": "Jl. Kalibata Tengah No. 21, Pancoran",
                "courier": "SICEPAT",
                "svc": "BEST",
                "ship_cost": 18000,
                "resi": "SCP-8891200412",
                "subtotal": 265000,
                "discount": 25000,
                "voucher": "MAHASISWA25",
                "total": 258000,
                "channel": "VIRTUAL_ACCOUNT_BCA",
                "status": "shipped",
                "days_ago": 1,
                "items": [
                    ("BEM-VR-002", "M - Navy Gold", 265000, 1),
                ],
            },
            {
                "invoice": "INV-SSMI-20261216-1003",
                "user_id": budi_id,
                "name": "Budi Santoso",
                "email": "budi@mahasiswa.id",
                "phone": "081234567890",
                "prov": "Jawa Barat",
                "city": "Depok",
                "dist": "Beji",
                "zip": "16424",
                "addr": "Jl. Kukusan Teknik No. 18, Beji",
                "courier": "PICKUP",
                "svc": "Ambil di Sekretariat BEM SSMI",
                "ship_cost": 0,
                "resi": "",
                "subtotal": 95000,
                "discount": 0,
                "voucher": "",
                "total": 95000,
                "channel": "VIRTUAL_ACCOUNT_BANK_MANDIRI",
                "status": "paid",
                "days_ago": 0,
                "items": [
                    ("BEM-TM-006", "Matte Teal", 95000, 1),
                ],
            },
        ]

        for so in sample_orders:
            created_str = (now - timedelta(days=so["days_ago"])).strftime("%Y-%m-%d %H:%M:%S")
            paid_str = (now - timedelta(days=so["days_ago"]) + timedelta(minutes=8)).strftime("%Y-%m-%d %H:%M:%S")
            shipped_str = paid_str if so["status"] in {"shipped", "completed"} else None
            comp_str = paid_str if so["status"] == "completed" else None

            cur = conn.execute(
                """
                INSERT INTO orders (
                    invoice_number, user_id, customer_name, customer_email, customer_phone,
                    shipping_province, shipping_city, shipping_district, shipping_postal_code, shipping_address,
                    courier_code, courier_service, shipping_cost, tracking_number,
                    subtotal, discount_amount, voucher_code, total_amount,
                    payment_method_pref, payment_channel, status, paid_at, shipped_at, completed_at, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    so["invoice"],
                    so["user_id"],
                    so["name"],
                    so["email"],
                    so["phone"],
                    so["prov"],
                    so["city"],
                    so["dist"],
                    so["zip"],
                    so["addr"],
                    so["courier"],
                    so["svc"],
                    so["ship_cost"],
                    so["resi"],
                    so["subtotal"],
                    so["discount"],
                    so["voucher"],
                    so["total"],
                    so["channel"],
                    so["channel"],
                    so["status"],
                    paid_str,
                    shipped_str,
                    comp_str,
                    created_str,
                    created_str,
                ),
            )
            oid = cur.lastrowid
            for sku, vlabel, uprice, qty in so["items"]:
                pid = product_id_map[sku]
                p_row = conn.execute("SELECT name, image_url FROM products WHERE id = ?", (pid,)).fetchone()
                conn.execute(
                    """
                    INSERT INTO order_items (order_id, product_id, product_name, variant_label, sku, image_url, unit_price, quantity, subtotal)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (oid, pid, p_row["name"], vlabel, sku, p_row["image_url"], uprice, qty, uprice * qty),
                )

            conn.execute(
                """
                INSERT INTO doku_transactions (
                    order_id, invoice_number, request_id, doku_uuid, mode, payment_url, payment_method,
                    va_number, qris_payload, status, amount, signature_verified, paid_at, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, 'simulator', ?, ?, ?, ?, 'SUCCESS', ?, 1, ?, ?, ?)
                """,
                (
                    oid,
                    so["invoice"],
                    f"REQ-{so['invoice']}",
                    f"UUID-{so['invoice']}",
                    f"/doku-simulator/{so['invoice']}",
                    so["channel"],
                    generate_va_number(so["invoice"], so["channel"]),
                    generate_qris_payload(so["invoice"], so["total"]),
                    so["total"],
                    paid_str,
                    created_str,
                    paid_str,
                ),
            )

        conn.commit()
    finally:
        conn.close()
