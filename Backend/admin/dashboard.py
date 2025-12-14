from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime, date, timedelta
from Backend.database.models import db, User, AttendanceWifi, AttendanceManual, Submission, CalendarEvent

dashboard_bp = Blueprint("dashboard_admin", __name__)

# ============================================================
# 🔹 Endpoint: Dashboard Statistik Utama
# ============================================================
@dashboard_bp.route("/dashboard-stats", methods=["GET"])
@jwt_required()
def dashboard_stats():
    try:
        user_id = int(get_jwt_identity())
        admin_user = User.query.get(user_id)

        # Pastikan hanya Admin yang bisa akses
        if not admin_user or admin_user.role != "admin":
            return jsonify({"msg": "Unauthorized"}), 403

        today = date.today()

        # ✅ Total karyawan (pastikan sesuai dengan role di database)
        total_karyawan = User.query.filter_by(role="karyawan").count()

        # ✅ Total hadir hari ini (gabungan manual + wifi)
        hadir_wifi = AttendanceWifi.query.filter(AttendanceWifi.date == today).count()
        hadir_manual = AttendanceManual.query.filter(AttendanceManual.date == today).count()
        hadir_hari_ini = hadir_wifi + hadir_manual

        # ✅ Pengajuan menunggu (status = pending)
        pengajuan_menunggu = Submission.query.filter_by(status="pending").count()

        # ✅ Hitung jam kerja rata-rata
        all_attendance = AttendanceWifi.query.all() + AttendanceManual.query.all()
        total_jam = 0
        total_record = 0

        for a in all_attendance:
            if a.checkin_at and a.checkout_at:
                durasi = (a.checkout_at - a.checkin_at).total_seconds() / 3600
                total_jam += durasi
                total_record += 1

        jam_kerja_rata_rata = round(total_jam / total_record, 1) if total_record > 0 else 0

        # ✅ Aktivitas terbaru (5 submission pending terakhir)
        recent_submissions = (
            Submission.query.join(User)
            .filter(Submission.status == "pending")
            .order_by(Submission.created_at.desc())
            .limit(5)
            .all()
        )

        recent_activities = []
        for s in recent_submissions:
            # fallback jika kolom tidak ada
            action_text = "Pengajuan izin"
            if hasattr(s, "permission_type"):
                action_text = f"{s.permission_type.capitalize()}"
            if hasattr(s, "start_date") and hasattr(s, "end_date"):
                lama = (s.end_date - s.start_date).days + 1
                action_text += f" • {lama} hari"

            recent_activities.append({
                "id": s.id,
                "name": s.user.full_name,
                "action": action_text,
                "time": f"Dikirim {(datetime.now() - s.created_at).seconds // 3600} jam yang lalu",
                "avatar": "https://via.placeholder.com/40"
            })

        # ✅ Data grafik 7 hari terakhir (gabungan manual + wifi)
        # ✅ Data grafik 7 hari terakhir (Senin s.d Minggu)
        start_date = today - timedelta(days=6)
        chart_labels = []
        chart_data = []
        
        # Buat dictionary agar mudah mapping hari ke jumlah kehadiran
        hari_map = {
            "Mon": "Senin",
            "Tue": "Selasa",
            "Wed": "Rabu",
            "Thu": "Kamis",
            "Fri": "Jumat",
            "Sat": "Sabtu",
            "Sun": "Minggu",
        }
        
        for i in range(7):
            tgl = start_date + timedelta(days=i)
            total_manual = AttendanceManual.query.filter(AttendanceManual.date == tgl).count()
            total_wifi = AttendanceWifi.query.filter(AttendanceWifi.date == tgl).count()
            total_hadir = total_manual + total_wifi
        
            chart_labels.append(hari_map[tgl.strftime("%a")])  # ubah ke bahasa Indonesia
            chart_data.append(total_hadir)
        
        # Pastikan urutannya dari Senin–Minggu (bukan hari ini -6)
        labels_order = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
        ordered_data = []
        for label in labels_order:
            if label in chart_labels:
                idx = chart_labels.index(label)
                ordered_data.append(chart_data[idx])
            else:
                ordered_data.append(0)  # jika tidak ada data
        
        return jsonify({
            "totalKaryawan": total_karyawan,
            "hadirHariIni": hadir_hari_ini,
            "pengajuanMenunggu": pengajuan_menunggu,
            "jamKerjaRataRata": f"{jam_kerja_rata_rata}h",
            "recentActivities": recent_activities,
            "chartData": {
                "labels": labels_order,
                "data": ordered_data
            }
        }), 200
        

    except Exception as e:
        return jsonify({"msg": "Error loading dashboard data", "error": str(e)}), 500


