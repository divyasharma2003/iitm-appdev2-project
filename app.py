import os
from functools import wraps
from datetime import datetime, timedelta
from flask import Flask, render_template, request, jsonify, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import (
    JWTManager, create_access_token, jwt_required, get_jwt_identity, get_jwt
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

app = Flask(__name__)

# Base Configuration
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(BASE_DIR, 'trekking_safety.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# 32+ byte secret key to prevent JWT warning
app.config['JWT_SECRET_KEY'] = 'trek-safety-ai-secure-jwt-token-key-2026-32bytes'
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=24)

UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

db = SQLAlchemy(app)
jwt = JWTManager(app)

# ---------------------------------------------------------------------------
# Helper Utilities
# ---------------------------------------------------------------------------

def safe_int(val, default=None):
    """Safely cast string/numeric values to integer without throwing ValueError."""
    try:
        if val is None or str(val).strip() == "":
            return default
        return int(val)
    except (ValueError, TypeError):
        return default

# ---------------------------------------------------------------------------
# Database Models
# ---------------------------------------------------------------------------

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), default='Trekker')  # 'Trekker', 'Doctor', 'Admin'
    has_asthma = db.Column(db.Boolean, default=False)
    cardiovascular_condition = db.Column(db.Boolean, default=False)
    fitness_level = db.Column(db.String(20), default='Moderate')  # 'Easy', 'Moderate', 'High'

    bookings = db.relationship('Booking', backref='user', lazy=True)
    health_metrics = db.relationship('HealthMetric', backref='user', lazy=True)


