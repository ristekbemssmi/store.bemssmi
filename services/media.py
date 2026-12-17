import io
import uuid
from pathlib import Path
from typing import Tuple

import qrcode
from PIL import Image, ImageDraw, ImageFont
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from config import Config


def allowed_file(filename: str) -> bool:
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in Config.ALLOWED_IMAGE_EXTENSIONS


def save_uploaded_image(file: FileStorage, subfolder: str = "") -> str | None:
    """Validate and safely store an uploaded product image under static/uploads/."""
    if not file or not file.filename:
        return None
    if not allowed_file(file.filename):
        raise ValueError("Format file tidak didukung. Gunakan PNG, JPG, JPEG, WEBP, atau GIF.")

    original = secure_filename(file.filename)
    ext = original.rsplit(".", 1)[1].lower()
    unique_name = f"{uuid.uuid4().hex[:16]}.{ext}"

    upload_dir = Path(Config.UPLOAD_FOLDER)
    if subfolder:
        upload_dir = upload_dir / subfolder
    upload_dir.mkdir(parents=True, exist_ok=True)

    dest = upload_dir / unique_name
    file.save(str(dest))

    rel = f"/static/uploads/{subfolder + '/' if subfolder else ''}{unique_name}"
    return rel


def generate_qris_png_bytes(qris_payload: str) -> bytes:
    """Render a crisp QRIS QR code PNG in memory."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(qris_payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0F172A", back_color="#FFFFFF")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _load_font(size: int, bold: bool = False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore


def _draw_product_illustration(
    draw: ImageDraw.ImageDraw,
    style: str,
    accent_rgb: Tuple[int, int, int],
    w: int,
    h: int,
) -> None:
    """Draw clean geometric studio product silhouette in center canvas."""
    cx, cy = w // 2, h // 2 - 18
    dark = (15, 23, 42)
    light = (248, 250, 252)
    muted = (226, 232, 240)

    # Soft studio shadow
    draw.ellipse([cx - 130, cy + 115, cx + 130, cy + 150], fill=(203, 213, 225))

    if style in {"hoodie", "jacket", "varsity"}:
        # Sleeves + torso silhouette
        draw.polygon(
            [
                (cx - 85, cy - 90),
                (cx - 165, cy - 20),
                (cx - 135, cy + 70),
                (cx - 85, cy + 15),
                (cx - 85, cy + 115),
                (cx + 85, cy + 115),
                (cx + 85, cy + 15),
                (cx + 135, cy + 70),
                (cx + 165, cy - 20),
                (cx + 85, cy - 90),
            ],
            fill=accent_rgb,
        )
        # Collar / hood
        draw.ellipse([cx - 52, cy - 125, cx + 52, cy - 65], fill=dark)
        draw.rounded_rectangle([cx - 45, cy - 30, cx + 45, cy + 30], radius=10, fill=light)
    elif style in {"shirt", "polo"}:
        draw.polygon(
            [
                (cx - 65, cy - 95),
                (cx - 145, cy - 45),
                (cx - 115, cy + 25),
                (cx - 75, cy + 0),
                (cx - 75, cy + 115),
                (cx + 75, cy + 115),
                (cx + 75, cy + 0),
                (cx + 115, cy + 25),
                (cx + 145, cy - 45),
                (cx + 65, cy - 95),
            ],
            fill=accent_rgb,
        )
        draw.pieslice([cx - 38, cy - 115, cx + 38, cy - 65], 0, 180, fill=light)
    elif style == "tote":
        draw.arc([cx - 55, cy - 140, cx + 55, cy - 40], 180, 360, fill=dark, width=14)
        draw.rounded_rectangle([cx - 95, cy - 60, cx + 95, cy + 120], radius=16, fill=accent_rgb)
        draw.rounded_rectangle([cx - 60, cy - 10, cx + 60, cy + 60], radius=10, fill=light)
    elif style == "tumbler":
        draw.rounded_rectangle([cx - 44, cy - 125, cx + 44, cy - 90], radius=10, fill=dark)
        draw.rounded_rectangle([cx - 52, cy - 95, cx + 52, cy + 120], radius=18, fill=accent_rgb)
        draw.rectangle([cx - 52, cy - 15, cx + 52, cy + 35], fill=light)
    elif style == "lanyard":
        draw.polygon([(cx - 75, cy - 120), (cx - 15, cy + 10), (cx + 15, cy + 10), (cx + 75, cy - 120), (cx + 45, cy - 120), (cx, cy - 25), (cx - 45, cy - 120)], fill=accent_rgb)
        draw.rounded_rectangle([cx - 55, cy + 15, cx + 55, cy + 125], radius=12, fill=light, outline=dark, width=5)
        draw.rounded_rectangle([cx - 35, cy + 35, cx + 35, cy + 65], radius=6, fill=accent_rgb)
    elif style == "backpack":
        draw.arc([cx - 40, cy - 135, cx + 40, cy - 75], 180, 360, fill=dark, width=12)
        draw.rounded_rectangle([cx - 95, cy - 100, cx + 95, cy + 120], radius=36, fill=accent_rgb)
        draw.rounded_rectangle([cx - 70, cy + 5, cx + 70, cy + 95], radius=18, fill=dark)
        draw.line([cx - 70, cy + 28, cx + 70, cy + 28], fill=light, width=5)
    elif style == "tech":
        # Headphones / TWS / mouse gadget card
        draw.rounded_rectangle([cx - 95, cy - 95, cx + 95, cy + 95], radius=28, fill=dark)
        draw.ellipse([cx - 60, cy - 60, cx + 60, cy + 60], fill=accent_rgb)
        draw.ellipse([cx - 26, cy - 26, cx + 26, cy + 26], fill=light)
    elif style == "book":
        draw.rounded_rectangle([cx - 88, cy - 110, cx + 88, cy + 115], radius=12, fill=accent_rgb)
        draw.rectangle([cx - 88, cy - 110, cx - 64, cy + 115], fill=dark)
        draw.rounded_rectangle([cx - 45, cy - 65, cx + 65, cy + 15], radius=8, fill=light)
    elif style == "ticket":
        draw.rounded_rectangle([cx - 140, cy - 70, cx + 140, cy + 70], radius=18, fill=accent_rgb)
        draw.ellipse([cx - 155, cy - 18, cx - 125, cy + 18], fill=muted)
        draw.ellipse([cx + 125, cy - 18, cx + 155, cy + 18], fill=muted)
        draw.rounded_rectangle([cx - 105, cy - 38, cx + 45, cy + 38], radius=10, fill=light)
        draw.rounded_rectangle([cx + 60, cy - 38, cx + 112, cy + 38], radius=8, fill=dark)
    else:
        draw.rounded_rectangle([cx - 95, cy - 95, cx + 95, cy + 95], radius=24, fill=accent_rgb)
        draw.rounded_rectangle([cx - 55, cy - 55, cx + 55, cy + 55], radius=14, fill=light)


def ensure_product_artwork(
    filename: str,
    title: str,
    badge: str,
    style: str,
    bg_hex: str = "#ECFDF5",
    accent_hex: str = "#0F766E",
) -> str:
    """Create crisp local studio product artwork PNG if it doesn't exist yet and return its URL path."""
    out_dir = Path(Config.PRODUCT_IMAGE_FOLDER)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / filename
    url_path = f"/static/images/products/{filename}"
    if out_path.exists():
        return url_path

    w, h = 720, 720
    bg_rgb = _hex_to_rgb(bg_hex)
    accent_rgb = _hex_to_rgb(accent_hex)

    img = Image.new("RGB", (w, h), bg_rgb)
    draw = ImageDraw.Draw(img)

    # Subtle decorative geometric backdrop circles
    lighter = tuple(min(255, c + 14) for c in bg_rgb)
    draw.ellipse([-90, -90, 320, 320], fill=lighter)
    draw.ellipse([420, 420, 820, 820], fill=lighter)

    _draw_product_illustration(draw, style, accent_rgb, w, h)

    # Brand badge pill at top-left
    font_badge = _load_font(22, bold=True)
    font_title = _load_font(28, bold=True)
    font_sub = _load_font(20, bold=False)

    draw.rounded_rectangle([36, 36, 310, 84], radius=24, fill=(15, 23, 42))
    draw.text((56, 48), badge[:22], fill=(255, 255, 255), font=font_badge)

    # Clean bottom caption bar
    draw.rounded_rectangle([36, h - 134, w - 36, h - 34], radius=20, fill=(255, 255, 255))
    draw.text((60, h - 116), title[:32], fill=(15, 23, 42), font=font_title)
    draw.text((60, h - 76), "BEM SSMI Official Store • Garansi Produk Original", fill=(71, 85, 105), font=font_sub)

    img.save(str(out_path), format="PNG", optimize=True)
    return url_path
