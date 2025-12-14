from flask_jwt_extended import create_access_token
from Backend.database.models import User

def login_user(email: str, nip: str, password: str):
    user = User.query.filter_by(email=email).first()

    if not user:
        return None, "User tidak ditemukan"

    if user.nip != nip:
        return None, "NIP salah"

    if not user.check_password(password):
        return None, "Password salah"

    # tambahkan role di claims JWT
    token = create_access_token(
        identity=str(user.id),
        additional_claims={
            "nip": user.nip,
            "role": user.role
        }
    )

    user_data = {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "nip": user.nip,
        "full_name": user.full_name,
        "role": user.role,
    }

    return {
        "access_token": token,
        "user": user_data,
        "redirect_to": "/admin" if user.role in ["admin", "hrd"] else "/karyawan"
    }, None
