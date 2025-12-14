from flask import Blueprint, request, jsonify, send_file, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from Backend.database.models import db, User, Device
import uuid
import io
import os

# Tambahan library untuk ID Card
from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

profile_bp = Blueprint("profile", __name__)


# -------------------------------
# GET /me → ambil profil user
# -------------------------------
@profile_bp.route("/me", methods=["GET"])
@jwt_required()
def get_profile():
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)

    if not user:
        return jsonify({"msg": "User not found"}), 404

    return jsonify({
        "id": user.id,
        "full_name": user.full_name,
        "username": user.username,
        "nip": user.nip,
        "email": user.email,
        "no_tlp": user.no_tlp,
        "join_date": user.join_date.strftime("%Y-%m-%d"),
        "role": user.role
    })


# -------------------------------
# PUT /profile → update data user
# -------------------------------
@profile_bp.route("/profile", methods=["PUT"])
@jwt_required()
def update_profile():
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)

    if not user:
        return jsonify({"msg": "User not found"}), 404

    data = request.get_json() or {}

    user.full_name = data.get("full_name", user.full_name)
    user.username = data.get("username", user.username)
    user.email = data.get("email", user.email)
    user.no_tlp = data.get("no_tlp", user.no_tlp)

    if "role" in data:
        user.role = data["role"]

    db.session.commit()
    return jsonify({"msg": "Profile updated"})


# -------------------------------
# GET /devices → ambil perangkat user
# -------------------------------
@profile_bp.route("/devices", methods=["GET"])
@jwt_required()
def get_devices():
    user_id = int(get_jwt_identity())
    devices = Device.query.filter_by(user_id=user_id).all()

    return jsonify([
        {
            "id": d.id,
            "device_id": d.device_id,
            "label": d.label,
            "is_active": d.is_active,
            "status": "perangkat aktif" if d.is_active else "perangkat nonaktif"
        }
        for d in devices
    ])


# -------------------------------
# POST /devices → tambah perangkat baru
# -------------------------------
@profile_bp.route("/devices", methods=["POST"])
@jwt_required()
def add_device():
    user_id = int(get_jwt_identity())
    data = request.get_json() or {}

    label = data.get("label")
    if not label:
        return jsonify({"msg": "label required"}), 400

    device_id = str(uuid.uuid4())

    new_device = Device(
        user_id=user_id,
        device_id=device_id,
        label=label,
        is_active=True
    )
    db.session.add(new_device)
    db.session.commit()

    return jsonify({
        "id": new_device.id,
        "device_id": new_device.device_id,
        "label": new_device.label
    })


# -------------------------------
# POST /profile/photo → upload foto profil
# -------------------------------
@profile_bp.route("/profile/photo", methods=["POST"])
@jwt_required()
def upload_profile_photo():
    MAX_SIZE = 16 * 1024 * 1024  # 16 MB

    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)
    
    if not user:
        return jsonify({"msg": "User not found"}), 404

    if "photo" not in request.files:
        return jsonify({"msg": "No file uploaded"}), 400

    file = request.files["photo"]
    mime_type = file.mimetype

    binary_data = file.read()
    file_size = len(binary_data)

    if file_size > MAX_SIZE:
        return jsonify({
            "msg": f"File too large. Max size is 16MB"
        }), 400

    user.photo = binary_data
    user.photo_mime = mime_type
    db.session.commit()

    return jsonify({
        "msg": "Photo uploaded successfully",
        "mime": mime_type,
        "size": file_size
    }), 200


# -------------------------------
# GET /profile/photo → ambil foto profil
# -------------------------------
@profile_bp.route("/profile/photo", methods=["GET"])
@jwt_required()
def get_profile_photo():
    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)

    if not user or not user.photo:
        return jsonify({"msg": "No photo found"}), 404

    return send_file(
        io.BytesIO(user.photo),
        mimetype=user.photo_mime
    )


# =======================================================
# ===============   GENERATE ID CARD PDF   ==============
# =======================================================
# GET /profile/idcard → download ID Card PDF
# -------------------------------------------------------
@profile_bp.route("/profile/idcard", methods=["GET"])
@jwt_required()
def download_id_card():

    user_id = int(get_jwt_identity())
    user = User.query.get(user_id)

    if not user:
        return jsonify({"msg": "User not found"}), 404

    if not user.photo:
        return jsonify({"msg": "User has no profile photo"}), 400

    try:
        # --- LOAD TEMPLATE ---
        template_path = os.path.join(
            current_app.root_path, "assets", "id_card_template.png"
        )
        
        template = Image.open(template_path).convert("RGBA")
        W, H = template.size

        # --- LOAD FOTO USER ---
        avatar = Image.open(io.BytesIO(user.photo)).convert("RGBA")
        avatar = avatar.resize((650, 650))

        # --- MASK BULAT ---
        mask = Image.new("L", avatar.size, 0)
        mask_draw = ImageDraw.Draw(mask)
        mask_draw.ellipse((0, 0, avatar.size[0], avatar.size[1]), fill=255)

        avatar_x = (W // 2) - (avatar.width // 2)
        avatar_y = 480
        template.paste(avatar, (avatar_x, avatar_y), mask)

        # --- TEXT ---
        draw = ImageDraw.Draw(template)

        try:
            font_name = ImageFont.truetype("DejaVuSans-Bold.ttf", 90)
            font_nip = ImageFont.truetype("DejaVuSans.ttf", 70)
        except:
            font_name = ImageFont.load_default()
            font_nip = ImageFont.load_default()

        def center_text(text, y, font):
            w = draw.textlength(text, font=font)
            x = (W - w) // 2
            draw.text((x, y), text, fill="black", font=font)

        center_text(user.full_name, avatar_y + 700, font_name)
        center_text(f"NIP: {user.nip}", avatar_y + 1240, font_nip)

        # --- CONVERT TO PDF ---
        buffer = io.BytesIO()
        pdf = canvas.Canvas(buffer, pagesize=(W, H))
        pdf.drawImage(ImageReader(template), 0, 0, width=W, height=H)
        pdf.save()
        buffer.seek(0)

        return send_file(
            buffer,
            as_attachment=True,
            download_name=f"{user.full_name}_IDCARD.pdf",
            mimetype="application/pdf"
        )

    except Exception as e:
        print("ERROR ID CARD:", e)
        return jsonify({"msg": "Error generating ID Card", "error": str(e)}), 500