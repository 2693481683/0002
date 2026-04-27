from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime
from app import db
from app.notification import bp
from app.models import Notification
from app.utils import check_expiring_borrows, check_inspections_due


@bp.route('/')
@bp.route('/list')
@login_required
def list():
    is_read = request.args.get('is_read', type=bool)
    type_filter = request.args.get('type')
    
    query = Notification.query.filter_by(user_id=current_user.id)
    
    if is_read is not None:
        query = query.filter_by(is_read=is_read)
    if type_filter:
        query = query.filter_by(type=type_filter)
    
    notifications = query.order_by(Notification.created_at.desc()).all()
    
    unread_count = Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).count()
    
    return render_template(
        'notification/list.html',
        title='消息通知',
        notifications=notifications,
        unread_count=unread_count,
        type_filter=type_filter,
        is_read=is_read
    )


@bp.route('/<int:id>')
@login_required
def view(id):
    notification = Notification.query.get_or_404(id)
    
    if notification.user_id != current_user.id:
        flash('您没有权限查看此通知', 'danger')
        return redirect(url_for('notification.list'))
    
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = datetime.utcnow()
        db.session.commit()
    
    return render_template(
        'notification/view.html',
        title='通知详情',
        notification=notification
    )


@bp.route('/mark_read/<int:id>', methods=['POST'])
@login_required
def mark_read(id):
    notification = Notification.query.get_or_404(id)
    
    if notification.user_id != current_user.id:
        return jsonify({'success': False, 'message': '无权限'}), 403
    
    notification.is_read = True
    notification.read_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({'success': True})


@bp.route('/mark_all_read', methods=['POST'])
@login_required
def mark_all_read():
    notifications = Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).all()
    
    for notification in notifications:
        notification.is_read = True
        notification.read_at = datetime.utcnow()
    
    db.session.commit()
    
    flash('所有消息已标记为已读', 'success')
    return redirect(url_for('notification.list'))


@bp.route('/unread_count')
@login_required
def unread_count():
    count = Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).count()
    return jsonify({'count': count})


@bp.route('/check_and_send_reminders')
@login_required
def check_and_send_reminders():
    if not current_user.is_admin():
        flash('只有管理员可以发送提醒', 'danger')
        return redirect(url_for('main.index'))
    
    expiring_borrows = check_expiring_borrows()
    for borrow in expiring_borrows:
        from app.models import User, Asset
        user = User.query.get(borrow.requester_id)
        asset = Asset.query.get(borrow.asset_id)
        if user and asset:
            existing = Notification.query.filter_by(
                user_id=user.id,
                type='borrow_expiring',
                related_id=borrow.id,
                is_read=False
            ).first()
            
            if not existing:
                notification = Notification(
                    user_id=user.id,
                    type='borrow_expiring',
                    title='借用即将到期提醒',
                    message=f'您借用的 {asset.name} 即将于 {borrow.expected_return_date} 到期，请及时归还',
                    related_id=borrow.id,
                    related_type='borrow_request',
                    deadline=borrow.expected_return_date
                )
                db.session.add(notification)
    
    inspections_due = check_inspections_due()
    for asset in inspections_due:
        from app.models import User
        admins = User.query.filter_by(role='admin').all()
        for admin in admins:
            existing = Notification.query.filter_by(
                user_id=admin.id,
                type='inspection_due',
                related_id=asset.id,
                is_read=False
            ).first()
            
            if not existing:
                notification = Notification(
                    user_id=admin.id,
                    type='inspection_due',
                    title='巡检即将到期提醒',
                    message=f'资产 {asset.name} ({asset.asset_code}) 巡检日期 {asset.next_inspection_date} 即将到期',
                    related_id=asset.id,
                    related_type='asset',
                    deadline=asset.next_inspection_date
                )
                db.session.add(notification)
    
    db.session.commit()
    
    flash(f'已检查并发送提醒：{len(expiring_borrows)} 条借用到期提醒，{len(inspections_due)} 条巡检到期提醒', 'success')
    return redirect(url_for('notification.list'))


@bp.route('/delete/<int:id>', methods=['POST'])
@login_required
def delete(id):
    notification = Notification.query.get_or_404(id)
    
    if notification.user_id != current_user.id:
        flash('您没有权限删除此通知', 'danger')
        return redirect(url_for('notification.list'))
    
    db.session.delete(notification)
    db.session.commit()
    
    flash('通知已删除', 'success')
    return redirect(url_for('notification.list'))


@bp.route('/types')
@login_required
def notification_types():
    types = db.session.query(Notification.type).distinct().all()
    type_list = [t[0] for t in types]
    return jsonify({'types': type_list})