class Trek(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    location = db.Column(db.String(100), nullable=False)
    difficulty = db.Column(db.String(20), nullable=False)  # 'Easy', 'Moderate', 'High'
    max_altitude_m = db.Column(db.Integer, nullable=False)
    min_spo2_required = db.Column(db.Integer, default=88)
    duration = db.Column(db.String(50), nullable=False)
    available_slots = db.Column(db.Integer, default=20)


class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    trek_id = db.Column(db.Integer, db.ForeignKey('trek.id'), nullable=False)
    status = db.Column(db.String(30), default='Confirmed')  # 'Confirmed', 'Requires Clearance', 'Cancelled'
    medical_note = db.Column(db.Text, nullable=True)
    certificate_filename = db.Column(db.String(255), nullable=True)

    trek = db.relationship('Trek', backref='bookings')


class HealthMetric(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    day = db.Column(db.String(50), nullable=False)
    heart_rate = db.Column(db.Integer, nullable=False)
    spo2 = db.Column(db.Integer, nullable=False)
    altitude = db.Column(db.Integer, nullable=True)
    is_emergency = db.Column(db.Boolean, default=False)
    logged_at = db.Column(db.DateTime, default=datetime.utcnow)

# ---------------------------------------------------------------------------
# Custom Role Decorators
# ---------------------------------------------------------------------------

def doctor_required():
    def wrapper(fn):
        @wraps(fn)
        @jwt_required()
        def decorator(*args, **kwargs):
            claims = get_jwt()
            role = claims.get('role', 'Trekker')
            if role not in ['Doctor', 'Admin']:
                return jsonify({"message": "Doctor or Admin privileges required"}), 403
            return fn(*args, **kwargs)
        return decorator
    return wrapper

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


# --- Auth Routes ---

@app.route('/api/register', methods=['POST'])
def register():
    data = request.get_json() or {}
    email = data.get('email', '').strip()
    password = data.get('password', '')
    role = data.get('role', 'Trekker')

    if not email or not password:
        return jsonify({"message": "Email and password are required"}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"message": "Email address already registered"}), 400

    new_user = User(
        email=email,
        password_hash=generate_password_hash(password),
        role=role,
        has_asthma=bool(data.get('has_asthma', False)),
        cardiovascular_condition=bool(data.get('cardiovascular_condition', False)),
        fitness_level=data.get('fitness_level', 'Moderate')
    )

    db.session.add(new_user)
    db.session.commit()

    return jsonify({"message": "Registration successful"}), 201


@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json() or {}
    email = data.get('email', '').strip()
    password = data.get('password', '')

    user = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify({"message": "Invalid email or password"}), 401

    access_token = create_access_token(
        identity=str(user.id),
        additional_claims={"role": user.role, "email": user.email}
    )

    return jsonify({
        "access_token": access_token,
        "role": user.role,
        "user_id": user.id,
        "email": user.email
    }), 200


# --- Profile Routes ---

@app.route('/api/profile', methods=['GET', 'PUT'])
@jwt_required()
def handle_profile():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    if not user:
        return jsonify({"message": "User not found"}), 404

    if request.method == 'GET':
        return jsonify({
            "email": user.email,
            "role": user.role,
            "has_asthma": bool(user.has_asthma),
            "cardiovascular_condition": bool(user.cardiovascular_condition),
            "fitness_level": user.fitness_level or 'Moderate'
        }), 200

    data = request.get_json() or {}
    
    if 'has_asthma' in data:
        user.has_asthma = bool(data['has_asthma'])
    if 'cardiovascular_condition' in data:
        user.cardiovascular_condition = bool(data['cardiovascular_condition'])
    if 'fitness_level' in data:
        user.fitness_level = str(data['fitness_level'])

    try:
        db.session.commit()
        return jsonify({"message": "Profile updated successfully!"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"message": f"Database error: {str(e)}"}), 500


# --- Trek Catalog & Medical Rules ---

@app.route('/api/recommended_treks', methods=['GET'])
@jwt_required()
def get_recommended_treks():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    treks = Trek.query.all()

    latest_metric = HealthMetric.query.filter_by(user_id=user_id).order_by(HealthMetric.id.desc()).first()
    user_spo2 = latest_metric.spo2 if latest_metric else 98

    result = []
    for trek in treks:
        status = "Recommended"
        reasons = []

        if user.cardiovascular_condition and trek.difficulty in ['Moderate', 'High']:
            status = "Incompatible"
            reasons.append("High cardiovascular risk for current trek difficulty.")

        if user.has_asthma and trek.max_altitude_m >= 4000:
            if status != "Incompatible":
                status = "Requires Clearance"
            reasons.append("Asthma history above 4,000m altitude requires doctor clearance.")

        if user_spo2 < trek.min_spo2_required:
            if status != "Incompatible":
                status = "Requires Clearance"
            reasons.append(f"Recorded SpO2 ({user_spo2}%) below trek threshold ({trek.min_spo2_required}%).")

        if not reasons:
            reasons.append("Medical parameters meet high-altitude safety criteria.")

        result.append({
            "id": trek.id,
            "name": trek.name,
            "location": trek.location,
            "difficulty": trek.difficulty,
            "max_altitude_m": trek.max_altitude_m,
            "min_spo2_required": trek.min_spo2_required,
            "duration": trek.duration,
            "available_slots": trek.available_slots,
            "medical_status": status,
            "recommendation_reason": " ".join(reasons)
        })

    return jsonify(result), 200


# --- Bookings & Clearances ---

@app.route('/api/book_trek', methods=['POST'])
@jwt_required()
def book_trek():
    user_id = get_jwt_identity()
    data = request.get_json() or {}
    trek_id = data.get('trek_id')
    medical_status = data.get('medical_status', 'Recommended')
    recommendation_reason = data.get('recommendation_reason', '')

    trek = Trek.query.get(trek_id)
    if not trek or trek.available_slots <= 0:
        return jsonify({"message": "Trek unavailable or fully booked"}), 400

    if medical_status == 'Incompatible':
        return jsonify({"message": "Booking blocked: Medical conditions conflict with trek parameters."}), 400

    booking_status = 'Requires Clearance' if medical_status == 'Requires Clearance' else 'Confirmed'

    booking = Booking(
        user_id=user_id,
        trek_id=trek.id,
        status=booking_status,
        medical_note=recommendation_reason
    )

    trek.available_slots -= 1
    db.session.add(booking)
    db.session.commit()

    return jsonify({"message": f"Trek booked successfully! Status: {booking_status}"}), 201


@app.route('/api/bookings', methods=['GET'])
@jwt_required()
def get_bookings():
    user_id = get_jwt_identity()
    user = User.query.get(user_id)

    if user.role in ['Doctor', 'Admin']:
        bookings = Booking.query.all()
    else:
        bookings = Booking.query.filter_by(user_id=user_id).all()

    output = []
    for b in bookings:
        cert_url = f"/uploads/{b.certificate_filename}" if b.certificate_filename else None
        output.append({
            "id": b.id,
            "user_id": b.user_id,
            "user_email": b.user.email if b.user else "Unknown",
            "trek_id": b.trek_id,
            "trek_name": b.trek.name if b.trek else "Unknown",
            "status": b.status,
            "medical_note": b.medical_note,
            "certificate_url": cert_url
        })

    return jsonify(output), 200


@app.route('/api/cancel_booking/<int:booking_id>', methods=['POST'])
@jwt_required()
def cancel_booking(booking_id):
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    booking = Booking.query.get(booking_id)

    if not booking:
        return jsonify({"message": "Booking not found"}), 404

    if user.role not in ['Doctor', 'Admin'] and booking.user_id != int(user_id):
        return jsonify({"message": "Unauthorized action"}), 403

    if booking.status != 'Cancelled':
        booking.status = 'Cancelled'
        if booking.trek:
            booking.trek.available_slots += 1
        db.session.commit()

    return jsonify({"message": "Booking cancelled successfully"}), 200


@app.route('/api/upload_certificate/<int:booking_id>', methods=['POST'])
@jwt_required()
def upload_certificate(booking_id):
    user_id = get_jwt_identity()
    booking = Booking.query.get(booking_id)

    if not booking or booking.user_id != int(user_id):
        return jsonify({"message": "Booking not found or unauthorized"}), 404

    if 'certificate' not in request.files:
        return jsonify({"message": "No file attached"}), 400

    file = request.files['certificate']
    if file.filename == '':
        return jsonify({"message": "No selected file"}), 400

    filename = secure_filename(f"cert_{booking_id}_{file.filename}")
    file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

    booking.certificate_filename = filename
    db.session.commit()

    return jsonify({"message": "Medical certificate uploaded successfully!"}), 200


@app.route('/api/approve_clearance', methods=['POST'])
@doctor_required()
def approve_clearance():
    data = request.get_json() or {}
    booking_id = data.get('booking_id')
    booking = Booking.query.get(booking_id)

    if not booking:
        return jsonify({"message": "Booking not found"}), 404

    booking.status = 'Confirmed'
    db.session.commit()

    return jsonify({"message": f"Medical clearance approved for booking #{booking_id}!"}), 200


# --- Health Metrics & Telemetry ---

@app.route('/api/health_metrics', methods=['GET', 'POST'])
@jwt_required()
def handle_health_metrics():
    user_id = get_jwt_identity()

    if request.method == 'GET':
        metrics = HealthMetric.query.filter_by(user_id=user_id).order_by(HealthMetric.id.asc()).all()
        return jsonify([{
            "id": m.id,
            "day": m.day,
            "heart_rate": m.heart_rate,
            "spo2": m.spo2,
            "altitude": m.altitude,
            "is_emergency": m.is_emergency,
            "logged_at": m.logged_at.strftime('%Y-%m-%d %H:%M')
        } for m in metrics]), 200

    data = request.get_json() or {}

    try:
        spo2 = safe_int(data.get('spo2'), 98)
        heart_rate = safe_int(data.get('heart_rate'), 75)
        altitude = safe_int(data.get('altitude'), None)
        day_label = str(data.get('day', '')).strip() or "Check-in"

        # Acute Mountain Sickness (AMS) Emergency Trigger Condition
        is_emergency = (spo2 < 85) or (heart_rate > 130 and altitude is not None and altitude > 3000)

        metric = HealthMetric(
            user_id=user_id,
            day=day_label,
            heart_rate=heart_rate,
            spo2=spo2,
            altitude=altitude,
            is_emergency=is_emergency
        )

        db.session.add(metric)
        db.session.commit()

        response_msg = "Metric recorded successfully!"
        if is_emergency:
            response_msg = "CRITICAL WARNING: AMS Emergency condition detected! Telemetry alerted medical personnel."

        return jsonify({
            "message": response_msg,
            "is_emergency": is_emergency,
            "emergency_warning": response_msg if is_emergency else None
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({"message": f"Database error: {str(e)}"}), 500


@app.route('/api/emergency_alerts', methods=['GET'])
@doctor_required()
def get_emergency_alerts():
    alerts = HealthMetric.query.filter_by(is_emergency=True).order_by(HealthMetric.id.desc()).all()
    output = []
    for a in alerts:
        output.append({
            "id": a.id,
            "user_id": a.user_id,
            "user_email": a.user.email if a.user else "Unknown",
            "day": a.day,
            "heart_rate": a.heart_rate,
            "spo2": a.spo2,
            "altitude": a.altitude,
            "logged_at": a.logged_at.strftime('%Y-%m-%d %H:%M')
        })
    return jsonify(output), 200

# ---------------------------------------------------------------------------
# Database Initialization & Seed Data
# ---------------------------------------------------------------------------

def seed_database():
    with app.app_context():
        db.create_all()

        # Seed Doctor Account
        if not User.query.filter_by(email='doctor@trekking.com').first():
            doctor = User(
                email='doctor@trekking.com',
                password_hash=generate_password_hash('doctor123'),
                role='Doctor',
                fitness_level='High'
            )
            db.session.add(doctor)

        # Seed Treks
        if Trek.query.count() == 0:
            sample_treks = [
                Trek(name="Kedarkantha Winter Trek", location="Uttarakhand", difficulty="Easy", max_altitude_m=3800, min_spo2_required=88, duration="5 Days", available_slots=15),
                Trek(name="Valley of Flowers", location="Uttarakhand", difficulty="Moderate", max_altitude_m=3700, min_spo2_required=90, duration="6 Days", available_slots=10),
                Trek(name="Roopkund Expedition", location="Uttarakhand", difficulty="High", max_altitude_m=4800, min_spo2_required=85, duration="8 Days", available_slots=8),
                Trek(name="Hampta Pass", location="Himachal Pradesh", difficulty="Moderate", max_altitude_m=4270, min_spo2_required=87, duration="5 Days", available_slots=12),
                Trek(name="Pin Parvati Pass", location="Himachal Pradesh", difficulty="High", max_altitude_m=5319, min_spo2_required=82, duration="11 Days", available_slots=5)
            ]
            db.session.add_all(sample_treks)

        db.session.commit()

if __name__ == '__main__':
    seed_database()
    app.run(debug=True, port=5000)