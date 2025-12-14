from flask import Blueprint, jsonify, request
from werkzeug.security import generate_password_hash
from Backend.database.models import db, User
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime
from Backend.utils import generate_unique_nip
import base64

# ✅ Prefix route agar frontend bisa akses: /admin/kelola-karyawan/...
kelola_karyawan_bp = Blueprint(
    "kelola_karyawan",
    __name__,
    url_prefix="/admin/kelola-karyawan"
)

# ==========================================================
# ✅ GET semua karyawan
# ==========================================================
@kelola_karyawan_bp.route("/employees", methods=["GET"])
@jwt_required()
def get_all_employees():
    try:
        employees = User.query.filter(User.role != "Admin").all()
        data = []
        for emp in employees:
            # ✅ Generate avatar URL dari photo jika ada, atau gunakan placeholder
            avatar_url = None
            if emp.photo and emp.photo_mime:
                # Convert blob to base64 for frontend
                photo_base64 = base64.b64encode(emp.photo).decode('utf-8')
                avatar_url = f"data:{emp.photo_mime};base64,{photo_base64}"
            else:
                # Fallback ke placeholder dengan inisial nama
                initial = emp.full_name[0].upper() if emp.full_name else "U"
                avatar_url = f"https://via.placeholder.com/40x40/4CAF50/FFFFFF?text={initial}"
            
            data.append({
                "id": emp.id,
                "nip": emp.nip,
                "username": emp.username,
                "name": emp.full_name,
                "email": emp.email,
                "no_tlp": emp.no_tlp,
                "joinDate": emp.join_date.strftime("%b %d, %Y") if emp.join_date else None,
                "status": "aktif" if emp.role != "nonaktif" else "menunggu",
                "photo": avatar_url,
                "avatar": avatar_url  # ✅ Tambahkan field avatar untuk kompatibilitas
            })
        return jsonify(data), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==========================================================
# ✅ POST tambah karyawan dengan upload foto
# ==========================================================
@kelola_karyawan_bp.route("/employees", methods=["POST"])
@jwt_required()
def add_employee():
    try:
        # Check if request is multipart/form-data for file upload
        if request.content_type and 'multipart/form-data' in request.content_type:
            username = request.form.get("username")
            full_name = request.form.get("full_name")
            email = request.form.get("email")
            no_tlp = request.form.get("no_tlp")
            password = request.form.get("password")
            photo = request.files.get("photo")
        else:
            # Fallback to JSON data
            data = request.get_json()
            if not data:
                return jsonify({"error": "Data tidak boleh kosong"}), 400
            username = data.get("username")
            full_name = data.get("full_name")
            email = data.get("email")
            no_tlp = data.get("no_tlp")
            password = data.get("password")
            photo = None
        
        # Validasi field wajib
        required_fields = ["username", "full_name", "email", "no_tlp", "password"]
        if not all([username, full_name, email, no_tlp, password]):
            return jsonify({"error": "Data belum lengkap"}), 400
        
        nip = generate_unique_nip()
        
        new_user = User(
            nip=nip,
            username=username,
            full_name=full_name,
            email=email,
            no_tlp=no_tlp,
            password_hash=generate_password_hash(password),
            join_date=datetime.utcnow(),
            role="karyawan"
        )
        
        # ✅ Handle photo upload jika ada
        if photo and photo.filename:
            photo_data = photo.read()
            if photo_data:
                new_user.photo = photo_data
                new_user.photo_mime = photo.content_type
        
        db.session.add(new_user)
        db.session.commit()
        
        return jsonify({"message": "Karyawan berhasil ditambahkan"}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500


# ==========================================================
# ✅ PUT edit karyawan dengan update foto
# ==========================================================
@kelola_karyawan_bp.route("/employees/<int:id>", methods=["PUT"])
@jwt_required()
def update_employee(id):
    try:
        user = User.query.get(id)
        if not user:
            return jsonify({"error": "Karyawan tidak ditemukan"}), 404
        
        # Check if request is multipart/form-data
        if request.content_type and 'multipart/form-data' in request.content_type:
            user.username = request.form.get("username", user.username)
            user.full_name = request.form.get("full_name", user.full_name)
            user.email = request.form.get("email", user.email)
            user.no_tlp = request.form.get("no_tlp", user.no_tlp)
            photo = request.files.get("photo")
            
            # ✅ Handle photo update
            if photo and photo.filename:
                photo_data = photo.read()
                if photo_data:
                    user.photo = photo_data
                    user.photo_mime = photo.content_type
        else:
            # Fallback to JSON data
            data = request.get_json()
            if not data:
                return jsonify({"error": "Data tidak boleh kosong"}), 400
            
            user.username = data.get("username", user.username)
            user.full_name = data.get("full_name", user.full_name)
            user.email = data.get("email", user.email)
            user.no_tlp = data.get("no_tlp", user.no_tlp)
        
        db.session.commit()
        return jsonify({"message": "Data karyawan berhasil diperbarui"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500


# ==========================================================
# ✅ GET avatar karyawan
# ==========================================================
@kelola_karyawan_bp.route("/employees/<int:id>/avatar", methods=["GET"])
@jwt_required()
def get_employee_avatar(id):
    try:
        user = User.query.get(id)
        if not user:
            return jsonify({"error": "Karyawan tidak ditemukan"}), 404
        
        if user.photo and user.photo_mime:
            return jsonify({
                "avatar": f"data:{user.photo_mime};base64,{base64.b64encode(user.photo).decode('utf-8')}"
            }), 200
        else:
            # Return placeholder
            initial = user.full_name[0].upper() if user.full_name else "U"
            return jsonify({
                "avatar": f"https://via.placeholder.com/40x40/4CAF50/FFFFFF?text={initial}"
            }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==========================================================
# ✅ DELETE karyawan
# ==========================================================
@kelola_karyawan_bp.route("/employees/<int:id>", methods=["DELETE"])
@jwt_required()
def delete_employee(id):
    user = User.query.get(id)
    if not user:
        return jsonify({"error": "Karyawan tidak ditemukan"}), 404
    
    try:
        db.session.delete(user)
        db.session.commit()
        return jsonify({"message": "Karyawan berhasil dihapus"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500


# ==========================================================
# ✅ PATCH ubah password karyawan
# ==========================================================
@kelola_karyawan_bp.route("/employees/<int:id>/password", methods=["PATCH"])
@jwt_required()
def change_password(id):
    data = request.get_json()
    new_password = data.get("new_password") if data else None

    if not new_password:
        return jsonify({"error": "Password baru harus diisi"}), 400

    user = User.query.get(id)
    if not user:
        return jsonify({"error": "Karyawan tidak ditemukan"}), 404

    try:
        user.password_hash = generate_password_hash(new_password)
        db.session.commit()
        return jsonify({"message": "Password berhasil diubah"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500