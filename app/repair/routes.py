from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from datetime import datetime
from app import db
from app.repair import bp
from app.forms import RepairRequestForm
from app.models import RepairRequest, User, Asset, DormRoom, Notification, ApprovalHistory
from app.utils import role_required, generate_code, create_notification


@bp.route('/')
@bp.route('/list')
@login_required
def list():
    status_filter = request.args.get('status', 'all')
    
    if current_user.is_admin():
        query = RepairRequest.query
    elif current_user.is_student():
        query = RepairRequest.query.filter_by(student_id=current_user.id)
    elif current_user.is_repairer():
        query = RepairRequest.query.filter_by(repairer_id=current_user.id)
    else:
        query = RepairRequest.query.filter_by(student_id=current_user.id)
    
    if status_filter != 'all':
        query = query.filter_by(status=status_filter)
    
    requests = query.order_by(RepairRequest.created_at.desc()).all()
    return render_template('repair/list.html', title='报修列表', requests=requests, status_filter=status_filter)


@bp.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    form = RepairRequestForm()
    
    if form.validate_on_submit():
        request_code = generate_code('RR')
        repair_request = RepairRequest(
            request_code=request_code,
            student_id=current_user.id,
            asset_id=form.asset_id.data or None,
            room_id=form.room_id.data or None,
            title=form.title.data,
            description=form.description.data,
            urgency=form.urgency.data,
            status='pending'
        )
        
        if form.asset_id.data:
            asset = Asset.query.get(form.asset_id.data)
            if asset:
                repair_request.building_id = asset.building_id
                if asset.room_id:
                    repair_request.room_id = asset.room_id
        
        db.session.add(repair_request)
        db.session.commit()
        
        admins = User.query.filter_by(role='admin').all()
        for admin in admins:
            create_notification(
                user_id=admin.id,
                notification_type='repair_request',
                title='新报修申请',
                message=f'报修申请 {repair_request.request_code} 待处理，紧急程度: {repair_request.urgency}',
                related_id=repair_request.id,
                related_type='repair_request'
            )
        
        flash('报修申请已提交', 'success')
        return redirect(url_for('repair.view', id=repair_request.id))
    
    return render_template('repair/create.html', title='提交报修', form=form)


@bp.route('/<int:id>')
@login_required
def view(id):
    repair_request = RepairRequest.query.get_or_404(id)
    
    if not current_user.is_admin() and repair_request.student_id != current_user.id and repair_request.repairer_id != current_user.id:
        flash('您没有权限查看此报修', 'danger')
        return redirect(url_for('repair.list'))
    
    return render_template('repair/view.html', title='报修详情', request=repair_request)


@bp.route('/<int:id>/assign', methods=['POST'])
@login_required
@role_required(['admin'])
def assign(id):
    repair_request = RepairRequest.query.get_or_404(id)
    repairer_id = request.form.get('repairer_id')
    
    if repair_request.status != 'pending':
        flash('只有待处理的报修可以分配', 'warning')
        return redirect(url_for('repair.view', id=id))
    
    repairer = User.query.get(repairer_id)
    if not repairer or repairer.role != 'repairer':
        flash('请选择有效的维修人员', 'danger')
        return redirect(url_for('repair.view', id=id))
    
    repair_request.repairer_id = repairer_id
    repair_request.status = 'assigned'
    repair_request.assigned_at = datetime.utcnow()
    db.session.commit()
    
    create_notification(
        user_id=repairer_id,
        notification_type='repair_assigned',
        title='新维修任务分配',
        message=f'您被分配了新的维修任务: {repair_request.request_code}',
        related_id=repair_request.id,
        related_type='repair_request'
    )
    
    create_notification(
        user_id=repair_request.student_id,
        notification_type='repair_update',
        title='报修已分配维修人员',
        message=f'您的报修 {repair_request.request_code} 已分配给维修人员 {repairer.name}',
        related_id=repair_request.id,
        related_type='repair_request'
    )
    
    flash('报修已分配给维修人员', 'success')
    return redirect(url_for('repair.view', id=id))


