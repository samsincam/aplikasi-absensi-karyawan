from __future__ import annotations
import os
from datetime import datetime, date, timedelta
import uuid

from flask import Flask, request, jsonify, current_app
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_cors import CORS
from flask_jwt_extended import (
    JWTManager, create_access_token, jwt_required, get_jwt_identity
)
from dotenv import load_dotenv

from Backend.database.models import (
    db, User, Device, Location,
    AttendanceManual, AttendanceWifi,
    LeaveRequest, CalendarEvent, HelpTicket
)
from Backend.utils import require_role
from Backend.user.HalamanHariIni import halaman_hari_ini
from Backend.user.checkin_manual import checkin_bp
from Backend.user.pengajuan import pengajuan_bp
from Backend.user.checkin_wifi import wifi_bp
from Backend.user.registrasi_device import register_device_bp
from Backend.user.attendance_checkout import checkout_bp
from Backend.user.profil import profile_bp
from Backend.user.auth import auth_bp

from Backend.admin.kelolaKehadiran import attendance_bp
from Backend.admin.persetujuanCuti import persetujuan_cuti_bp
from Backend.admin.kelolaKaryawan import kelola_karyawan_bp
from Backend.admin.profil import profil_admin_bp
from Backend.admin.dashboard import dashboard_bp

# --------------------------------------------------
# Config
# --------------------------------------------------
load_dotenv()

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
    "DATABASE_URL", "mysql+pymysql://root:@localhost:3306/absensi_perusahaan"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["JWT_SECRET_KEY"] = os.getenv("JWT_SECRET", "devsecret")
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(days=1)
app.config["ALLOWED_IPS"] = ["192.168.1.0/24"]


CORS(app, supports_credentials=True)

app.register_blueprint(halaman_hari_ini)
app.register_blueprint(checkin_bp)
app.register_blueprint(pengajuan_bp)
app.register_blueprint(wifi_bp, url_prefix="/attendance/wifi")
app.register_blueprint(register_device_bp)
app.register_blueprint(checkout_bp, url_prefix="/attendance")
app.register_blueprint(profile_bp)
app.register_blueprint(auth_bp, url_prefix="/auth")
app.register_blueprint(attendance_bp, url_prefix="/attendance")
app.register_blueprint(persetujuan_cuti_bp, url_prefix="/admin/pengajuan")
app.register_blueprint(kelola_karyawan_bp)
app.register_blueprint(profil_admin_bp)
app.register_blueprint(dashboard_bp, url_prefix="/admin")

db.init_app(app)
migrate = Migrate(app, db)
jwt = JWTManager(app)

ENFORCE_DEVICE = False  # set True untuk kunci ke device


# --------------------------------------------------
# Devices
# --------------------------------------------------
@app.post("/devices")
@jwt_required()
def register_device():
    user_id = int(get_jwt_identity())
    data = request.get_json() or {}
    label = data.get("label")

    if not label:
        return jsonify({"msg": "label required"}), 400

    # kalau tidak ada device_id, generate otomatis
    device_id = data.get("device_id") or f"dev-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"

    d = Device(user_id=user_id, device_id=device_id, label=label)
    db.session.add(d)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"msg": "Device already registered"}), 400
    
    return jsonify({
        "id": d.id,
        "device_id": d.device_id,
        "label": d.label
    }), 201

# --------------------------------------------------
# Locations
# --------------------------------------------------
@app.post("/locations")
@jwt_required()
@require_role("admin")
def create_location():
    data = request.get_json() or {}
    loc = Location(
        name=data.get("name"),
        lat=data.get("lat"),
        lon=data.get("lon"),
        radius_m=data.get("radius_m", 150),
        wifi_bssid=(data.get("wifi_bssid") or "").lower() or None,
    )
    if not all([loc.name, loc.lat is not None, loc.lon is not None]):
        return jsonify({"msg": "Missing fields"}), 400
    db.session.add(loc)
    db.session.commit()
    return jsonify({"id": loc.id}), 201

