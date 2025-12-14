from flask import Blueprint, jsonify
from Backend.database.models import (
    db,
    AttendanceWifi,
    AttendanceManual,
    Location,
    CalendarEvent,
    Submission,
    LeaveRequest
)
from datetime import datetime, timedelta
from flask_jwt_extended import jwt_required, get_jwt_identity

halaman_hari_ini = Blueprint("halaman_hari_ini", __name__)


# Helper: format jam kerja
def calculate_work_hours(checkin, checkout):
    if not checkin:
        return "-"
    if not checkout:
        return "Belum Checkout"

    delta = checkout - checkin
    hours = delta.seconds // 3600
    minutes = (delta.seconds % 3600) // 60
    return f"{hours} jam {minutes} menit"


@halaman_hari_ini.route("/dashboard", methods=["POST"])
@jwt_required()
def dashboard_data():
    user_id = int(get_jwt_identity())
    today = datetime.now().date()

    # --------------------------------------------------
    # 1. Ambil data kehadiran user hari ini
    # --------------------------------------------------
    wifi = AttendanceWifi.query.filter(
        AttendanceWifi.user_id == user_id,
        AttendanceWifi.date == today
    ).first()

    manual = AttendanceManual.query.filter(
        AttendanceManual.user_id == user_id,
        AttendanceManual.date == today
    ).first()

    attendance = wifi if wifi else manual

    checkin_time = attendance.checkin_at if attendance else None
    checkout_time = attendance.checkout_at if attendance else None

    today_hours = calculate_work_hours(checkin_time, checkout_time)

    # --------------------------------------------------
    # 2. Upcoming Events
    # --------------------------------------------------
    events = CalendarEvent.query.filter(
        CalendarEvent.date >= today
    ).order_by(CalendarEvent.date.asc()).limit(5).all()

    upcoming = []
    for e in events:
        formatted_datetime = None
        if e.date and e.time:
            formatted_datetime = f"{e.date} {e.time}"
        elif e.date:
            formatted_datetime = str(e.date)
        else:
            formatted_datetime = "-"

        upcoming.append({
            "title": e.title,
            "datetime": formatted_datetime
        })

    # --------------------------------------------------
    # 3. Pending Requests
    # --------------------------------------------------
    pending_submissions = Submission.query.filter_by(
        user_id=user_id,
        status="pending"
    ).all()

    pending_leave = LeaveRequest.query.filter_by(
        user_id=user_id,
        status="pending"
    ).all()

    pending_requests = []

    for req in pending_submissions:
        pending_requests.append({
            "title": req.permission_type.capitalize(),
            "dateRange": f"{req.start_date} - {req.end_date}",
            "reason": req.reason,
            "status": req.status
        })

    for req in pending_leave:
        pending_requests.append({
            "title": "Cuti",
            "dateRange": f"{req.start_date} - {req.end_date}",
            "reason": req.reason,
            "status": req.status
        })

    # --------------------------------------------------
    # 4. Riwayat kehadiran 7 hari terakhir
    # --------------------------------------------------
    last_week = today - timedelta(days=7)

    hist_wifi = AttendanceWifi.query.filter(
        AttendanceWifi.user_id == user_id,
        AttendanceWifi.date >= last_week
    ).order_by(AttendanceWifi.date.desc()).all()

    hist_manual = AttendanceManual.query.filter(
        AttendanceManual.user_id == user_id,
        AttendanceManual.date >= last_week
    ).order_by(AttendanceManual.date.desc()).all()

    history = []

    for h in hist_wifi + hist_manual:
        checkin = h.checkin_at
        checkout = h.checkout_at

        history.append({
            "date": str(h.date),
            "checkIn": checkin.strftime("%H:%M") if checkin else "-",
            "checkOut": checkout.strftime("%H:%M") if checkout else "-",
            "hours": calculate_work_hours(checkin, checkout),
            "status": "Hadir" if checkin else "Belum Hadir"
        })

    # Sort descending by date
    history = sorted(history, key=lambda x: x["date"], reverse=True)

    # --------------------------------------------------
    # FINAL RESPONSE
    # --------------------------------------------------
    return jsonify({
        "timeCard": {
            "todayHours": today_hours,
            "checkIn": checkin_time.strftime("%H:%M") if checkin_time else "-"
        },
        "upcomingEvents": upcoming,
        "pendingRequests": pending_requests,
        "attendanceHistory": history
    })