@bp.route('/<int:id>/start', methods=['POST'])
@login_required
@role_required(['repairer'])
def start(id):
    repair_request = RepairRequest.query.get_or_404(id)
    
    if repair_request.repairer_id != current_user.id:
        flash('您不是此报修的维修人员', 'danger')
        return redirect(url_for('repair.list'))
    
    if repair_request.status != 'assigned':
        flash('只有已分配的报修可以开始维修', 'warning')
        return redirect(url_for('repair.view', id=id))
    
    repair_request.status = 'in_progress'
    repair_request.started_at = datetime.utcnow()
    db.session.commit()
    
    create_notification(
        user_id=repair_request.student_id,
        notification_type='repair_update',
        title='维修已开始',
        message=f'您的报修 {repair_request.request_code} 维修人员已开始维修',
        related_id=repair_request.id,
        related_type='repair_request'
    )
    
    flash('已开始维修', 'success')
    return redirect(url_for('repair.view', id=id))


@bp.route('/<int:id>/complete', methods=['GET', 'POST'])
@login_required
@role_required(['repairer'])
def complete(id):
    repair_request = RepairRequest.query.get_or_404(id)
    
    if repair_request.repairer_id != current_user.id:
        flash('您不是此报修的维修人员', 'danger')
        return redirect(url_for('repair.list'))
    
    if repair_request.status != 'in_progress':
        flash('只有进行中的报修可以完成', 'warning')
        return redirect(url_for('repair.view', id=id))
    
    if request.method == 'POST':
        repair_description = request.form.get('repair_description', '')
        repair_cost = request.form.get('repair_cost', 0, type=float)
        
        repair_request.status = 'completed'
        repair_request.completed_at = datetime.utcnow()
        repair_request.repair_description = repair_description
        repair_request.repair_cost = repair_cost
        
        if repair_request.asset_id:
            asset = Asset.query.get(repair_request.asset_id)
            if asset:
                asset.repair_count += 1
                asset.last_repair_date = datetime.now().date()
                asset.status = 'normal'
        
        db.session.commit()
        
        create_notification(
            user_id=repair_request.student_id,
            notification_type='repair_completed',
            title='维修已完成',
            message=f'您的报修 {repair_request.request_code} 已完成维修，请评价',
            related_id=repair_request.id,
            related_type='repair_request'
        )
        
        flash('维修已完成', 'success')
        return redirect(url_for('repair.view', id=id))
    
    return render_template('repair/complete.html', title='完成维修', request=repair_request)


@bp.route('/<int:id>/rate', methods=['POST'])
@login_required
def rate(id):
    repair_request = RepairRequest.query.get_or_404(id)
    
    if repair_request.student_id != current_user.id:
        flash('您不是此报修的申请人', 'danger')
        return redirect(url_for('repair.list'))
    
    if repair_request.status != 'completed':
        flash('只有已完成的报修可以评价', 'warning')
        return redirect(url_for('repair.view', id=id))
    
    rating = request.form.get('rating', type=int)
    feedback = request.form.get('feedback', '')
    
    if rating and 1 <= rating <= 5:
        repair_request.rating = rating
        repair_request.feedback = feedback
        db.session.commit()
        flash('评价已提交', 'success')
    else:
        flash('请选择有效的评分', 'danger')
    
    return redirect(url_for('repair.view', id=id))


@bp.route('/<int:id>/cancel', methods=['POST'])
@login_required
def cancel(id):
    repair_request = RepairRequest.query.get_or_404(id)
    
    if repair_request.student_id != current_user.id and not current_user.is_admin():
        flash('您没有权限取消此报修', 'danger')
        return redirect(url_for('repair.list'))
    
    if repair_request.status not in ['pending', 'assigned']:
        flash('该报修状态不允许取消', 'warning')
        return redirect(url_for('repair.view', id=id))
    
    repair_request.status = 'cancelled'
    db.session.commit()
    flash('报修已取消', 'info')
    return redirect(url_for('repair.list'))
