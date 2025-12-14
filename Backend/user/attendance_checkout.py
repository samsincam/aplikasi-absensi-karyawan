# attendance_checkout.py
from datetime import datetime
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from Backend.database.models import db, AttendanceWifi, AttendanceManual

checkout_bp = Blueprint("attendance_checkout", __name__)

@checkout_bp.route("/checkout", methods=["POST"])
@jwt_required()
def attendance_checkout():
    user_id = int(get_jwt_identity())
    today = datetime.now().date()

    # cek apakah user absen via wifi
    attendance_wifi = AttendanceWifi.query.filter_by(user_id=user_id, date=today).first()
    if attendance_wifi and not attendance_wifi.checkout_at:
        attendance_wifi.checkout_at = datetime.now()
        try:
            db.session.commit()
            return jsonify({
                "msg": "Checkout WiFi berhasil",
                "method": "wifi",
                "data": {
                    "id": attendance_wifi.id,
                    "date": str(attendance_wifi.date),
                    "checkin_at": attendance_wifi.checkin_at.strftime("%Y-%m-%d %H:%M:%S"),
                    "checkout_at": attendance_wifi.checkout_at.strftime("%Y-%m-%d %H:%M:%S"),
                }
            }), 200
        except Exception as e:
            db.session.rollback()
            return jsonify({"msg": "Gagal simpan checkout WiFi", "error": str(e)}), 500

    # kalau tidak ada wifi → cek manual
    attendance_manual = AttendanceManual.query.filter_by(user_id=user_id, date=today).first()
    if attendance_manual and not attendance_manual.checkout_at:
        attendance_manual.checkout_at = datetime.now()
        try:
            db.session.commit()
            return jsonify({
                "msg": "Checkout Manual berhasil",
                "method": "manual",
                "data": {
                    "id": attendance_manual.id,
                    "date": str(attendance_manual.date),
                    "checkin_at": attendance_manual.checkin_at.strftime("%Y-%m-%d %H:%M:%S"),
                    "checkout_at": attendance_manual.checkout_at.strftime("%Y-%m-%d %H:%M:%S"),
                }
            }), 200
        except Exception as e:
            db.session.rollback()
            return jsonify({"msg": "Gagal simpan checkout Manual", "error": str(e)}), 500

    return jsonify({"msg": "Belum ada checkin hari ini atau sudah checkout"}), 400
