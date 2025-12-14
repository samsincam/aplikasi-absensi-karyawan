from __future__ import annotations
from datetime import datetime, date
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import Enum
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy.dialects.mysql import LONGBLOB

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    nip = db.Column(db.String(20), unique=True, nullable=False)
    username = db.Column(db.String(80), nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    no_tlp = db.Column(db.String(15), unique=True, nullable=False)
    password_hash = db.Column(db.String(255))
    join_date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    role = db.Column(db.String(50), default="karyawan", nullable=False)
    photo = db.Column(LONGBLOB)
    photo_mime = db.Column(db.String(50))

    devices = db.relationship(
        "Device",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True
    )
    attendance_manuals = db.relationship(
        "AttendanceManual",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True
    )
    attendances_wifi = db.relationship(
        "AttendanceWifi",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True
    )
    submissions = db.relationship(
        "Submission",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True
    )
    leave_requests = db.relationship(
        "LeaveRequest",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True
    )
    help_tickets = db.relationship(
        "HelpTicket",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Device(db.Model):
    __tablename__ = "devices"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    device_id = db.Column(db.String(128), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    label = db.Column(db.String(128))

    user = db.relationship("User", back_populates="devices")
    __table_args__ = (db.UniqueConstraint("user_id", "device_id", name="uq_user_device"),)


class Location(db.Model):
    __tablename__ = "locations"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(120), nullable=False)
    lat = db.Column(db.Float, nullable=False)
    lon = db.Column(db.Float, nullable=False)
    radius_m = db.Column(db.Integer, default=100)
    wifi_bssid = db.Column(db.String(64))


class AttendanceManual(db.Model):
    __tablename__ = "attendance_manual"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    date = db.Column(db.Date, nullable=False)
    checkin_at = db.Column(db.DateTime)
    checkout_at = db.Column(db.DateTime)
    reason = db.Column(db.String(255))
    photo = db.Column(LONGBLOB)
    photo_mime = db.Column(db.String(50))
    lokasi_metode = db.Column(db.String(100))

    user = db.relationship("User", back_populates="attendance_manuals")


class AttendanceWifi(db.Model):
    __tablename__ = "attendance_wifi"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    date = db.Column(db.Date, nullable=False)
    checkin_at = db.Column(db.DateTime)
    checkout_at = db.Column(db.DateTime)
    location_id = db.Column(db.Integer, db.ForeignKey("locations.id"))
    lat = db.Column(db.Float)
    lon = db.Column(db.Float)
    lokasi_metode = db.Column(db.String(100))

    user = db.relationship("User", back_populates="attendances_wifi")
    location = db.relationship("Location")


class Submission(db.Model):
    __tablename__ = "pengajuan"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    permission_type = db.Column(Enum("izin", "sakit", name="permission_types"), nullable=False)
    reason = db.Column(db.String(255))
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    photo = db.Column(LONGBLOB)
    status = db.Column(db.String(20), default="pending")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User", back_populates="submissions")


class LeaveRequest(db.Model):
    __tablename__ = "leave_requests"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    reason = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(20), default="pending")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User", back_populates="leave_requests")


class CalendarEvent(db.Model):
    __tablename__ = "calendar_events"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    date = db.Column(db.Date, nullable=False)
    time = db.Column(db.Time, nullable=False)


class HelpTicket(db.Model):
    __tablename__ = "help_tickets"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    subject = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default="open")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User", back_populates="help_tickets")
