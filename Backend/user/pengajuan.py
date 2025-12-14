from __future__ import annotations
from datetime import datetime
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from sqlalchemy import Enum

from Backend.database.models import db, Submission, User
from Backend.utils import require_role

pengajuan_bp = Blueprint("pengajuan", __name__)

# --------------------------------------------------
# Buat pengajuan izin
# --------------------------------------------------
@pengajuan_bp.post("/pengajuan")
@jwt_required()
def create_pengajuan():
    user_id = int(get_jwt_identity())
    data = request.form.to_dict()
    file = request.files.get("photo")

    permission_type = data.get("permission_type")  # izin/sakit
    reason = data.get("reason")
    start_date = data.get("start_date")
    end_date = data.get("end_date")

    if not all([permission_type, start_date, end_date]):
        return jsonify({"msg": "permission_type, start_date, end_date required"}), 400

    try:
        sd = datetime.strptime(start_date, "%Y-%m-%d").date()
        ed = datetime.strptime(end_date, "%Y-%m-%d").date()
    except Exception:
        return jsonify({"msg": "Invalid date format (YYYY-MM-DD)"}), 400

    if ed < sd:
        return jsonify({"msg": "end_date must be >= start_date"}), 400

    photo_data = file.read() if file else None

    pengajuan = Submission(
        user_id=user_id,
        permission_type=permission_type,
        reason=reason,
        start_date=sd,
        end_date=ed,
        photo=photo_data,
        status="pending"
    )
    db.session.add(pengajuan)
    db.session.commit()

    return jsonify({"id": pengajuan.id, "status": pengajuan.status}), 201


# --------------------------------------------------
# Lihat daftar pengajuan user
# --------------------------------------------------
@pengajuan_bp.get("/pengajuan")
@jwt_required()
def list_pengajuan():
    user_id = int(get_jwt_identity())
    items = Submission.query.filter_by(user_id=user_id).order_by(Submission.created_at.desc()).all()
    return jsonify([
        {
            "id": it.id,
            "permission_type": it.permission_type,
            "reason": it.reason,
            "start_date": it.start_date.isoformat(),
            "end_date": it.end_date.isoformat(),
            "status": it.status,
            "created_at": it.created_at.isoformat()
        }
        for it in items
    ])


# --------------------------------------------------
# Admin: lihat semua pengajuan
# --------------------------------------------------
@pengajuan_bp.get("/pengajuan/admin")
@jwt_required()
@require_role("admin")
def admin_pengajuan():
    status = request.args.get("status")
    user_id = request.args.get("user_id", type=int)

    q = Submission.query
    if status:
        q = q.filter(Submission.status == status)
    if user_id:
        q = q.filter(Submission.user_id == user_id)

    items = q.order_by(Submission.created_at.desc()).all()
    return jsonify([
        {
            "id": it.id,
            "user": it.user.username,
            "permission_type": it.permission_type,
            "reason": it.reason,
            "start_date": it.start_date.isoformat(),
            "end_date": it.end_date.isoformat(),
            "status": it.status,
            "created_at": it.created_at.isoformat()
        }
        for it in items
    ])


# --------------------------------------------------
# Admin: approve/reject pengajuan
# --------------------------------------------------
@pengajuan_bp.post("/pengajuan/<int:pengajuan_id>/action")
@jwt_required()
@require_role("admin")
def action_pengajuan(pengajuan_id):
    data = request.get_json() or {}
    action = data.get("action")  # approved / rejected

    pengajuan = Submission.query.get_or_404(pengajuan_id)
    if action not in ["approved", "rejected"]:
        return jsonify({"msg": "Invalid action"}), 400

    pengajuan.status = action
    db.session.commit()
    return jsonify({"id": pengajuan.id, "status": pengajuan.status})
