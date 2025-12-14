from math import radians, cos, sin, asin, sqrt
from flask import Flask, request, jsonify
from Backend.database.models import User
from flask_jwt_extended import (
    JWTManager, create_access_token, jwt_required, get_jwt_identity
)
from datetime import datetime


import random

def haversine_km(lat1, lon1, lat2, lon2):
    # convert decimal degrees to radians
    lon1, lat1, lon2, lat2 = map(radians, [lon1, lat1, lon2, lat2])
    dlon = lon2 - lon1
    dlat = lat2 - lat1
    a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
    c = 2 * asin(sqrt(a))
    km = 6371 * c
    return km


def require_role(*roles):
    def decorator(fn):
        from functools import wraps
        @wraps(fn)
        def wrapper(*args, **kwargs):
            identity = get_jwt_identity()
            if not identity:
                return jsonify({"msg": "Unauthorized"}), 401
            user = User.query.get(identity)
            if not user or user.role not in roles:
                return jsonify({"msg": "Forbidden"}), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator

def generate_unique_nip():
    while True:
        now = datetime.now().strftime("%Y%m%d%H%M%S")
        rand = str(random.randint(1000, 9999))
        nip = now + rand
        if not User.query.filter_by(nip=nip).first():
            return nip