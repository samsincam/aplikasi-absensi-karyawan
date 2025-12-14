from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime
import uuid

from Backend.database.models import db, Device

register_device_bp = Blueprint("register_device", __name__)

@register_device_bp.post("/devices")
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

@register_device_bp.get("/devices")
@jwt_required()
def list_devices():
    user_id = int(get_jwt_identity())
    devices = Device.query.filter_by(user_id=user_id).all()
    return jsonify([
        {
            "id": d.id,
            "device_id": d.device_id,
            "label": d.label
        } for d in devices
    ])

@register_device_bp.put("/devices/<int:device_id>")
@jwt_required()
def update_device(device_id):
    data = request.get_json() or {}
    is_active = data.get("is_active")
    d = Device.query.filter_by(id=device_id, user_id=get_jwt_identity()).first_or_404()
    d.is_active = is_active
    db.session.commit()
    return jsonify({"msg": "updated", "is_active": d.is_active})