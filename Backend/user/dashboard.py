from datetime import datetime, date, timedelta, timezone
from flask import Flask, jsonify, request
from flask_jwt_extended import JWTManager, jwt_required, get_jwt_identity
from Backend.database.models import Attendance, AttendanceManual, AttendanceWifi, LeaveRequest, CalendarEvent
from zoneinfo import ZoneInfo
import os
from app import app

app.config["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET", "devsecret")

try:
    TZ = ZoneInfo("Asia/Jakarta")
except Exception:
    TZ = None


def to_local(dt: datetime):
    if dt is None:
        return None
    if TZ is None:
        return dt
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(TZ)


def fmt_time_ampm(dt: datetime | None):
    if dt is None:
        return None
    dt = to_local(dt)
    return dt.strftime("%I:%M %p").lstrip("0")


def fmt_date_en(d):
    if isinstance(d, datetime):
        d = d.date()
    return d.strftime("%b %d, %Y")


def fmt_duration(delta: timedelta | None):
    if not delta or delta.total_seconds() <= 0:
        return "-"
    mins = int(delta.total_seconds() // 60)
    h, m = divmod(mins, 60)
    return f"{h}h {m:02d}m"


# --------------------- STATUS HARI INI ---------------------
@app.route('/status-kehadiran', methods=['GET'])
@jwt_required()
def get_attendance_status():
    user_id = int(get_jwt_identity())
    today_local = to_local(datetime.utcnow()).date()

    # cek semua sumber absensi
    att_manual = AttendanceManual.query.filter_by(user_id=user_id, date=today_local).first()
    att_wifi   = AttendanceWifi.query.filter_by(user_id=user_id, date=today_local).first()
    att_base   = Attendance.query.filter_by(user_id=user_id, date=today_local).first()

    att_today = att_manual or att_wifi or att_base

    current_status = "belum hadir"
    checkin_time_str = None
    today_hours_str = "-"

    if att_today and att_today.checkin_at:
        current_status = "hadir"
        checkin_time_str = fmt_time_ampm(att_today.checkin_at)

        if att_today.checkout_at:
            today_hours_str = fmt_duration(att_today.checkout_at - att_today.checkin_at)
        else:
            now = datetime.utcnow()
            today_hours_str = fmt_duration(now - att_today.checkin_at)

    return jsonify({
        "currentStatus": current_status,
        "checkInTime": checkin_time_str,
        "todayHours": today_hours_str
    })


# --------------------- UPCOMING EVENTS ---------------------
@app.route('/upcoming-events', methods=['GET'])
@jwt_required()
def get_upcoming_events():
    user_id = int(get_jwt_identity())
    events = CalendarEvent.query.filter(
        CalendarEvent.user_id == user_id,
        CalendarEvent.start_datetime >= datetime.utcnow()
    ).order_by(CalendarEvent.start_datetime.asc()).limit(5).all()

    result = []
    for ev in events:
        dt_str = to_local(ev.start_datetime).strftime("%b %d, %Y %I:%M %p")
        result.append({
            "title": ev.title,
            "datetime": dt_str,
            "description": ev.description
        })

    return jsonify(result)


# --------------------- DASHBOARD DATA ---------------------
@app.route('/dashboard-data', methods=['GET'])
@jwt_required()
def get_dashboard_data():
    user_id = int(get_jwt_identity())
    today_local = to_local(datetime.utcnow()).date()

    # --- gabungkan 3 jenis absensi ---
    att_manual = AttendanceManual.query.filter_by(user_id=user_id, date=today_local).first()
    att_wifi   = AttendanceWifi.query.filter_by(user_id=user_id, date=today_local).first()
    att_base   = Attendance.query.filter_by(user_id=user_id, date=today_local).first()

    att_today = att_manual or att_wifi or att_base

    today_hours_str = "-"
    checkin_time = None

    if att_today and att_today.checkin_at:
        checkin_time = fmt_time_ampm(att_today.checkin_at)

        if att_today.checkout_at:
            today_hours_str = fmt_duration(att_today.checkout_at - att_today.checkin_at)
        else:
            now = datetime.utcnow()
            today_hours_str = fmt_duration(now - att_today.checkin_at)

    # --- upcoming events ---
    events = CalendarEvent.query.filter(
        CalendarEvent.user_id == user_id,
        CalendarEvent.start_datetime >= datetime.utcnow()
    ).order_by(CalendarEvent.start_datetime.asc()).limit(5).all()

    upcoming_list = []
    for ev in events:
        dt = to_local(ev.start_datetime)
        dt_str = dt.strftime("%b %d, %Y %I:%M %p")
        upcoming_list.append({"title": ev.title, "datetime": dt_str})

    # --- pending leave requests ---
    pending = LeaveRequest.query.filter(
        LeaveRequest.user_id == user_id,
        LeaveRequest.status == "pending"
    ).limit(5).all()

    pending_list = []
    for p in pending:
        pending_list.append({
            "title": p.leave_type.capitalize(),
            "dateRange": f"{fmt_date_en(p.start_date)} - {fmt_date_en(p.end_date)}",
            "reason": p.reason,
            "status": "pending"
        })

    # --- attendance history (gabungan) ---
    # disini kita ambil dari `AttendanceManual` dan `AttendanceWifi` dan `Attendance`
    # lalu satukan berdasarkan tanggal paling terbaru
    history_manual = AttendanceManual.query.filter_by(user_id=user_id).all()
    history_wifi = AttendanceWifi.query.filter_by(user_id=user_id).all()
    history_main = Attendance.query.filter_by(user_id=user_id).all()

    combined = history_manual + history_wifi + history_main
    combined_sorted = sorted(combined, key=lambda x: x.date, reverse=True)[:10]

    history_list = []
    for att in combined_sorted:
        history_list.append({
            "date": fmt_date_en(att.date),
            "checkIn": fmt_time_ampm(att.checkin_at),
            "checkOut": fmt_time_ampm(att.checkout_at),
            "hours": fmt_duration((att.checkout_at - att.checkin_at) if att.checkin_at else None),
            "status": "Hadir" if att.checkin_at else "Tidak Hadir"
        })

    return jsonify({
        "timeCard": {
            "todayHours": today_hours_str,
            "checkIn": checkin_time
        },
        "upcomingEvents": upcoming_list,
        "pendingRequests": pending_list,
        "attendanceHistory": history_list
    })


@app.route('', methods=['GET'])
@jwt_required()
def dashboard_redirect():
    return jsonify({"redirect": "dashboard-data"}), 200

