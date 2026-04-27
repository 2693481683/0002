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
