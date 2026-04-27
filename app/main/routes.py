from flask import render_template
from flask_login import login_required, current_user
from datetime import datetime
from app.main import bp
from app.models import Asset, RepairRequest, PurchaseRequest, Notification, Budget, Building, User
from app.utils import get_unread_notifications, check_expiring_borrows, check_inspections_due


@bp.route('/')
@bp.route('/index')
@login_required
def index():
    stats = {}
    
    if current_user.is_admin():
        stats['total_assets'] = Asset.query.count()
        stats['normal_assets'] = Asset.query.filter_by(status='normal').count()
        stats['repairing_assets'] = Asset.query.filter_by(status='maintenance').count()
        stats['pending_repairs'] = RepairRequest.query.filter(
            RepairRequest.status.in_(['pending', 'assigned'])
        ).count()
        stats['pending_purchases'] = PurchaseRequest.query.filter(
            PurchaseRequest.status.in_(['pending', 'pending_level2'])
        ).count()
        stats['total_users'] = User.query.count()
        stats['total_buildings'] = Building.query.count()
        
    elif current_user.is_student():
        stats['my_repairs'] = RepairRequest.query.filter_by(
            student_id=current_user.id
        ).count()
        stats['pending_repairs'] = RepairRequest.query.filter_by(
            student_id=current_user.id,
            status='pending'
        ).count()
        
    elif current_user.is_repairer():
        stats['assigned_repairs'] = RepairRequest.query.filter_by(
            repairer_id=current_user.id,
            status='assigned'
        ).count()
        stats['in_progress_repairs'] = RepairRequest.query.filter_by(
            repairer_id=current_user.id,
            status='in_progress'
        ).count()
    
    unread_count = Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).count()
    
    recent_notifications = Notification.query.filter_by(
        user_id=current_user.id
    ).order_by(Notification.created_at.desc()).limit(5).all()
    
    return render_template(
        'main/index.html',
        title='首页',
        stats=stats,
        unread_count=unread_count,
        recent_notifications=recent_notifications,
        datetime=datetime
    )


@bp.route('/dashboard')
@login_required
def dashboard():
    return index()
