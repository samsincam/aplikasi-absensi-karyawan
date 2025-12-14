from datetime import datetime, date
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from Backend.database.models import db, AttendanceManual, AttendanceWifi

ALLOWED_EXTENSIONS = {'pdf', 'jpg', 'jpeg', 'png', 'doc', 'docx'}
MAX_CONTENT_LENGTH = 16 * 1024 * 1024

checkin_bp = Blueprint("checkin", __name__)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@checkin_bp.route("/attendance/manual", methods=["POST", "OPTIONS"])
@jwt_required() 
def manual_check_in():
    if request.method == "OPTIONS":
        return jsonify({"msg": "Preflight OK"}), 200

    user_id = int(get_jwt_identity())
    print("JWT Identity:", user_id)
    if not user_id:
        return jsonify({"msg": "Token tidak valid atau kadaluarsa"}), 422

    tanggal = request.form.get("tanggal")
    jam = request.form.get("jam")
    reason = request.form.get("reason")
    file = request.files.get("file")

    if not tanggal or not jam:
        return jsonify({"msg": "Tanggal dan jam wajib diisi"}), 400

    try:
        tanggal_obj = datetime.strptime(tanggal, "%Y-%m-%d").date()
        jam_obj = datetime.strptime(jam, "%H:%M").time()
        checkin_at = datetime.combine(tanggal_obj, jam_obj)
    except ValueError:
        return jsonify({"msg": "Format tanggal/jam salah"}), 400

    photo_data, photo_mime = None, None
    if file:
        if not allowed_file(file.filename):
            return jsonify({"msg": "Format file tidak diizinkan"}), 400
        
        file_data = file.read()
        if len(file_data) > MAX_CONTENT_LENGTH:
            return jsonify({"msg": "Ukuran file terlalu besar (maksimal 16MB)"}), 400

        photo_data = file_data
        photo_mime = file.mimetype

    existing = AttendanceManual.query.filter_by(
        user_id=user_id,
        date=tanggal_obj
    ).first()
    
    if existing:
        return jsonify({"msg": "Anda sudah melakukan absen hari ini"}), 400

    # otomatis set lokasi_metode = "manual"
    attendance = AttendanceManual(
        user_id=user_id,
        date=tanggal_obj,
        checkin_at=checkin_at,
        reason=reason,
        photo=photo_data,
        photo_mime=photo_mime,
        lokasi_metode="manual"
    )

    try:
        db.session.add(attendance)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({"msg": "Gagal menyimpan data!", "error": str(e)}), 500

    return jsonify({
        "msg": "Absensi manual berhasil disimpan",
        "data": {
            "id": attendance.id,
            "date": str(attendance.date),
            "checkin_at": attendance.checkin_at.strftime("%Y-%m-%d %H:%M:%S"),
            "reason": attendance.reason,
            "has_photo": bool(attendance.photo),
            "lokasi_metode": attendance.lokasi_metode
        }
    }), 201

@checkin_bp.route("/attendance/today", methods=["GET"])
@jwt_required()
def check_today_attendance():
    user_id = int(get_jwt_identity())
    if not user_id:
        return jsonify({"msg": "Token tidak valid atau kadaluarsa"}), 422

    today = date.today()

    # cek di AttendanceManual dulu
    manual = AttendanceManual.query.filter_by(
        user_id=user_id,
        date=today
    ).first()

    # cek di AttendanceWifi kalau manual kosong
    wifi = AttendanceWifi.query.filter_by(
        user_id=user_id,
        date=today
    ).first()

    existing = manual or wifi

    if existing:
        return jsonify({
            "absen": True,
            "msg": "Anda sudah melakukan absen hari ini",
            "data": {
                "id": existing.id,
                "date": str(existing.date),
                "checkin_at": existing.checkin_at.strftime("%Y-%m-%d %H:%M:%S"),
                "checkout_at": existing.checkout_at.strftime("%Y-%m-%d %H:%M:%S") if existing.checkout_at else None,
                "reason": getattr(existing, "reason", None),
                "has_photo": bool(getattr(existing, "photo", None)),
                "lokasi_metode": existing.lokasi_metode
            }
        }), 200

    return jsonify({
        "absen": False,
        "msg": "Belum ada absen hari ini"
    }), 200