# ============================================================
# 🔹 Endpoint: Setujui Pengajuan
# ============================================================
@dashboard_bp.route("/requests/<int:request_id>/approve", methods=["POST"])
@jwt_required()
def approve_request(request_id):
    try:
        user_id = int(get_jwt_identity())
        admin_user = User.query.get(user_id)

        if not admin_user or admin_user.role != "admin":
            return jsonify({"msg": "Unauthorized"}), 403

        submission = Submission.query.get(request_id)
        if not submission:
            return jsonify({"msg": "Submission not found"}), 404

        submission.status = "approved"
        db.session.commit()

        return jsonify({"msg": "Submission approved"}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"msg": "Error approving submission", "error": str(e)}), 500


# ============================================================
# 🔹 Endpoint: Tolak Pengajuan
# ============================================================
@dashboard_bp.route("/requests/<int:request_id>/reject", methods=["POST"])
@jwt_required()
def reject_request(request_id):
    try:
        user_id = int(get_jwt_identity())
        admin_user = User.query.get(user_id)

        if not admin_user or admin_user.role != "admin":
            return jsonify({"msg": "Unauthorized"}), 403

        submission = Submission.query.get(request_id)
        if not submission:
            return jsonify({"msg": "Submission not found"}), 404

        submission.status = "rejected"
        db.session.commit()

        return jsonify({"msg": "Submission rejected"}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"msg": "Error rejecting submission", "error": str(e)}), 500

@dashboard_bp.route("/events", methods=["POST"])
@jwt_required()
def add_event():
    try:
        user_id = int(get_jwt_identity())
        admin_user = User.query.get(user_id)

        # Pastikan hanya Admin yang bisa menambah event
        if not admin_user or admin_user.role != "admin":
            return jsonify({"msg": "Unauthorized"}), 403

        data = request.get_json()

        title = data.get("title")
        date_str = data.get("date")
        time_str = data.get("time")

        if not title or not date_str or not time_str:
            return jsonify({"msg": "Semua field wajib diisi!"}), 400

        # Konversi ke tipe datetime Python
        event_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        event_time = datetime.strptime(time_str, "%H:%M").time()

        new_event = CalendarEvent(
            title=title,
            date=event_date,
            time=event_time
        )

        db.session.add(new_event)
        db.session.commit()

        return jsonify({"msg": "Event berhasil ditambahkan!"}), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({"msg": "Gagal menambahkan event", "error": str(e)}), 500
    

# ============================================================
# 🔹 Endpoint: Ambil Semua Event
# ============================================================
@dashboard_bp.route("/events", methods=["GET"])
@jwt_required()
def get_events():
    try:
        events = CalendarEvent.query.order_by(CalendarEvent.date.asc()).all()
        data = [
            {
                "id": e.id,
                "title": e.title,
                "date": e.date.strftime("%Y-%m-%d"),
                "time": e.time.strftime("%H:%M") if e.time else None
            }
            for e in events
        ]
        return jsonify(data), 200
    except Exception as e:
        return jsonify({"msg": "Gagal memuat event", "error": str(e)}), 500


# ============================================================
# 🔹 Endpoint: Hapus Event
# ============================================================
@dashboard_bp.route("/events/<int:event_id>", methods=["DELETE"])
@jwt_required()
def delete_event(event_id):
    try:
        user_id = int(get_jwt_identity())
        admin_user = User.query.get(user_id)
        if not admin_user or admin_user.role != "admin":
            return jsonify({"msg": "Unauthorized"}), 403

        event = CalendarEvent.query.get(event_id)
        if not event:
            return jsonify({"msg": "Event not found"}), 404

        db.session.delete(event)
        db.session.commit()

        return jsonify({"msg": "Event berhasil dihapus"}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"msg": "Gagal menghapus event", "error": str(e)}), 500
