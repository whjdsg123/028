from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from app import db, login_manager

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    email = db.Column(db.String(120), unique=True)
    role = db.Column(db.String(20), nullable=False)
    name = db.Column(db.String(64))
    phone = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def __repr__(self):
        return f'<User {self.username}>'

@login_manager.user_loader
def load_user(id):
    return User.query.get(int(id))

class Elderly(db.Model):
    __tablename__ = 'elderly'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), nullable=False)
    gender = db.Column(db.String(10))
    birth_date = db.Column(db.Date)
    id_card = db.Column(db.String(18), unique=True)
    phone = db.Column(db.String(20))
    address = db.Column(db.String(200))
    emergency_contact = db.Column(db.String(64))
    emergency_phone = db.Column(db.String(20))
    status = db.Column(db.String(20), default='active')
    care_level = db.Column(db.String(20))
    room_number = db.Column(db.String(20))
    bed_number = db.Column(db.String(20))
    check_in_date = db.Column(db.Date)
    check_out_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    assessments = db.relationship('Assessment', backref='elderly', lazy=True)
    care_plans = db.relationship('CarePlan', backref='elderly', lazy=True)
    health_records = db.relationship('HealthRecord', backref='elderly', lazy=True)
    medications = db.relationship('Medication', backref='elderly', lazy=True)
    budget_records = db.relationship('BudgetRecord', backref='elderly', lazy=True)
    equipment_reservations = db.relationship('EquipmentReservation', backref='elderly', lazy=True)
    notifications = db.relationship('Notification', backref='elderly', lazy=True)
    
    def __repr__(self):
        return f'<Elderly {self.name}>'

class Assessment(db.Model):
    __tablename__ = 'assessments'
    
    id = db.Column(db.Integer, primary_key=True)
    elderly_id = db.Column(db.Integer, db.ForeignKey('elderly.id'), nullable=False)
    assessor_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    assessment_date = db.Column(db.Date, nullable=False)
    assessment_type = db.Column(db.String(50))
    
    physical_ability = db.Column(db.Text)
    cognitive_level = db.Column(db.Text)
    daily_activity = db.Column(db.Text)
    medical_history = db.Column(db.Text)
    allergic_history = db.Column(db.Text)
    nutritional_status = db.Column(db.Text)
    psychological_status = db.Column(db.Text)
    
    recommended_care_level = db.Column(db.String(20))
    notes = db.Column(db.Text)
    status = db.Column(db.String(20), default='pending')
    approved_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    approved_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<Assessment {self.id}>'

class CarePlan(db.Model):
    __tablename__ = 'care_plans'
    
    id = db.Column(db.Integer, primary_key=True)
    elderly_id = db.Column(db.Integer, db.ForeignKey('elderly.id'), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date)
    status = db.Column(db.String(20), default='active')
    
    daily_care = db.Column(db.Text)
    medication_schedule = db.Column(db.Text)
    rehabilitation_plan = db.Column(db.Text)
    dietary_requirements = db.Column(db.Text)
    psychological_care = db.Column(db.Text)
    special_notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<CarePlan {self.id}>'

class HealthRecord(db.Model):
    __tablename__ = 'health_records'
    
    id = db.Column(db.Integer, primary_key=True)
    elderly_id = db.Column(db.Integer, db.ForeignKey('elderly.id'), nullable=False)
    nurse_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    record_date = db.Column(db.DateTime, default=datetime.utcnow)
    
    body_temperature = db.Column(db.Float)
    heart_rate = db.Column(db.Integer)
    blood_pressure_high = db.Column(db.Integer)
    blood_pressure_low = db.Column(db.Integer)
    blood_sugar = db.Column(db.Float)
    weight = db.Column(db.Float)
    
    mental_status = db.Column(db.Text)
    skin_condition = db.Column(db.Text)
    appetite = db.Column(db.Text)
    sleep_quality = db.Column(db.Text)
    bowel_movement = db.Column(db.Text)
    
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<HealthRecord {self.id}>'

