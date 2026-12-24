import os
from pathlib import Path

import qrcode
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
QR_DIR = BASE_DIR / "qrcodes"


def build_device_link(inventory_number):
    username = os.getenv("BOT_USERNAME", "").lstrip("@")
    return f"https://t.me/{username}?start={inventory_number}"


def make_qr(inventory_number):
    QR_DIR.mkdir(exist_ok=True)
    link = build_device_link(inventory_number)
    image = qrcode.make(link)
    path = QR_DIR / f"{inventory_number}.png"
    image.save(path)
    return path, link
