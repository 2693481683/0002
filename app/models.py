from datetime import datetime
from app import db, login_manager
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    name = db.Column(db.String(64), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    building = db.Column(db.String(50))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    purchase_requests = db.relationship('PurchaseRequest', backref='requester', lazy='dynamic', foreign_keys='PurchaseRequest.requester_id')
    purchase_approvals = db.relationship('PurchaseRequest', backref='approver', lazy='dynamic', foreign_keys='PurchaseRequest.approver_id')
    repair_requests = db.relationship('RepairRequest', backref='student', lazy='dynamic', foreign_keys='RepairRequest.student_id')
    repair_assignments = db.relationship('RepairRequest', backref='repairer', lazy='dynamic', foreign_keys='RepairRequest.repairer_id')
    inspections = db.relationship('Inspection', backref='inspector', lazy='dynamic')
    notifications = db.relationship('Notification', backref='user', lazy='dynamic')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def is_admin(self):
        return self.role == 'admin'

    def is_student(self):
        return self.role == 'student'

    def is_repairer(self):
        return self.role == 'repairer'


class Building(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.String(200))
    total_rooms = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    rooms = db.relationship('DormRoom', backref='building', lazy='dynamic')
    budgets = db.relationship('Budget', backref='building', lazy='dynamic')
    assets = db.relationship('Asset', backref='building', lazy='dynamic')


class DormRoom(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    room_number = db.Column(db.String(20), nullable=False)
    building_id = db.Column(db.Integer, db.ForeignKey('building.id'), nullable=False)
    floor = db.Column(db.Integer)
    capacity = db.Column(db.Integer, default=4)
    current_occupancy = db.Column(db.Integer, default=0)
    status = db.Column(db.String(20), default='available')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    assets = db.relationship('Asset', backref='room', lazy='dynamic')


class DormAssignment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    room_id = db.Column(db.Integer, db.ForeignKey('dorm_room.id'), nullable=False)
    check_in_date = db.Column(db.Date)
    check_out_date = db.Column(db.Date)
    status = db.Column(db.String(20), default='active')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class EquipmentCategory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.String(200))
    inspection_cycle_days = db.Column(db.Integer, default=365)
    expected_lifespan_years = db.Column(db.Integer, default=5)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    assets = db.relationship('Asset', backref='category', lazy='dynamic')


class Asset(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    asset_code = db.Column(db.String(50), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('equipment_category.id'), nullable=False)
    building_id = db.Column(db.Integer, db.ForeignKey('building.id'))
    room_id = db.Column(db.Integer, db.ForeignKey('dorm_room.id'))
    model = db.Column(db.String(100))
    serial_number = db.Column(db.String(100))
    purchase_date = db.Column(db.Date)
    purchase_price = db.Column(db.Float, default=0)
    current_value = db.Column(db.Float, default=0)
    status = db.Column(db.String(20), default='normal')
    condition = db.Column(db.String(20), default='good')
    repair_count = db.Column(db.Integer, default=0)
    last_repair_date = db.Column(db.Date)
    last_inspection_date = db.Column(db.Date)
    next_inspection_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    repairs = db.relationship('RepairRequest', backref='asset', lazy='dynamic')
    inspections = db.relationship('Inspection', backref='asset', lazy='dynamic')
    scrap_requests = db.relationship('ScrapRequest', backref='asset', lazy='dynamic')


class PurchaseRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    request_code = db.Column(db.String(50), unique=True, nullable=False)
    requester_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    building_id = db.Column(db.Integer, db.ForeignKey('building.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    total_amount = db.Column(db.Float, default=0)
    status = db.Column(db.String(20), default='pending')
    approval_level = db.Column(db.Integer, default=1)
    is_over_budget = db.Column(db.Boolean, default=False)
    approver_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    approval_comment = db.Column(db.Text)
    approved_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    items = db.relationship('PurchaseItem', backref='request', lazy='dynamic')


class PurchaseItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    purchase_request_id = db.Column(db.Integer, db.ForeignKey('purchase_request.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('equipment_category.id'))
    specification = db.Column(db.String(200))
    quantity = db.Column(db.Integer, default=1)
    unit_price = db.Column(db.Float, default=0)
    total_price = db.Column(db.Float, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Budget(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    building_id = db.Column(db.Integer, db.ForeignKey('building.id'), nullable=False)
    year = db.Column(db.Integer, nullable=False)
    total_budget = db.Column(db.Float, default=0)
    used_budget = db.Column(db.Float, default=0)
    remaining_budget = db.Column(db.Float, default=0)
    warning_threshold = db.Column(db.Float, default=0.8)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Inventory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    asset_id = db.Column(db.Integer, db.ForeignKey('asset.id'), nullable=False)
    purchase_request_id = db.Column(db.Integer, db.ForeignKey('purchase_request.id'))
    warehouse_location = db.Column(db.String(100))
    in_stock_quantity = db.Column(db.Integer, default=0)
    min_stock_level = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class BorrowRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    request_code = db.Column(db.String(50), unique=True, nullable=False)
    requester_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    asset_id = db.Column(db.Integer, db.ForeignKey('asset.id'), nullable=False)
    purpose = db.Column(db.String(200))
    borrow_date = db.Column(db.Date)
    expected_return_date = db.Column(db.Date)
    actual_return_date = db.Column(db.Date)
    status = db.Column(db.String(20), default='pending')
    approver_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    approval_comment = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ExchangeRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    request_code = db.Column(db.String(50), unique=True, nullable=False)
    requester_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    current_room_id = db.Column(db.Integer, db.ForeignKey('dorm_room.id'), nullable=False)
    target_room_id = db.Column(db.Integer, db.ForeignKey('dorm_room.id'), nullable=False)
    reason = db.Column(db.Text)
    status = db.Column(db.String(20), default='pending')
    approver_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    approval_comment = db.Column(db.Text)
    exchange_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class RepairRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    request_code = db.Column(db.String(50), unique=True, nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    asset_id = db.Column(db.Integer, db.ForeignKey('asset.id'))
    room_id = db.Column(db.Integer, db.ForeignKey('dorm_room.id'))
    building_id = db.Column(db.Integer, db.ForeignKey('building.id'))
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    urgency = db.Column(db.String(20), default='normal')
    status = db.Column(db.String(20), default='pending')
    repairer_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    assigned_at = db.Column(db.DateTime)
    started_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    repair_description = db.Column(db.Text)
    repair_cost = db.Column(db.Float, default=0)
    rating = db.Column(db.Integer)
    feedback = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ScrapRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    request_code = db.Column(db.String(50), unique=True, nullable=False)
    asset_id = db.Column(db.Integer, db.ForeignKey('asset.id'), nullable=False)
    requester_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    reason = db.Column(db.Text)
    status = db.Column(db.String(20), default='pending')
    approver_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    approval_comment = db.Column(db.Text)
    scrap_date = db.Column(db.Date)
    scrap_value = db.Column(db.Float, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class StockTaking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False)
    name = db.Column(db.String(200), nullable=False)
    building_id = db.Column(db.Integer, db.ForeignKey('building.id'))
    category_id = db.Column(db.Integer, db.ForeignKey('equipment_category.id'))
    initiator_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    status = db.Column(db.String(20), default='draft')
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    total_assets_count = db.Column(db.Integer, default=0)
    matched_count = db.Column(db.Integer, default=0)
    missing_count = db.Column(db.Integer, default=0)
    excess_count = db.Column(db.Integer, default=0)
    damaged_count = db.Column(db.Integer, default=0)
    report_generated = db.Column(db.Boolean, default=False)
    report_path = db.Column(db.String(256))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    items = db.relationship('StockTakingItem', backref='stock_taking', lazy='dynamic')


class StockTakingItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    stock_taking_id = db.Column(db.Integer, db.ForeignKey('stock_taking.id'), nullable=False)
    asset_id = db.Column(db.Integer, db.ForeignKey('asset.id'), nullable=False)
    expected_location = db.Column(db.String(100))
    actual_location = db.Column(db.String(100))
    expected_condition = db.Column(db.String(20))
    actual_condition = db.Column(db.String(20))
    expected_status = db.Column(db.String(20))
    actual_status = db.Column(db.String(20))
    is_found = db.Column(db.Boolean, default=True)
    is_matched = db.Column(db.Boolean, default=False)
    difference_description = db.Column(db.Text)
    inspector_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    inspected_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class InspectionPlan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False)
    name = db.Column(db.String(200), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('equipment_category.id'))
    building_id = db.Column(db.Integer, db.ForeignKey('building.id'))
    cycle_days = db.Column(db.Integer, default=30)
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Inspection(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False)
    plan_id = db.Column(db.Integer, db.ForeignKey('inspection_plan.id'))
    asset_id = db.Column(db.Integer, db.ForeignKey('asset.id'), nullable=False)
    inspector_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    inspection_date = db.Column(db.Date, nullable=False)
    running_status = db.Column(db.String(20))
    condition = db.Column(db.String(20))
    abnormality = db.Column(db.Text)
    repair_needed = db.Column(db.Boolean, default=False)
    next_inspection_date = db.Column(db.Date)
    remarks = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    type = db.Column(db.String(50), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text)
    related_id = db.Column(db.Integer)
    related_type = db.Column(db.String(50))
    is_read = db.Column(db.Boolean, default=False)
    is_push_sent = db.Column(db.Boolean, default=False)
    push_sent_at = db.Column(db.DateTime)
    read_at = db.Column(db.DateTime)
    deadline = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ApprovalHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    related_id = db.Column(db.Integer, nullable=False)
    related_type = db.Column(db.String(50), nullable=False)
    approver_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    action = db.Column(db.String(20), nullable=False)
    comment = db.Column(db.Text)
    level = db.Column(db.Integer, default=1)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class RoomAsset(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    room_id = db.Column(db.Integer, db.ForeignKey('dorm_room.id'), nullable=False)
    asset_id = db.Column(db.Integer, db.ForeignKey('asset.id'), nullable=False)
    asset_type = db.Column(db.String(50), nullable=False)
    position = db.Column(db.String(100))
    is_room_default = db.Column(db.Boolean, default=True)
    installed_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    asset = db.relationship('Asset', backref='room_assets', lazy=True)


class ResidentBinding(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    room_id = db.Column(db.Integer, db.ForeignKey('dorm_room.id'), nullable=False)
    bed_number = db.Column(db.Integer)
    check_in_date = db.Column(db.Date, nullable=False)
    expected_check_out_date = db.Column(db.Date)
    actual_check_out_date = db.Column(db.Date)
    status = db.Column(db.String(20), default='active')
    is_verified = db.Column(db.Boolean, default=False)
    verified_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    verified_at = db.Column(db.DateTime)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    student = db.relationship('User', backref='resident_bindings', lazy=True, foreign_keys=[student_id])


class PersonalAssetBinding(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    resident_binding_id = db.Column(db.Integer, db.ForeignKey('resident_binding.id'), nullable=False)
    asset_id = db.Column(db.Integer, db.ForeignKey('asset.id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    room_id = db.Column(db.Integer, db.ForeignKey('dorm_room.id'), nullable=False)
    binding_date = db.Column(db.Date, nullable=False)
    unbinding_date = db.Column(db.Date)
    binding_status = db.Column(db.String(20), default='bound')
    initial_condition = db.Column(db.String(20))
    initial_photo = db.Column(db.String(256))
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    resident_binding = db.relationship('ResidentBinding', backref='personal_assets', lazy=True)
    asset = db.relationship('Asset', backref='personal_bindings', lazy=True)


class CheckOutVerification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    verification_code = db.Column(db.String(50), unique=True, nullable=False)
    resident_binding_id = db.Column(db.Integer, db.ForeignKey('resident_binding.id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    room_id = db.Column(db.Integer, db.ForeignKey('dorm_room.id'), nullable=False)
    verifier_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    verification_date = db.Column(db.Date)
    status = db.Column(db.String(20), default='pending')
    
    total_assets_count = db.Column(db.Integer, default=0)
    intact_count = db.Column(db.Integer, default=0)
    damaged_count = db.Column(db.Integer, default=0)
    missing_count = db.Column(db.Integer, default=0)
    
    has_damage_issue = db.Column(db.Boolean, default=False)
    has_missing_issue = db.Column(db.Boolean, default=False)
    has_other_issue = db.Column(db.Boolean, default=False)
    
    total_compensation = db.Column(db.Float, default=0)
    is_compensation_paid = db.Column(db.Boolean, default=False)
    paid_at = db.Column(db.DateTime)
    
    verification_notes = db.Column(db.Text)
    student_signature = db.Column(db.Boolean, default=False)
    student_signed_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    resident_binding = db.relationship('ResidentBinding', backref='checkout_verifications', lazy=True)


class CheckOutVerificationItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    verification_id = db.Column(db.Integer, db.ForeignKey('check_out_verification.id'), nullable=False)
    personal_asset_binding_id = db.Column(db.Integer, db.ForeignKey('personal_asset_binding.id'))
    asset_id = db.Column(db.Integer, db.ForeignKey('asset.id'), nullable=False)
    asset_name = db.Column(db.String(100), nullable=False)
    asset_code = db.Column(db.String(50))
    
    initial_condition = db.Column(db.String(20))
    actual_condition = db.Column(db.String(20))
    initial_photo = db.Column(db.String(256))
    actual_photo = db.Column(db.String(256))
    
    is_found = db.Column(db.Boolean, default=True)
    is_intact = db.Column(db.Boolean, default=True)
    has_damage = db.Column(db.Boolean, default=False)
    damage_type = db.Column(db.String(50))
    damage_description = db.Column(db.Text)
    damage_photos = db.Column(db.Text)
    
    estimated_damage_value = db.Column(db.Float, default=0)
    compensation_amount = db.Column(db.Float, default=0)
    is_student_responsible = db.Column(db.Boolean, default=True)
    
    student_acknowledged = db.Column(db.Boolean, default=False)
    student_comments = db.Column(db.Text)
    
    verifier_comments = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    verification = db.relationship('CheckOutVerification', backref='items', lazy=True)


class DamageType(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    code = db.Column(db.String(20), unique=True, nullable=False)
    description = db.Column(db.Text)
    is_student_liable = db.Column(db.Boolean, default=True)
    compensation_multiplier = db.Column(db.Float, default=1.0)
    sort_order = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class DamageClassification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    code = db.Column(db.String(20), unique=True, nullable=False)
    description = db.Column(db.Text)
    liability_type = db.Column(db.String(20), default='student')
    sort_order = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class RepairRequestExtension(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    repair_request_id = db.Column(db.Integer, db.ForeignKey('repair_request.id'), nullable=False, unique=True)
    
    damage_classification_id = db.Column(db.Integer, db.ForeignKey('damage_classification.id'))
    damage_type_id = db.Column(db.Integer, db.ForeignKey('damage_type.id'))
    
    is_student_liable = db.Column(db.Boolean, default=False)
    liable_student_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    liability_description = db.Column(db.Text)
    
    estimated_compensation = db.Column(db.Float, default=0)
    actual_compensation = db.Column(db.Float, default=0)
    compensation_status = db.Column(db.String(20), default='pending')
    compensated_at = db.Column(db.DateTime)
    
    damage_evidence_photos = db.Column(db.Text)
    witness_statement = db.Column(db.Text)
    incident_report = db.Column(db.Text)
    
    investigation_status = db.Column(db.String(20), default='pending')
    investigated_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    investigated_at = db.Column(db.DateTime)
    investigation_conclusion = db.Column(db.Text)
    
    student_acknowledged = db.Column(db.Boolean, default=False)
    student_acknowledged_at = db.Column(db.DateTime)
    student_comments = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    repair_request = db.relationship('RepairRequest', backref='extension', uselist=False, lazy=True)
    liable_student = db.relationship('User', backref='liability_reports', lazy=True, foreign_keys=[liable_student_id])


class DamageRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    record_code = db.Column(db.String(50), unique=True, nullable=False)
    asset_id = db.Column(db.Integer, db.ForeignKey('asset.id'), nullable=False)
    room_id = db.Column(db.Integer, db.ForeignKey('dorm_room.id'))
    repair_request_id = db.Column(db.Integer, db.ForeignKey('repair_request.id'))
    repair_request_extension_id = db.Column(db.Integer, db.ForeignKey('repair_request_extension.id'))
    
    damage_classification_id = db.Column(db.Integer, db.ForeignKey('damage_classification.id'))
    damage_type_id = db.Column(db.Integer, db.ForeignKey('damage_type.id'))
    
    liable_student_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    reporter_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    damage_date = db.Column(db.Date)
    discovery_date = db.Column(db.Date)
    reported_date = db.Column(db.Date)
    
    damage_description = db.Column(db.Text)
    damage_location = db.Column(db.String(200))
    damage_severity = db.Column(db.String(20), default='minor')
    damage_photos = db.Column(db.Text)
    
    estimated_repair_cost = db.Column(db.Float, default=0)
    actual_repair_cost = db.Column(db.Float, default=0)
    depreciation_value = db.Column(db.Float, default=0)
    compensation_amount = db.Column(db.Float, default=0)
    
    status = db.Column(db.String(20), default='reported')
    investigation_status = db.Column(db.String(20), default='pending')
    investigated_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    investigated_at = db.Column(db.DateTime)
    investigation_notes = db.Column(db.Text)
    
    is_student_liable = db.Column(db.Boolean, default=False)
    liability_confirmed = db.Column(db.Boolean, default=False)
    liability_confirmed_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    liability_confirmed_at = db.Column(db.DateTime)
    
    compensation_status = db.Column(db.String(20), default='pending')
    compensated_at = db.Column(db.DateTime)
    payment_proof = db.Column(db.String(256))
    
    student_acknowledged = db.Column(db.Boolean, default=False)
    student_acknowledged_at = db.Column(db.DateTime)
    student_appeal = db.Column(db.Text)
    
    appeal_status = db.Column(db.String(20), default='none')
    appeal_reviewed_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    appeal_reviewed_at = db.Column(db.DateTime)
    appeal_decision = db.Column(db.Text)
    
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    asset = db.relationship('Asset', backref='damage_records', lazy=True)
    liable_student = db.relationship('User', backref='damage_records', lazy=True, foreign_keys=[liable_student_id])


class CompensationList(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    list_code = db.Column(db.String(50), unique=True, nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    room_id = db.Column(db.Integer, db.ForeignKey('dorm_room.id'))
    
    total_amount = db.Column(db.Float, default=0)
    paid_amount = db.Column(db.Float, default=0)
    remaining_amount = db.Column(db.Float, default=0)
    
    status = db.Column(db.String(20), default='pending')
    issued_date = db.Column(db.Date)
    due_date = db.Column(db.Date)
    paid_date = db.Column(db.Date)
    
    generated_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    approved_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    approved_at = db.Column(db.DateTime)
    
    payment_method = db.Column(db.String(50))
    payment_reference = db.Column(db.String(100))
    payment_proof = db.Column(db.String(256))
    
    student_acknowledged = db.Column(db.Boolean, default=False)
    student_acknowledged_at = db.Column(db.DateTime)
    
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    student = db.relationship('User', backref='compensation_lists', lazy=True, foreign_keys=[student_id])


class CompensationListItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    compensation_list_id = db.Column(db.Integer, db.ForeignKey('compensation_list.id'), nullable=False)
    damage_record_id = db.Column(db.Integer, db.ForeignKey('damage_record.id'))
    checkout_verification_item_id = db.Column(db.Integer, db.ForeignKey('check_out_verification_item.id'))
    
    asset_id = db.Column(db.Integer, db.ForeignKey('asset.id'))
    asset_name = db.Column(db.String(100), nullable=False)
    asset_code = db.Column(db.String(50))
    
    damage_type = db.Column(db.String(50))
    damage_description = db.Column(db.Text)
    
    original_value = db.Column(db.Float, default=0)
    depreciation_value = db.Column(db.Float, default=0)
    current_value = db.Column(db.Float, default=0)
    repair_cost = db.Column(db.Float, default=0)
    compensation_amount = db.Column(db.Float, default=0)
    
    liability_confirmation = db.Column(db.String(200))
    student_acknowledged = db.Column(db.Boolean, default=False)
    
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    compensation_list = db.relationship('CompensationList', backref='items', lazy=True)


class DepreciationRule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    
    category_id = db.Column(db.Integer, db.ForeignKey('equipment_category.id'))
    depreciation_method = db.Column(db.String(20), default='straight_line')
    useful_life_months = db.Column(db.Integer, default=60)
    residual_value_rate = db.Column(db.Float, default=0.05)
    monthly_depreciation_rate = db.Column(db.Float, default=0)
    
    is_active = db.Column(db.Boolean, default=True)
    effective_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class WearAndTearCharge(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    charge_code = db.Column(db.String(50), unique=True, nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    room_id = db.Column(db.Integer, db.ForeignKey('dorm_room.id'))
    resident_binding_id = db.Column(db.Integer, db.ForeignKey('resident_binding.id'))
    
    charge_type = db.Column(db.String(20), default='wear_tear')
    charge_period = db.Column(db.String(20))
    charge_month = db.Column(db.Date)
    
    asset_id = db.Column(db.Integer, db.ForeignKey('asset.id'))
    asset_name = db.Column(db.String(100))
    asset_code = db.Column(db.String(50))
    
    original_value = db.Column(db.Float, default=0)
    accumulated_depreciation = db.Column(db.Float, default=0)
    current_value = db.Column(db.Float, default=0)
    monthly_depreciation = db.Column(db.Float, default=0)
    charge_amount = db.Column(db.Float, default=0)
    
    usage_months = db.Column(db.Integer, default=0)
    usage_days = db.Column(db.Integer, default=0)
    
    status = db.Column(db.String(20), default='pending')
    paid_at = db.Column(db.DateTime)
    payment_method = db.Column(db.String(50))
    payment_reference = db.Column(db.String(100))
    
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    student = db.relationship('User', backref='wear_tear_charges', lazy=True, foreign_keys=[student_id])


class DormViolationType(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(20), unique=True, nullable=False)
    category = db.Column(db.String(50))
    
    description = db.Column(db.Text)
    default_penalty = db.Column(db.Float, default=0)
    default_points = db.Column(db.Integer, default=0)
    severity = db.Column(db.String(20), default='minor')
    
    requires_evidence = db.Column(db.Boolean, default=False)
    requires_report = db.Column(db.Boolean, default=False)
    report_template = db.Column(db.Text)
    
    is_active = db.Column(db.Boolean, default=True)
    sort_order = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class DormViolation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    violation_code = db.Column(db.String(50), unique=True, nullable=False)
    violation_type_id = db.Column(db.Integer, db.ForeignKey('dorm_violation_type.id'), nullable=False)
    
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    room_id = db.Column(db.Integer, db.ForeignKey('dorm_room.id'))
    building_id = db.Column(db.Integer, db.ForeignKey('building.id'))
    
    reporter_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    reporter_type = db.Column(db.String(20))
    
    violation_date = db.Column(db.Date)
    violation_time = db.Column(db.Time)
    reported_date = db.Column(db.Date)
    
    violation_description = db.Column(db.Text)
    violation_location = db.Column(db.String(200))
    
    evidence_photos = db.Column(db.Text)
    witness_statement = db.Column(db.Text)
    witness_contact = db.Column(db.String(100))
    
    penalty_amount = db.Column(db.Float, default=0)
    penalty_points = db.Column(db.Integer, default=0)
    penalty_description = db.Column(db.Text)
    
    status = db.Column(db.String(20), default='reported')
    investigation_status = db.Column(db.String(20), default='pending')
    investigated_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    investigated_at = db.Column(db.DateTime)
    investigation_notes = db.Column(db.Text)
    
    is_penalty_confirmed = db.Column(db.Boolean, default=False)
    confirmed_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    confirmed_at = db.Column(db.DateTime)
    
    student_acknowledged = db.Column(db.Boolean, default=False)
    student_acknowledged_at = db.Column(db.DateTime)
    student_comments = db.Column(db.Text)
    
    appeal_status = db.Column(db.String(20), default='none')
    appeal_submitted_at = db.Column(db.DateTime)
    appeal_content = db.Column(db.Text)
    appeal_evidence = db.Column(db.Text)
    appeal_reviewed_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    appeal_reviewed_at = db.Column(db.DateTime)
    appeal_decision = db.Column(db.Text)
    appeal_result = db.Column(db.String(20))
    
    payment_status = db.Column(db.String(20), default='pending')
    paid_at = db.Column(db.DateTime)
    payment_method = db.Column(db.String(50))
    payment_reference = db.Column(db.String(100))
    payment_proof = db.Column(db.String(256))
    
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    violation_type = db.relationship('DormViolationType', backref='violations', lazy=True)
    student = db.relationship('User', backref='violations', lazy=True, foreign_keys=[student_id])


class StudentViolationPoints(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, unique=True)
    
    total_points = db.Column(db.Integer, default=0)
    used_points = db.Column(db.Integer, default=0)
    remaining_points = db.Column(db.Integer, default=0)
    active_points = db.Column(db.Integer, default=0)
    
    warning_level = db.Column(db.String(20), default='none')
    last_warning_date = db.Column(db.Date)
    warning_count = db.Column(db.Integer, default=0)
    
    disciplinary_action = db.Column(db.String(100))
    disciplinary_action_date = db.Column(db.Date)
    
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    student = db.relationship('User', backref='violation_points', uselist=False, lazy=True, foreign_keys=[student_id])


class UtilityMeter(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    meter_code = db.Column(db.String(50), unique=True, nullable=False)
    meter_type = db.Column(db.String(20), nullable=False)
    
    building_id = db.Column(db.Integer, db.ForeignKey('building.id'))
    room_id = db.Column(db.Integer, db.ForeignKey('dorm_room.id'))
    floor = db.Column(db.Integer)
    
    meter_model = db.Column(db.String(100))
    serial_number = db.Column(db.String(100))
    installation_date = db.Column(db.Date)
    last_calibration_date = db.Column(db.Date)
    next_calibration_date = db.Column(db.Date)
    
    initial_reading = db.Column(db.Float, default=0)
    unit = db.Column(db.String(20), default='kWh')
    multiplier = db.Column(db.Float, default=1.0)
    
    status = db.Column(db.String(20), default='active')
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    building = db.relationship('Building', backref='utility_meters', lazy=True)
    room = db.relationship('DormRoom', backref='utility_meters', lazy=True)


class UtilityReading(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    meter_id = db.Column(db.Integer, db.ForeignKey('utility_meter.id'), nullable=False)
    
    building_id = db.Column(db.Integer, db.ForeignKey('building.id'))
    room_id = db.Column(db.Integer, db.ForeignKey('dorm_room.id'))
    
    reading_date = db.Column(db.Date, nullable=False)
    reading_value = db.Column(db.Float, default=0)
    previous_reading = db.Column(db.Float, default=0)
    consumption = db.Column(db.Float, default=0)
    
    reader_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    reading_method = db.Column(db.String(20), default='manual')
    reading_photo = db.Column(db.String(256))
    
    is_estimated = db.Column(db.Boolean, default=False)
    estimation_reason = db.Column(db.Text)
    
    is_verified = db.Column(db.Boolean, default=False)
    verified_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    verified_at = db.Column(db.DateTime)
    
    status = db.Column(db.String(20), default='pending')
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    meter = db.relationship('UtilityMeter', backref='readings', lazy=True)


class UtilityTariff(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    utility_type = db.Column(db.String(20), nullable=False)
    
    tariff_type = db.Column(db.String(20), default='flat')
    base_rate = db.Column(db.Float, default=0)
    tier1_rate = db.Column(db.Float, default=0)
    tier1_limit = db.Column(db.Float, default=0)
    tier2_rate = db.Column(db.Float, default=0)
    tier2_limit = db.Column(db.Float, default=0)
    tier3_rate = db.Column(db.Float, default=0)
    
    service_fee = db.Column(db.Float, default=0)
    tax_rate = db.Column(db.Float, default=0)
    
    effective_date = db.Column(db.Date)
    expiry_date = db.Column(db.Date)
    is_active = db.Column(db.Boolean, default=True)
    
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class UtilityBill(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    bill_code = db.Column(db.String(50), unique=True, nullable=False)
    bill_type = db.Column(db.String(20), nullable=False)
    
    building_id = db.Column(db.Integer, db.ForeignKey('building.id'))
    room_id = db.Column(db.Integer, db.ForeignKey('dorm_room.id'))
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    
    billing_period = db.Column(db.String(20))
    billing_month = db.Column(db.Date)
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    
    meter_id = db.Column(db.Integer, db.ForeignKey('utility_meter.id'))
    previous_reading_id = db.Column(db.Integer, db.ForeignKey('utility_reading.id'))
    current_reading_id = db.Column(db.Integer, db.ForeignKey('utility_reading.id'))
    
    previous_reading = db.Column(db.Float, default=0)
    current_reading = db.Column(db.Float, default=0)
    consumption = db.Column(db.Float, default=0)
    unit = db.Column(db.String(20), default='kWh')
    
    tariff_id = db.Column(db.Integer, db.ForeignKey('utility_tariff.id'))
    unit_price = db.Column(db.Float, default=0)
    consumption_charge = db.Column(db.Float, default=0)
    service_fee = db.Column(db.Float, default=0)
    tax_amount = db.Column(db.Float, default=0)
    discount_amount = db.Column(db.Float, default=0)
    total_amount = db.Column(db.Float, default=0)
    
    status = db.Column(db.String(20), default='pending')
    issued_date = db.Column(db.Date)
    due_date = db.Column(db.Date)
    
    payment_status = db.Column(db.String(20), default='pending')
    paid_at = db.Column(db.DateTime)
    payment_method = db.Column(db.String(50))
    payment_reference = db.Column(db.String(100))
    payment_proof = db.Column(db.String(256))
    
    is_verified = db.Column(db.Boolean, default=False)
    verified_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    verified_at = db.Column(db.DateTime)
    
    student_acknowledged = db.Column(db.Boolean, default=False)
    student_comments = db.Column(db.Text)
    
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    room = db.relationship('DormRoom', backref='utility_bills', lazy=True)
    student = db.relationship('User', backref='utility_bills', lazy=True, foreign_keys=[student_id])


class RoomUtilityAllocation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    room_id = db.Column(db.Integer, db.ForeignKey('dorm_room.id'), nullable=False)
    bill_id = db.Column(db.Integer, db.ForeignKey('utility_bill.id'), nullable=False)
    
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    resident_binding_id = db.Column(db.Integer, db.ForeignKey('resident_binding.id'))
    
    allocation_type = db.Column(db.String(20), default='equal')
    allocation_ratio = db.Column(db.Float, default=0)
    allocation_days = db.Column(db.Integer, default=0)
    
    total_amount = db.Column(db.Float, default=0)
    allocated_amount = db.Column(db.Float, default=0)
    
    status = db.Column(db.String(20), default='pending')
    payment_status = db.Column(db.String(20), default='pending')
    paid_at = db.Column(db.DateTime)
    
    student_acknowledged = db.Column(db.Boolean, default=False)
    student_comments = db.Column(db.Text)
    
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    room = db.relationship('DormRoom', backref='utility_allocations', lazy=True)
    student = db.relationship('User', backref='utility_allocations', lazy=True, foreign_keys=[student_id])
    bill = db.relationship('UtilityBill', backref='room_allocations', lazy=True)


class DormAssetStandard(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    building_id = db.Column(db.Integer, db.ForeignKey('building.id'))
    room_type = db.Column(db.String(50))
    
    asset_category_id = db.Column(db.Integer, db.ForeignKey('equipment_category.id'))
    asset_name = db.Column(db.String(100), nullable=False)
    asset_type = db.Column(db.String(50))
    
    quantity_per_room = db.Column(db.Integer, default=1)
    quantity_per_bed = db.Column(db.Integer, default=0)
    
    standard_model = db.Column(db.String(100))
    standard_value = db.Column(db.Float, default=0)
    expected_lifespan_years = db.Column(db.Integer, default=5)
    
    inspection_cycle_days = db.Column(db.Integer, default=365)
    maintenance_requirements = db.Column(db.Text)
    
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    building = db.relationship('Building', backref='asset_standards', lazy=True)
    category = db.relationship('EquipmentCategory', backref='asset_standards', lazy=True)
