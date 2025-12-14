# admin/persetujuanCuti.py

from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from datetime import datetime
from typing import List
from Backend.database.models import db, Submission, User
from Backend.utils import require_role
import base64

persetujuan_cuti_bp = Blueprint("persetujuan_cuti", __name__)

def format_date_short(d: datetime.date) -> str:
    """Format tanggal singkat, contoh: jan 18."""
    return d.strftime("%b %d").lower()

def format_duration(sd, ed) -> str:
    if not sd or not ed:
        return "-"
    return f"{format_date_short(sd)} - {format_date_short(ed)}"

def days_text(sd, ed) -> str:
    if not sd or not ed:
        return "-"
    days = (ed - sd).days + 1
    return f"{days} hari"

def safe_avatar(avatar):
    """Pastikan avatar bisa dijadikan string JSON (bukan bytes)."""
    if isinstance(avatar, bytes):
        try:
            # ubah ke string base64
            avatar = "data:image/jpeg;base64," + base64.b64encode(avatar).decode("utf-8")
        except Exception:
            avatar = "/static/default-avatar.png"
    elif not avatar:
        avatar = "/static/default-avatar.png"
    return avatar

def build_submission_payload(s: Submission) -> dict:
    """Payload JSON untuk admin dashboard."""
    user = s.user
    name = getattr(user, "full_name", getattr(user, "username", "Unknown"))
    employee_id = getattr(user, "nip", getattr(user, "username", ""))
    avatar = safe_avatar(getattr(user, "photo_url", None) or getattr(user, "photo", None))

    leave_type_map = {
        "sakit": "izin sakit",
        "izin": "izin",
    }
    leave_type = leave_type_map.get(s.permission_type, s.permission_type or "izin")

    return {
        "id": s.id,
        "name": name,
        "employeeId": employee_id,
        "avatar": avatar,
        "leaveType": leave_type,
        "duration": format_duration(s.start_date, s.end_date),
        "days": days_text(s.start_date, s.end_date),
        "reason": (s.reason or "")[:120],
        "status": s.status,
    }

# -----------------------
# GET /admin/pengajuan
# -----------------------
@persetujuan_cuti_bp.route("/", methods=["GET"])
@jwt_required()
@require_role("admin")
def list_pengajuan_admin():
    tanggal = request.args.get("tanggal")
    status = request.args.get("status")
    search = request.args.get("search")

    q = Submission.query.join(User)

    if tanggal:
        try:
            tdate = datetime.strptime(tanggal, "%Y-%m-%d").date()
            q = q.filter(Submission.start_date <= tdate, Submission.end_date >= tdate)
        except Exception:
            return jsonify({"msg": "Format tanggal salah, gunakan YYYY-MM-DD"}), 400

    if status:
        q = q.filter(Submission.status == status)

    if search:
        like = f"%{search}%"
        q = q.filter((User.full_name.ilike(like)) | (User.nip.ilike(like)))

    q = q.order_by(Submission.created_at.desc())
    items = q.all()

    payload = [build_submission_payload(s) for s in items]
    return jsonify(payload), 200

# -----------------------
# POST /admin/pengajuan/<id>/approve
# -----------------------
@persetujuan_cuti_bp.route("/<int:submission_id>/approve", methods=["POST"])
@jwt_required()
@require_role("admin")
def approve_submission_admin(submission_id: int):
    s = Submission.query.get(submission_id)
    if not s:
        return jsonify({"msg": "Submission tidak ditemukan"}), 404
    if s.status == "approved":
        return jsonify({"msg": "Sudah disetujui"}), 400
    s.status = "approved"
    db.session.commit()
    return jsonify({"msg": "approved", "id": s.id, "status": s.status}), 200

# -----------------------
# POST /admin/pengajuan/<id>/reject
# -----------------------
@persetujuan_cuti_bp.route("/<int:submission_id>/reject", methods=["POST"])
@jwt_required()
@require_role("admin")
def reject_submission_admin(submission_id: int):
    s = Submission.query.get(submission_id)
    if not s:
        return jsonify({"msg": "Submission tidak ditemukan"}), 404
    if s.status == "rejected":
        return jsonify({"msg": "Sudah ditolak"}), 400
    data = request.get_json(silent=True) or {}
    note = data.get("reason")
    s.status = "rejected"
    if note:
        s.reason = (s.reason or "") + f"\n[catatan_penolakan] {note}"
    db.session.commit()
    return jsonify({"msg": "rejected", "id": s.id, "status": s.status}), 200

# -----------------------
# POST /admin/pengajuan/approve_bulk
# -----------------------
@persetujuan_cuti_bp.route("/approve_bulk", methods=["POST"])
@jwt_required()
@require_role("admin")
def approve_bulk_admin():
    data = request.get_json() or {}
    ids: List[int] = data.get("ids", [])
    if not ids:
        return jsonify({"msg": "Daftar ID kosong"}), 400

    submissions = Submission.query.filter(Submission.id.in_(ids)).all()
    for s in submissions:
        s.status = "approved"
    db.session.commit()

    return jsonify({"msg": "approved_bulk", "approved_ids": [s.id for s in submissions]}), 200

# -----------------------
# POST /admin/pengajuan/reject_bulk
# -----------------------
@persetujuan_cuti_bp.route("/reject_bulk", methods=["POST"])
@jwt_required()
@require_role("admin")
def reject_bulk_admin():
    data = request.get_json() or {}
    ids: List[int] = data.get("ids", [])
    if not ids:
        return jsonify({"msg": "Daftar ID kosong"}), 400

    submissions = Submission.query.filter(Submission.id.in_(ids)).all()
    for s in submissions:
        s.status = "rejected"
    db.session.commit()

    return jsonify({"msg": "rejected_bulk", "rejected_ids": [s.id for s in submissions]}), 200