@app.get("/locations")
@jwt_required()
def list_locations():
    locs = Location.query.all()
    return jsonify([
        {
            "id": l.id, "name": l.name,
            "lat": l.lat, "lon": l.lon,
            "radius_m": l.radius_m,
            "wifi_bssid": l.wifi_bssid
        } for l in locs
    ])


@app.get("/attendance/admin")
@jwt_required()
@require_role("admin")
def admin_attendance():
    user_id = request.args.get("user_id", type=int)
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")
    mode = request.args.get("mode")  # wifi/manual

    records = []
    if not mode or mode == "wifi":
        q = AttendanceWifi.query
        if user_id:
            q = q.filter_by(user_id=user_id)
        if date_from:
            q = q.filter(AttendanceWifi.date >= datetime.strptime(date_from, "%Y-%m-%d").date())
        if date_to:
            q = q.filter(AttendanceWifi.date <= datetime.strptime(date_to, "%Y-%m-%d").date())
        for it in q.all():
            records.append({
                "id": it.id, "user": it.user.username,
                "date": it.date.isoformat(),
                "checkin_at": it.checkin_at.isoformat() if it.checkin_at else None,
                "checkout_at": it.checkout_at.isoformat() if it.checkout_at else None,
                "mode": "wifi", "location": it.location.name if it.location else None,
                "reason": None
            })
    if not mode or mode == "manual":
        q = AttendanceManual.query
        if user_id:
            q = q.filter_by(user_id=user_id)
        if date_from:
            q = q.filter(AttendanceManual.date >= datetime.strptime(date_from, "%Y-%m-%d").date())
        if date_to:
            q = q.filter(AttendanceManual.date <= datetime.strptime(date_to, "%Y-%m-%d").date())
        for it in q.all():
            records.append({
                "id": it.id, "user": it.user.username,
                "date": it.date.isoformat(),
                "checkin_at": it.checkin_at.isoformat() if it.checkin_at else None,
                "checkout_at": it.checkout_at.isoformat() if it.checkout_at else None,
                "mode": "manual", "location": None,
                "reason": it.reason
            })

    records = sorted(records, key=lambda x: x["date"], reverse=True)
    return jsonify(records)

# --------------------------------------------------
# Leave
# --------------------------------------------------
@app.post("/leave/apply")
@jwt_required()
def apply_leave():
    data = request.get_json() or {}
    user_id = int(get_jwt_identity())
    try:
        sd = datetime.strptime(data.get("start_date"), "%Y-%m-%d").date()
        ed = datetime.strptime(data.get("end_date"), "%Y-%m-%d").date()
    except Exception:
        return jsonify({"msg": "Invalid start_date/end_date"}), 400
    if ed < sd:
        return jsonify({"msg": "end_date must be >= start_date"}), 400
    lr = LeaveRequest(user_id=user_id, start_date=sd, end_date=ed, reason=data.get("reason") or "", status="pending")
    db.session.add(lr)
    db.session.commit()
    return jsonify({"id": lr.id, "status": lr.status}), 201

@app.get("/leave/requests")
@jwt_required()
def my_leaves():
    user_id = int(get_jwt_identity())
    status = request.args.get("status")
    q = LeaveRequest.query.filter_by(user_id=user_id)
    if status:
        q = q.filter(LeaveRequest.status == status)
    items = q.order_by(LeaveRequest.created_at.desc()).all()
    return jsonify([
        {"id": it.id, "start_date": it.start_date.isoformat(),
         "end_date": it.end_date.isoformat(), "reason": it.reason, "status": it.status}
        for it in items
    ])

@app.get("/leave/admin")
@jwt_required()
@require_role("admin")
def admin_leaves():
    status = request.args.get("status")
    user_id = request.args.get("user_id", type=int)
    q = LeaveRequest.query
    if status:
        q = q.filter(LeaveRequest.status == status)
    if user_id:
        q = q.filter(LeaveRequest.user_id == user_id)
    items = q.order_by(LeaveRequest.created_at.desc()).all()
    return jsonify([
        {"id": it.id, "user": it.user.username,
         "start_date": it.start_date.isoformat(),
         "end_date": it.end_date.isoformat(), "reason": it.reason, "status": it.status}
        for it in items
    ])

