# checkin_wifi.py
from datetime import datetime
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from Backend.database.models import db, AttendanceWifi, Device
import ipaddress
import os

wifi_bp = Blueprint("wifi_checkin", __name__)

# Ambil allowed office IPs dari environment variable
ALLOWED_OFFICE_IPS = [
    ip.strip() for ip in os.getenv("ALLOWED_OFFICE_IPS", "").split(",") if ip.strip()
]

def get_client_ip():
    # pakai X-Forwarded-For kalau ada, fallback ke remote_addr
    forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    return forwarded or request.remote_addr

def is_ip_allowed(ip):
    try:
        ip_addr = ipaddress.ip_address(ip)
        for cidr in ALLOWED_OFFICE_IPS:
            if ip_addr in ipaddress.ip_network(cidr, strict=False):
                return True
        return False
    except ValueError:
        return False

# --------------------------------------------------
# ROUTE: Check-in WiFi
# --------------------------------------------------
@wifi_bp.route("/checkin", methods=["POST"])
@jwt_required()
def wifi_checkin():
    user_id = int(get_jwt_identity())
    device_id = request.headers.get("X-Device-Id") or request.json.get("device_id")

    if not device_id:
        return jsonify({"msg": "Device ID wajib dikirim"}), 400

    # validasi device aktif milik user
    device = Device.query.filter_by(user_id=user_id, device_id=device_id, is_active=True).first()
    if not device:
        return jsonify({"msg": "Device tidak valid atau tidak aktif"}), 400

    ip = get_client_ip()
    print("DEBUG client_ip:", ip, "ALLOWED_OFFICE_IPS:", ALLOWED_OFFICE_IPS)
    if not is_ip_allowed(ip):
        return jsonify({"msg": f"IP {ip} tidak diizinkan untuk absensi WiFi"}), 403

    today = datetime.now().date()
    existing = AttendanceWifi.query.filter_by(user_id=user_id, date=today).first()
    if existing:
        return jsonify({"msg": "Anda sudah check-in via WiFi hari ini"}), 400

    attendance = AttendanceWifi(
        user_id=user_id,
        date=today,
        checkin_at=datetime.now(),
        location_id=None,       # optional, kalau ada lokasi
        lat=None,               # optional
        lon=None,               # optional
        lokasi_metode="wifi"    # menandai metode absensi
    )

    try:
        db.session.add(attendance)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({"msg": "Gagal menyimpan data!", "error": str(e)}), 500

    return jsonify({
        "msg": "Check-in WiFi berhasil",
        "data": {
            "id": attendance.id,
            "date": str(attendance.date),
            "checkin_at": attendance.checkin_at.strftime("%Y-%m-%d %H:%M:%S"),
            "location": attendance.location.name if attendance.location else None,
            "lokasi_metode": attendance.lokasi_metode
        }
    }), 201


# --------------------------------------------------
# ROUTE: Status Absensi Hari Ini
# --------------------------------------------------
@wifi_bp.route("/today", methods=["GET"])
@jwt_required()
def wifi_today():
    user_id = int(get_jwt_identity())
    today = datetime.now().date()
    attendance = AttendanceWifi.query.filter_by(user_id=user_id, date=today).first()

    if attendance:
        return jsonify({
            "absen": True,
            "data": {
                "id": attendance.id,
                "date": str(attendance.date),
                "checkin_at": attendance.checkin_at.strftime("%Y-%m-%d %H:%M:%S"),
                "checkout_at": attendance.checkout_at.strftime("%Y-%m-%d %H:%M:%S") if attendance.checkout_at else None,
                "lokasi_metode": attendance.lokasi_metode,
                "location": attendance.location.name if attendance.location else None
            },
            "msg": "Anda sudah absen WiFi hari ini"
        }), 200

    return jsonify({"absen": False, "msg": "Belum ada absen WiFi hari ini"}), 200
