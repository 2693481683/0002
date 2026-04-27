from datetime import datetime, timedelta
from functools import wraps
from flask import abort, flash, redirect, url_for
from flask_login import current_user
from app import db
from app.models import Notification, User, Budget, Asset, Inspection, BorrowRequest

def role_required(roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                flash('请先登录', 'warning')
                return redirect(url_for('auth.login'))
            if current_user.role not in roles:
                flash('您没有权限访问此页面', 'danger')
                abort(403)
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def generate_code(prefix, date_format='%Y%m%d', seq_length=4):
    today = datetime.now().strftime(date_format)
    return f"{prefix}{today}{'0' * seq_length}"


def create_notification(user_id, notification_type, title, message, related_id=None, related_type=None, deadline=None):
    notification = Notification(
        user_id=user_id,
        type=notification_type,
        title=title,
        message=message,
        related_id=related_id,
        related_type=related_type,
        deadline=deadline
    )
    db.session.add(notification)
    db.session.commit()
    return notification


def check_budget_available(building_id, year, amount):
    budget = Budget.query.filter_by(building_id=building_id, year=year).first()
    if not budget:
        return False, None
    remaining = budget.total_budget - budget.used_budget
    if amount > remaining:
        return False, budget
    return True, budget


def check_over_budget_warning(building_id, year):
    budget = Budget.query.filter_by(building_id=building_id, year=year).first()
    if not budget:
        return False, 0
    usage_ratio = budget.used_budget / budget.total_budget if budget.total_budget > 0 else 0
    if usage_ratio >= budget.warning_threshold:
        return True, usage_ratio
    return False, usage_ratio


def get_unread_notifications(user_id):
    return Notification.query.filter_by(user_id=user_id, is_read=False).all()


def get_pending_approvals(user_id):
    from app.models import PurchaseRequest, RepairRequest, ScrapRequest, BorrowRequest, ExchangeRequest
    
    pending_list = []
    
    if User.query.get(user_id).is_admin():
        purchase_pending = PurchaseRequest.query.filter(
            PurchaseRequest.status.in_(['pending', 'pending_level2'])
        ).all()
        for pr in purchase_pending:
            pending_list.append({
                'type': 'purchase',
                'id': pr.id,
                'title': pr.title,
                'status': pr.status,
                'created_at': pr.created_at
            })
    
    return pending_list


def generate_next_inspection_date(asset_id):
    asset = Asset.query.get(asset_id)
    if not asset:
        return None
    if asset.category and asset.category.inspection_cycle_days:
        cycle_days = asset.category.inspection_cycle_days
    else:
        cycle_days = 365
    if asset.last_inspection_date:
        return asset.last_inspection_date + timedelta(days=cycle_days)
    else:
        return datetime.now().date() + timedelta(days=cycle_days)


def check_expiring_borrows():
    from datetime import date
    today = date.today()
    expiring = BorrowRequest.query.filter(
        BorrowRequest.status == 'approved',
        BorrowRequest.expected_return_date <= today + timedelta(days=3),
        BorrowRequest.actual_return_date == None
    ).all()
    return expiring


def check_inspections_due():
    from datetime import date
    today = date.today()
    due_assets = Asset.query.filter(
        Asset.next_inspection_date <= today + timedelta(days=7),
        Asset.status != 'scrapped'
    ).all()
    return due_assets


def calculate_asset_depreciation(asset):
    if not asset.purchase_date or not asset.purchase_price:
        return asset.purchase_price
    
    if asset.category and asset.category.expected_lifespan_years:
        lifespan_years = asset.category.expected_lifespan_years
    else:
        lifespan_years = 5
    
    purchase_date = asset.purchase_date
    today = datetime.now().date()
    years_used = (today - purchase_date).days / 365.0
    
    if years_used >= lifespan_years:
        return asset.purchase_price * 0.05
    
    depreciation_rate = 1 / lifespan_years
    current_value = asset.purchase_price * (1 - depreciation_rate * years_used)
    
    return max(current_value, asset.purchase_price * 0.05)


def calculate_asset_depreciation_detail(original_value, purchase_date, rule=None):
    today = datetime.now().date()
    
    if isinstance(purchase_date, str):
        try:
            purchase_date = datetime.strptime(purchase_date, '%Y-%m-%d').date()
        except ValueError:
            purchase_date = today
    
    days_used = (today - purchase_date).days
    usage_months = days_used // 30
    usage_days = days_used
    
    if rule:
        depreciation_method = getattr(rule, 'depreciation_method', 'straight_line')
        useful_life_months = getattr(rule, 'useful_life_months', 60)
        residual_value_rate = getattr(rule, 'residual_value_rate', 0.05)
    else:
        depreciation_method = 'straight_line'
        useful_life_months = 60
        residual_value_rate = 0.05
    
    residual_value = original_value * residual_value_rate
    depreciable_amount = original_value - residual_value
    
    if depreciation_method == 'straight_line':
        if useful_life_months > 0:
            monthly_depreciation = depreciable_amount / useful_life_months
        else:
            monthly_depreciation = 0
        
        if usage_months >= useful_life_months:
            accumulated_depreciation = depreciable_amount
            current_value = residual_value
        else:
            accumulated_depreciation = monthly_depreciation * usage_months
            current_value = original_value - accumulated_depreciation
    else:
        monthly_depreciation = 0
        accumulated_depreciation = 0
        current_value = original_value
    
    return {
        'original_value': original_value,
        'residual_value': residual_value,
        'depreciable_amount': depreciable_amount,
        'useful_life_months': useful_life_months,
        'usage_months': usage_months,
        'usage_days': usage_days,
        'monthly_depreciation': round(monthly_depreciation, 2),
        'accumulated_depreciation': round(accumulated_depreciation, 2),
        'current_value': round(max(current_value, residual_value), 2),
        'depreciation_method': depreciation_method,
        'residual_value_rate': residual_value_rate
    }