class Medication(db.Model):
    __tablename__ = 'medications'
    
    id = db.Column(db.Integer, primary_key=True)
    elderly_id = db.Column(db.Integer, db.ForeignKey('elderly.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    dosage = db.Column(db.String(50))
    frequency = db.Column(db.String(50))
    administration_route = db.Column(db.String(50))
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    status = db.Column(db.String(20), default='active')
    prescribed_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<Medication {self.name}>'

class BudgetRecord(db.Model):
    __tablename__ = 'budget_records'
    
    id = db.Column(db.Integer, primary_key=True)
    elderly_id = db.Column(db.Integer, db.ForeignKey('elderly.id'), nullable=False)
    month = db.Column(db.Integer, nullable=False)
    year = db.Column(db.Integer, nullable=False)
    
    care_level = db.Column(db.String(20))
    monthly_fee = db.Column(db.Float, default=0)
    other_fees = db.Column(db.Float, default=0)
    total_fee = db.Column(db.Float, default=0)
    paid_amount = db.Column(db.Float, default=0)
    remaining_amount = db.Column(db.Float, default=0)
    
    status = db.Column(db.String(20), default='frozen')
    locked_at = db.Column(db.DateTime)
    unlocked_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<BudgetRecord {self.year}-{self.month}>'

class ConsumptionRecord(db.Model):
    __tablename__ = 'consumption_records'
    
    id = db.Column(db.Integer, primary_key=True)
    elderly_id = db.Column(db.Integer, db.ForeignKey('elderly.id'), nullable=False)
    budget_record_id = db.Column(db.Integer, db.ForeignKey('budget_records.id'))
    
    consumption_type = db.Column(db.String(50))
    item_name = db.Column(db.String(100))
    amount = db.Column(db.Float, default=0)
    quantity = db.Column(db.Integer, default=1)
    unit_price = db.Column(db.Float, default=0)
    
    consumed_at = db.Column(db.DateTime, default=datetime.utcnow)
    consumed_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<ConsumptionRecord {self.item_name}>'

class HealthClaim(db.Model):
    __tablename__ = 'health_claims'
    
    id = db.Column(db.Integer, primary_key=True)
    elderly_id = db.Column(db.Integer, db.ForeignKey('elderly.id'), nullable=False)
    nurse_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    claim_type = db.Column(db.String(50))
    title = db.Column(db.String(100))
    description = db.Column(db.Text)
    evidence_data = db.Column(db.Text)
    
    status = db.Column(db.String(20), default='pending')
    duplicate_check_result = db.Column(db.Text)
    doctor_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    review_comments = db.Column(db.Text)
    reviewed_at = db.Column(db.DateTime)
    
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<HealthClaim {self.title}>'

class RehabilitationEquipment(db.Model):
    __tablename__ = 'rehabilitation_equipment'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    type = db.Column(db.String(50))
    model = db.Column(db.String(50))
    serial_number = db.Column(db.String(50), unique=True)
    qr_code = db.Column(db.String(100), unique=True)
    location = db.Column(db.String(100))
    status = db.Column(db.String(20), default='available')
    
    purchase_date = db.Column(db.Date)
    maintenance_interval_days = db.Column(db.Integer)
    last_maintenance_date = db.Column(db.Date)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    reservations = db.relationship('EquipmentReservation', backref='equipment', lazy=True)
    
    def __repr__(self):
        return f'<RehabilitationEquipment {self.name}>'

class EquipmentReservation(db.Model):
    __tablename__ = 'equipment_reservations'
    
    id = db.Column(db.Integer, primary_key=True)
    elderly_id = db.Column(db.Integer, db.ForeignKey('elderly.id'), nullable=False)
    equipment_id = db.Column(db.Integer, db.ForeignKey('rehabilitation_equipment.id'), nullable=False)
    reserved_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    reservation_date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    priority = db.Column(db.String(20), default='normal')
    
    status = db.Column(db.String(20), default='reserved')
    
    qr_scanned_at = db.Column(db.DateTime)
    actual_start_time = db.Column(db.DateTime)
    actual_end_time = db.Column(db.DateTime)
    usage_duration_minutes = db.Column(db.Integer)
    
    notes = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<EquipmentReservation {self.id}>'

class Notification(db.Model):
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    elderly_id = db.Column(db.Integer, db.ForeignKey('elderly.id'))
    
    notification_type = db.Column(db.String(50))
    title = db.Column(db.String(100))
    content = db.Column(db.Text)
    priority = db.Column(db.String(20), default='normal')
    
    scheduled_time = db.Column(db.DateTime)
    sent_via = db.Column(db.String(20))
    
    is_read = db.Column(db.Boolean, default=False)
    read_at = db.Column(db.DateTime)
    is_sent = db.Column(db.Boolean, default=False)
    sent_at = db.Column(db.DateTime)
    
    related_id = db.Column(db.Integer)
    related_type = db.Column(db.String(50))
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<Notification {self.title}>'

class TodoItem(db.Model):
    __tablename__ = 'todo_items'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    elderly_id = db.Column(db.Integer, db.ForeignKey('elderly.id'))
    
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    priority = db.Column(db.String(20), default='normal')
    
    due_date = db.Column(db.DateTime)
    status = db.Column(db.String(20), default='pending')
    completed_at = db.Column(db.DateTime)
    
    related_type = db.Column(db.String(50))
    related_id = db.Column(db.Integer)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<TodoItem {self.title}>'
