from flask import Blueprint, request, jsonify, send_file
from flask_jwt_extended import jwt_required, get_jwt_identity
from Backend.database.models import db, User, Device
from datetime import datetime
import io
import base64
import uuid

profil_admin_bp = Blueprint("profil_admin", __name__, url_prefix="/admin")

# -------------------------------
# GET /admin/me
# Ambil profil admin yang sedang login
# -------------------------------
@profil_admin_bp.route("/me", methods=["GET"])
@jwt_required()
def get_admin_profile():
    user_id = int(get_jwt_identity())
    admin = User.query.filter_by(id=user_id, role="admin").first()

    if not admin:
        return jsonify({"error": "Admin tidak ditemukan"}), 404

    # Encode foto ke base64 agar bisa langsung ditampilkan di frontend
    photo_base64 = None
    if admin.photo:
        photo_base64 = f"data:{admin.photo_mime};base64," + base64.b64encode(admin.photo).decode("utf-8")

    return jsonify({
        "id": admin.id,
        "full_name": admin.full_name,
        "nip": admin.nip,
        "email": admin.email,
        "no_tlp": admin.no_tlp,
        "username": admin.username,
        "join_date": admin.join_date.strftime("%Y-%m-%d") if admin.join_date else None,
        "role": admin.role,
        "photo": photo_base64,  # ✅ Tambahan untuk frontend
        "photo_url": f"/admin/profile/photo?t={uuid.uuid4()}" if admin.photo else None  # ✅ Cache busting
    }), 200


# -------------------------------
# PUT /admin/profile
# Update profil admin (tanpa foto)
# -------------------------------
@profil_admin_bp.route("/profile", methods=["PUT"])
@jwt_required()
def update_admin_profile():
    user_id = int(get_jwt_identity())
    admin = User.query.filter_by(id=user_id, role="admin").first()

    if not admin:
        return jsonify({"error": "Admin tidak ditemukan"}), 404

    data = request.get_json()
    if not data:
        return jsonify({"error": "Data kosong"}), 400

    try:
        admin.full_name = data.get("full_name", admin.full_name)
        admin.nip = data.get("employee_id", admin.nip)
        admin.email = data.get("email", admin.email)
        admin.no_tlp = data.get("no_tlp", admin.no_tlp)
        admin.username = data.get("username", admin.username)
        if data.get("join_date"):
            admin.join_date = datetime.strptime(data["join_date"], "%Y-%m-%d")

        db.session.commit()
        return jsonify({"message": "Profil admin berhasil diperbarui"}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": f"Gagal memperbarui profil: {str(e)}"}), 500


# -------------------------------
# POST /admin/profile/photo
# Upload atau update foto profil admin
# -------------------------------
@profil_admin_bp.route("/profile/photo", methods=["POST"])
@jwt_required()
def upload_admin_photo():
    user_id = int(get_jwt_identity())
    admin = User.query.filter_by(id=user_id, role="admin").first()

    if not admin:
        return jsonify({"error": "Admin tidak ditemukan"}), 404

    if "photo" not in request.files:
        return jsonify({"error": "File foto tidak ditemukan"}), 400

    file = request.files["photo"]
    if file.filename == "":
        return jsonify({"error": "Nama file kosong"}), 400

    # Validasi tipe file
    if not file.content_type.startswith('image/'):
        return jsonify({"error": "File harus berupa gambar"}), 400

    # Validasi ukuran file (max 2MB)
    file.seek(0, 2)  # Pindah ke akhir file
    file_size = file.tell()
    file.seek(0)  # Kembali ke awal file
    
    if file_size > 2 * 1024 * 1024:
        return jsonify({"error": "Ukuran file maksimal 2MB"}), 400

    try:
        admin.photo = file.read()
        admin.photo_mime = file.content_type
        db.session.commit()
        
        # Generate URL baru untuk menghindari cache
        photo_url = f"/admin/profile/photo?t={uuid.uuid4()}"
        
        return jsonify({
            "message": "Foto profil berhasil diunggah",
            "photo_url": photo_url
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": f"Gagal mengunggah foto: {str(e)}"}), 500


# -------------------------------
# GET /admin/profile/photo
# Ambil foto profil admin (binary file)
# -------------------------------
@profil_admin_bp.route("/profile/photo", methods=["GET"])
@jwt_required()
def get_admin_photo():
    user_id = int(get_jwt_identity())
    admin = User.query.filter_by(id=user_id, role="admin").first()

    if not admin or not admin.photo:
        return jsonify({"error": "Foto tidak ditemukan"}), 404

    return send_file(
        io.BytesIO(admin.photo),
        mimetype=admin.photo_mime,
        as_attachment=False
    )


# -------------------------------
# DELETE /admin/profile/photo
# Hapus foto profil admin
# -------------------------------
@profil_admin_bp.route("/profile/photo", methods=["DELETE"])
@jwt_required()
def delete_admin_photo():
    user_id = int(get_jwt_identity())
    admin = User.query.filter_by(id=user_id, role="admin").first()

    if not admin:
        return jsonify({"error": "Admin tidak ditemukan"}), 404

    try:
        admin.photo = None
        admin.photo_mime = None
        db.session.commit()
        return jsonify({"message": "Foto profil berhasil dihapus"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": f"Gagal menghapus foto: {str(e)}"}), 500


# -------------------------------
# GET /admin/devices
# Ambil daftar perangkat admin
# -------------------------------
@profil_admin_bp.route("/devices", methods=["GET"])
@jwt_required()
def get_all_devices():
    try:
        user_id = int(get_jwt_identity())
        user = User.query.get(user_id)
        if not user or user.role.lower() != "admin":
            return jsonify({"msg": "Unauthorized"}), 403

        devices = Device.query.all()
        result = []
        for d in devices:
            result.append({
                "id": d.id,
                "device_id": d.device_id,
                "label": d.label,
                "is_active": d.is_active
            })
        return jsonify(result), 200

    except Exception as e:
        return jsonify({"msg": "Error fetching devices", "error": str(e)}), 500