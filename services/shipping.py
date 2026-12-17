import math


INDONESIAN_PROVINCES = [
    {"name": "DKI Jakarta", "zone": 1, "cities": ["Jakarta Pusat", "Jakarta Selatan", "Jakarta Barat", "Jakarta Timur", "Jakarta Utara"]},
    {"name": "Jawa Barat", "zone": 1, "cities": ["Depok", "Bekasi", "Bogor", "Bandung", "Cimahi", "Karawang", "Cirebon"]},
    {"name": "Banten", "zone": 1, "cities": ["Tangerang", "Tangerang Selatan", "Serang", "Cilegon"]},
    {"name": "Jawa Tengah", "zone": 2, "cities": ["Semarang", "Surakarta (Solo)", "Magelang", "Purwokerto", "Tegal"]},
    {"name": "DI Yogyakarta", "zone": 2, "cities": ["Yogyakarta", "Sleman", "Bantul"]},
    {"name": "Jawa Timur", "zone": 2, "cities": ["Surabaya", "Malang", "Sidoarjo", "Kediri", "Jember"]},
    {"name": "Sumatera Utara", "zone": 3, "cities": ["Medan", "Binjai", "Deli Serdang", "Pematangsiantar"]},
    {"name": "Sumatera Barat", "zone": 3, "cities": ["Padang", "Bukittinggi"]},
    {"name": "Sumatera Selatan", "zone": 3, "cities": ["Palembang", "Prabumulih"]},
    {"name": "Lampung", "zone": 2, "cities": ["Bandar Lampung", "Metro"]},
    {"name": "Riau & Kepulauan Riau", "zone": 3, "cities": ["Pekanbaru", "Batam", "Tanjungpinang"]},
    {"name": "Bali", "zone": 3, "cities": ["Denpasar", "Badung", "Gianyar"]},
    {"name": "Kalimantan Timur", "zone": 4, "cities": ["Balikpapan", "Samarinda"]},
    {"name": "Kalimantan Selatan", "zone": 4, "cities": ["Banjarmasin", "Banjarbaru"]},
    {"name": "Sulawesi Selatan", "zone": 4, "cities": ["Makassar", "Gowa"]},
    {"name": "Papua & Maluku", "zone": 5, "cities": ["Jayapura", "Ambon", "Sorong"]},
]

COURIER_SERVICES = [
    {"code": "PICKUP", "service": "Ambil di Sekretariat BEM SSMI", "etd": "Siap 1-2 jam kerja", "base_per_kg": 0, "multiplier": 0.0, "desc": "Gratis pengambilan langsung di Sekretariat BEM SSMI"},
    {"code": "JNE", "service": "REG (Reguler)", "etd": "2-4 hari", "base_per_kg": 10000, "multiplier": 1.0, "desc": "Pengiriman reguler ekonomis & andal"},
    {"code": "JNE", "service": "YES (Yakin Esok Sampai)", "etd": "1 hari", "base_per_kg": 19000, "multiplier": 1.35, "desc": "Pengiriman kilat prioritas esok hari"},
    {"code": "JNT", "service": "EZ (Reguler)", "etd": "2-3 hari", "base_per_kg": 11000, "multiplier": 1.05, "desc": "Lacak real-time setiap hari termasuk akhir pekan"},
    {"code": "SICEPAT", "service": "REG", "etd": "1-3 hari", "base_per_kg": 10500, "multiplier": 1.0, "desc": "Cepat sampai dengan tarif bersahabat"},
    {"code": "SICEPAT", "service": "BEST", "etd": "1 hari", "base_per_kg": 18000, "multiplier": 1.3, "desc": "Besok Sampai Tujuan"},
    {"code": "ANTERAJA", "service": "Reguler", "etd": "2-4 hari", "base_per_kg": 9500, "multiplier": 0.95, "desc": "Tarif hemat untuk paket mahasiswa & UMKM"},
    {"code": "GOSEND", "service": "Instant (Jabodetabek)", "etd": "2-4 jam", "base_per_kg": 24000, "multiplier": 1.15, "desc": "Kurir instan langsung ke alamat (Khusus Zona 1)"},
]


def get_province_zone(province_name: str) -> int:
    for item in INDONESIAN_PROVINCES:
        if item["name"].lower() == (province_name or "").strip().lower():
            return int(item["zone"])
    return 2


def calculate_shipping_options(province_name: str, total_weight_grams: int, subtotal: int = 0) -> list[dict]:
    """Calculate Indonesian shipping courier rates based on destination zone and weight in grams."""
    zone = get_province_zone(province_name)
    weight_kg = max(1, math.ceil(max(total_weight_grams, 100) / 1000))
    zone_factor = {1: 1.0, 2: 1.4, 3: 2.1, 4: 2.9, 5: 4.2}.get(zone, 1.5)

    options = []
    for svc in COURIER_SERVICES:
        if svc["code"] == "GOSEND" and zone != 1:
            continue
        if svc["code"] == "PICKUP":
            cost = 0
        else:
            raw_cost = svc["base_per_kg"] * zone_factor * svc["multiplier"] * weight_kg
            # Round to nearest Rp 500
            cost = int(round(raw_cost / 500.0) * 500)
            # Free shipping subsidy for Reguler >= Rp 350.000 in Zone 1-2
            if subtotal >= 350000 and zone <= 2 and svc["service"] in {"REG (Reguler)", "Reguler", "REG"}:
                cost = max(0, cost - 15000)

        options.append(
            {
                "id": f"{svc['code']}::{svc['service']}",
                "code": svc["code"],
                "service": svc["service"],
                "etd": svc["etd"],
                "cost": cost,
                "weight_kg": weight_kg,
                "desc": svc["desc"],
            }
        )
    return options


def find_shipping_rate(province_name: str, total_weight_grams: int, courier_code: str, courier_service: str, subtotal: int = 0) -> dict | None:
    """Resolve and validate a selected shipping option server-side."""
    options = calculate_shipping_options(province_name, total_weight_grams, subtotal)
    for opt in options:
        if opt["code"].upper() == courier_code.upper() and opt["service"].lower() == courier_service.lower():
            return opt
    return None
