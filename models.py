from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='Trekker')  # 'Trekker', 'Doctor', 'Admin'
    
    # Medical Profile
    has_asthma = db.Column(db.Boolean, default=False)
    cardiovascular_condition = db.Column(db.Boolean, default=False)
    fitness_level = db.Column(db.String(20), default='Moderate')  # 'Easy', 'Moderate', 'High'
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    bookings = db.relationship('Booking', backref='user', lazy=True, cascade='all, delete-orphan')
    health_metrics = db.relationship('HealthMetric', backref='user', lazy=True, cascade='all, delete-orphan')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Trek(db.Model):
    __tablename__ = 'treks'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    location = db.Column(db.String(100), nullable=False)
    difficulty = db.Column(db.String(20), nullable=False)  # 'Easy', 'Moderate', 'Challenging'
    duration = db.Column(db.String(50), nullable=False)
    available_slots = db.Column(db.Integer, nullable=False, default=10)
    status = db.Column(db.String(20), nullable=False, default='Active')  # 'Active', 'Full', 'Cancelled'
    
    # Medical Safety Thresholds
    max_altitude_m = db.Column(db.Integer, nullable=False)
    min_spo2_required = db.Column(db.Integer, nullable=False, default=90)
    max_hr_threshold = db.Column(db.Integer, nullable=False, default=130)
    fitness_level_required = db.Column(db.String(20), default='Moderate')

    # Relationships
    bookings = db.relationship('Booking', backref='trek', lazy=True)


class HealthMetric(db.Model):
    __tablename__ = 'health_metrics'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    day_label = db.Column(db.String(50), nullable=False)
    heart_rate = db.Column(db.Integer, nullable=False)
    spo2 = db.Column(db.Integer, nullable=False)
    altitude_meters = db.Column(db.Integer, default=2000)
    
    # Safety Flag for Acute Mountain Sickness (AMS) / Telemetry Trigger
    is_emergency = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Booking(db.Model):
    __tablename__ = 'bookings'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    trek_id = db.Column(db.Integer, db.ForeignKey('treks.id'), nullable=False)
    
    # Statuses: 'Confirmed', 'Requires Clearance', 'Cancelled', 'Rejected'
    status = db.Column(db.String(30), nullable=False, default='Confirmed')
    medical_note = db.Column(db.Text, nullable=True)
    medical_certificate_path = db.Column(db.String(255), nullable=True)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)