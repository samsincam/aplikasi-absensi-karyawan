from flask import Blueprint, request, jsonify
from Backend.database.models import db, User
from datetime import datetime
from Backend.user.login import login_user

auth_bp = Blueprint("auth", __name__)

# -------------------------------
# POST /auth/register
# -------------------------------
@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json() if request.is_json else request.form.to_dict()

    full_name = data.get("full_name")
    username = data.get("username")
    email = data.get("email")
    password = data.get("password")
    no_tlp = data.get("no_tlp")
    role = data.get("role", "karyawan")  # default karyawan

    # Validasi minimal
    if not all([full_name, username, email, password, no_tlp]):
        return jsonify({
            "msg": "Missing fields",
            "error": True
        }), 400

    # Cek duplikat
    if User.query.filter_by(email=email).first():
        return jsonify({
            "msg": "Email already registered",
            "error": True
        }), 400

    if User.query.filter_by(no_tlp=no_tlp).first():
        return jsonify({
            "msg": "Phone number already registered",
            "error": True
        }), 400

    # Generate NIP unik
    from Backend.utils import generate_unique_nip
    nip = generate_unique_nip()

    # Pastikan NIP berhasil di-generate
    if not nip:
        return jsonify({
            "msg": "Failed to generate NIP",
            "error": True
        }), 500

    # Buat user baru
    u = User(
        full_name=full_name,
        username=username,
        email=email,
        no_tlp=no_tlp,
        nip=nip,
        role=role,
        join_date=datetime.utcnow()
    )
    u.set_password(password)

    db.session.add(u)
    db.session.commit()

    # Response dengan notif NIP
    return jsonify({
        "msg": f"Registrasi berhasil! NIP Anda adalah {u.nip}",
        "error": False,
        "user": {
            "nip": u.nip,
            "full_name": u.full_name,
            "username": u.username,
            "email": u.email,
            "no_tlp": u.no_tlp,
            "role": u.role,
            "join_date": u.join_date.isoformat()
        }
    }), 201

# -------------------------------
# POST /auth/login
# -------------------------------
@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json() if request.is_json else request.form.to_dict()
        
    email = data.get("email")
    nip = data.get("nip")
    password = data.get("password")

    result, error = login_user(email, nip, password)
    if error:
        return jsonify({"msg": error}), 401

    # result sudah berisi token + user_data dari login_user
    return jsonify(result), 200