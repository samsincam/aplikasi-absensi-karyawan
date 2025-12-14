# attendance_api.py
from flask import Blueprint, request, jsonify, send_file
from sqlalchemy import or_
from io import StringIO, BytesIO
import csv, base64
from Backend.database.models import db, User, AttendanceWifi, AttendanceManual, Submission

attendance_bp = Blueprint("attendance", __name__)

# 🧩 Fungsi reusable untuk ambil avatar karyawan
def get_user_avatar(user):
    if user.photo and user.photo_mime:
        photo_base64 = base64.b64encode(user.photo).decode("utf-8")
        return f"data:{user.photo_mime};base64,{photo_base64}"
    else:
        initial = user.full_name[0].upper() if user.full_name else "U"
        return f"https://via.placeholder.com/40x40/4CAF50/FFFFFF?text={initial}"


# 🧩 Fungsi reusable untuk ambil data absensi
def query_attendance_data(date_str=None, status=None, search=None):
    query_wifi = AttendanceWifi.query.join(User)
    query_manual = AttendanceManual.query.join(User)
    query_submission = Submission.query.join(User)

    # Filter tanggal
    if date_str:
        query_wifi = query_wifi.filter(AttendanceWifi.date == date_str)
        query_manual = query_manual.filter(AttendanceManual.date == date_str)
        query_submission = query_submission.filter(
            Submission.start_date <= date_str,
            Submission.end_date >= date_str
        )

    # Filter nama atau NIP
    if search:
        filter_expr = or_(
            User.full_name.like(f"%{search}%"),
            User.nip.like(f"%{search}%")
        )
        query_wifi = query_wifi.filter(filter_expr)
        query_manual = query_manual.filter(filter_expr)
        query_submission = query_submission.filter(filter_expr)

    wifi_data = [
        {
            "name": w.user.full_name,
            "nip": w.user.nip,
            "checkin": w.checkin_at.strftime("%H:%M") if w.checkin_at else "-",
            "checkout": w.checkout_at.strftime("%H:%M") if w.checkout_at else "-",
            "status": "hadir" if w.checkin_at else "tidak hadir",
            "metode": "auto",
            "lokasi_metode": w.lokasi_metode or "wifi",
            "avatar": get_user_avatar(w.user)  # ✅ Tambah avatar
        }
        for w in query_wifi.all()
    ]

    manual_data = [
        {
            "name": m.user.full_name,
            "nip": m.user.nip,
            "checkin": m.checkin_at.strftime("%H:%M") if m.checkin_at else "-",
            "checkout": m.checkout_at.strftime("%H:%M") if m.checkout_at else "-",
            "status": "hadir" if m.checkin_at else "tidak hadir",
            "metode": "manual",
            "lokasi_metode": m.lokasi_metode or "-",
            "avatar": get_user_avatar(m.user)  # ✅ Tambah avatar
        }
        for m in query_manual.all()
    ]

    submission_data = [
        {
            "name": s.user.full_name,
            "nip": s.user.nip,
            "checkin": "-",
            "checkout": "-",
            "status": "cuti",
            "metode": "N/A",
            "lokasi_metode": "-",
            "avatar": get_user_avatar(s.user)  # ✅ Tambah avatar
        }
        for s in query_submission.all()
    ]

    # Gabungkan semua data
    all_data = wifi_data + manual_data + submission_data

    # Filter status jika ada
    if status:
        all_data = [d for d in all_data if d["status"] == status]

    return all_data


# 🔹 Endpoint untuk ambil data kehadiran
@attendance_bp.route("", methods=["GET"])
def get_all_attendance():
    date_str = request.args.get("tanggal")
    status = request.args.get("status")
    search = request.args.get("search")

    data = query_attendance_data(date_str, status, search)
    return jsonify(data), 200


# 🔹 Endpoint untuk export ke CSV
@attendance_bp.route("/export", methods=["GET"])
def export_attendance():
    date_str = request.args.get("tanggal")
    status = request.args.get("status")
    search = request.args.get("search")

    data = query_attendance_data(date_str, status, search)

    # Simpan ke memory CSV
    si = StringIO()
    writer = csv.DictWriter(si, fieldnames=["name", "nip", "checkin", "checkout", "status", "metode", "lokasi_metode"])
    writer.writeheader()
    writer.writerows(data)
    si.seek(0)

    # Kirim file CSV ke client
    return send_file(
        BytesIO(si.getvalue().encode("utf-8")),
        mimetype="text/csv",
        as_attachment=True,
        download_name="attendance_report.csv"
    )