# --------------------------------------------------
# Calendar
# --------------------------------------------------
@app.post("/calendar/events")
@jwt_required()
@require_role("admin")
def create_event():
    data = request.get_json() or {}
    try:
        sd = datetime.strptime(data.get("start_date"), "%Y-%m-%d").date()
        ed = datetime.strptime(data.get("end_date"), "%Y-%m-%d").date()
    except Exception:
        return jsonify({"msg": "Invalid dates"}), 400
    ev = CalendarEvent(title=data.get("title"), start_date=sd, end_date=ed, type=data.get("type", "holiday"))
    db.session.add(ev)
    db.session.commit()
    return jsonify({"id": ev.id}), 201

@app.get("/calendar/events")
@jwt_required()
def list_events():
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")
    q = CalendarEvent.query
    if date_from:
        q = q.filter(CalendarEvent.end_date >= datetime.strptime(date_from, "%Y-%m-%d").date())
    if date_to:
        q = q.filter(CalendarEvent.start_date <= datetime.strptime(date_to, "%Y-%m-%d").date())
    items = q.order_by(CalendarEvent.start_date.asc()).all()
    return jsonify([
        {"id": it.id, "title": it.title,
         "start_date": it.start_date.isoformat(),
         "end_date": it.end_date.isoformat(), "type": it.type}
        for it in items
    ])

# --------------------------------------------------
# Help Tickets
# --------------------------------------------------
@app.post("/help/tickets")
@jwt_required()
def create_ticket():
    user_id = int(get_jwt_identity())
    data = request.get_json() or {}
    if not data.get("subject") or not data.get("message"):
        return jsonify({"msg": "subject and message required"}), 400
    t = HelpTicket(user_id=user_id, subject=data["subject"], message=data["message"])
    db.session.add(t)
    db.session.commit()
    return jsonify({"id": t.id}), 201

@app.get("/help/tickets")
@jwt_required()
def my_tickets():
    user_id = int(get_jwt_identity())
    items = HelpTicket.query.filter_by(user_id=user_id).order_by(HelpTicket.created_at.desc()).all()
    return jsonify([
        {"id": it.id, "subject": it.subject, "message": it.message,
         "status": it.status, "created_at": it.created_at.isoformat()}
        for it in items
    ])

@app.get("/help/admin")
@jwt_required()
@require_role("admin")
def admin_tickets():
    status = request.args.get("status")
    q = HelpTicket.query
    if status:
        q = q.filter(HelpTicket.status == status)
    items = q.order_by(HelpTicket.created_at.desc()).all()
    return jsonify([
        {"id": it.id, "user": it.user.username,
         "subject": it.subject, "status": it.status,
         "created_at": it.created_at.isoformat()}
        for it in items
    ])

# --------------------------------------------------
# Misc
# --------------------------------------------------
@app.get("/")
def index():
    return jsonify({"service": "Attendance API", "version": 2})

@app.cli.command("seed")
def seed():
    """flask seed: buat admin, employee, lokasi"""
    if not User.query.filter_by(email="admin@example.com").first():
        admin = User(username="Admin", email="admin@example.com", role="admin")
        admin.set_password("admin123")
        db.session.add(admin)
    if not User.query.filter_by(email="employee@example.com").first():
        emp = User(username="Employee", email="employee@example.com", role="employee")
        emp.set_password("password")
        db.session.add(emp)
    if not Location.query.filter_by(name="HQ").first():
        hq = Location(
            name="HQ", lat=-6.200000, lon=106.816666,
            radius_m=250, wifi_bssid="aa:bb:cc:dd:ee:ff"
        )
        db.session.add(hq)
    db.session.commit()
    print("Seeded: admin@example.com / admin123 ; employee@example.com / password ; Location HQ")

@app.route("/check_token", methods=["GET"])
@jwt_required()
def check_token():
    return jsonify({"user": get_jwt_identity()}), 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
