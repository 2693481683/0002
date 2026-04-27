from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from datetime import datetime
from app import db
from app.dormitory import bp
from app.forms import BuildingForm, DormRoomForm, DormAssignmentForm
from app.models import Building, DormRoom, DormAssignment, User, ExchangeRequest, Notification
from app.utils import role_required, generate_code, create_notification


@bp.route('/')
@bp.route('/buildings')
@login_required
def buildings():
    buildings = Building.query.order_by(Building.name).all()
    return render_template('dormitory/buildings.html', title='楼栋管理', buildings=buildings)


@bp.route('/building/create', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def building_create():
    form = BuildingForm()
    if form.validate_on_submit():
        building = Building(
            name=form.name.data,
            description=form.description.data,
            total_rooms=form.total_rooms.data or 0
        )
        db.session.add(building)
        db.session.commit()
        flash('楼栋已创建', 'success')
        return redirect(url_for('dormitory.buildings'))
    return render_template('dormitory/building_form.html', title='新增楼栋', form=form)


@bp.route('/building/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def building_edit(id):
    building = Building.query.get_or_404(id)
    form = BuildingForm(obj=building)
    if form.validate_on_submit():
        form.populate_obj(building)
        db.session.commit()
        flash('楼栋已更新', 'success')
        return redirect(url_for('dormitory.buildings'))
    return render_template('dormitory/building_form.html', title='编辑楼栋', form=form, building=building)


@bp.route('/building/<int:id>')
@login_required
def building_view(id):
    building = Building.query.get_or_404(id)
    rooms = DormRoom.query.filter_by(building_id=id).order_by(DormRoom.floor, DormRoom.room_number).all()
    
    room_stats = {
        'total': len(rooms),
        'available': sum(1 for r in rooms if r.status == 'available' and r.current_occupancy < r.capacity),
        'occupied': sum(1 for r in rooms if r.status == 'occupied' or r.current_occupancy >= r.capacity),
        'maintenance': sum(1 for r in rooms if r.status == 'maintenance')
    }
    
    return render_template(
        'dormitory/building_view.html',
        title='楼栋详情',
        building=building,
        rooms=rooms,
        room_stats=room_stats
    )


@bp.route('/room/create', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def room_create():
    form = DormRoomForm()
    if form.validate_on_submit():
        room = DormRoom(
            room_number=form.room_number.data,
            building_id=form.building_id.data,
            floor=form.floor.data,
            capacity=form.capacity.data,
            status=form.status.data
        )
        db.session.add(room)
        db.session.commit()
        flash('房间已创建', 'success')
        return redirect(url_for('dormitory.building_view', id=form.building_id.data))
    return render_template('dormitory/room_form.html', title='新增房间', form=form)


@bp.route('/room/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def room_edit(id):
    room = DormRoom.query.get_or_404(id)
    form = DormRoomForm(obj=room)
    if form.validate_on_submit():
        form.populate_obj(room)
        db.session.commit()
        flash('房间已更新', 'success')
        return redirect(url_for('dormitory.building_view', id=room.building_id))
    return render_template('dormitory/room_form.html', title='编辑房间', form=form, room=room)


@bp.route('/room/<int:id>')
@login_required
def room_view(id):
    room = DormRoom.query.get_or_404(id)
    building = Building.query.get(room.building_id)
    assignments = DormAssignment.query.filter_by(room_id=id, status='active').all()
    students = []
    for a in assignments:
        student = User.query.get(a.student_id)
        if student:
            students.append(student)
    
    return render_template(
        'dormitory/room_view.html',
        title='房间详情',
        room=room,
        building=building,
        students=students
    )


@bp.route('/assignments')
@login_required
@role_required(['admin'])
def assignments():
    assignments = DormAssignment.query.order_by(DormAssignment.created_at.desc()).all()
    return render_template('dormitory/assignments.html', title='宿舍分配记录', assignments=assignments)


@bp.route('/assign/create', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def assign_create():
    form = DormAssignmentForm()
    if form.validate_on_submit():
        room = DormRoom.query.get(form.room_id.data)
        if not room:
            flash('房间不存在', 'danger')
            return redirect(url_for('dormitory.assign_create'))
        
        if room.current_occupancy >= room.capacity:
            flash('该房间已满员', 'danger')
            return redirect(url_for('dormitory.assign_create'))
        
        existing = DormAssignment.query.filter_by(
            student_id=form.student_id.data,
            status='active'
        ).first()
        if existing:
            flash('该学生已分配宿舍', 'warning')
            return redirect(url_for('dormitory.assign_create'))
        
        assignment = DormAssignment(
            student_id=form.student_id.data,
            room_id=form.room_id.data,
            check_in_date=form.check_in_date.data or datetime.now().date(),
            status='active'
        )
        db.session.add(assignment)
        
        room.current_occupancy += 1
        if room.current_occupancy >= room.capacity:
            room.status = 'occupied'
        
        db.session.commit()
        
        student = User.query.get(form.student_id.data)
        if student:
            create_notification(
                user_id=student.id,
                notification_type='dorm_assignment',
                title='宿舍分配通知',
                message=f'您已被分配到 {room.building.name} {room.room_number} 房间',
                related_id=assignment.id,
                related_type='dorm_assignment'
            )
        
        flash('宿舍分配成功', 'success')
        return redirect(url_for('dormitory.assignments'))
    return render_template('dormitory/assign_form.html', title='分配宿舍', form=form)


@bp.route('/assign/<int:id>/cancel', methods=['POST'])
@login_required
@role_required(['admin'])
def assign_cancel(id):
    assignment = DormAssignment.query.get_or_404(id)
    
    if assignment.status != 'active':
        flash('该分配已取消', 'warning')
        return redirect(url_for('dormitory.assignments'))
    
    assignment.status = 'cancelled'
    assignment.check_out_date = datetime.now().date()
    
    room = DormRoom.query.get(assignment.room_id)
    if room:
        room.current_occupancy = max(0, room.current_occupancy - 1)
        if room.current_occupancy < room.capacity:
            room.status = 'available'
    
    db.session.commit()
    
    student = User.query.get(assignment.student_id)
    if student:
        create_notification(
            user_id=student.id,
            notification_type='dorm_change',
            title='宿舍分配变更',
            message=f'您的宿舍分配已取消',
            related_id=assignment.id,
            related_type='dorm_assignment'
        )
    
    flash('宿舍分配已取消', 'info')
    return redirect(url_for('dormitory.assignments'))


@bp.route('/exchange/requests')
@login_required
def exchange_requests():
    if current_user.is_admin():
        requests = ExchangeRequest.query.order_by(ExchangeRequest.created_at.desc()).all()
    else:
        requests = ExchangeRequest.query.filter_by(
            requester_id=current_user.id
        ).order_by(ExchangeRequest.created_at.desc()).all()
    return render_template('dormitory/exchange_requests.html', title='调宿申请列表', requests=requests)


@bp.route('/exchange/create', methods=['GET', 'POST'])
@login_required
def exchange_create():
    if request.method == 'POST':
        current_room_id = request.form.get('current_room_id', type=int)
        target_room_id = request.form.get('target_room_id', type=int)
        reason = request.form.get('reason', '')
        
        if not current_room_id or not target_room_id:
            flash('请选择当前房间和目标房间', 'danger')
            return redirect(url_for('dormitory.exchange_create'))
        
        if current_room_id == target_room_id:
            flash('目标房间不能与当前房间相同', 'danger')
            return redirect(url_for('dormitory.exchange_create'))
        
        current_assignment = DormAssignment.query.filter_by(
            student_id=current_user.id,
            room_id=current_room_id,
            status='active'
        ).first()
        
        if not current_assignment:
            flash('您没有分配到该房间', 'danger')
            return redirect(url_for('dormitory.exchange_create'))
        
        target_room = DormRoom.query.get(target_room_id)
        if not target_room or target_room.current_occupancy >= target_room.capacity:
            flash('目标房间已满或不存在', 'danger')
            return redirect(url_for('dormitory.exchange_create'))
        
        exchange_code = generate_code('ER')
        exchange_request = ExchangeRequest(
            request_code=exchange_code,
            requester_id=current_user.id,
            current_room_id=current_room_id,
            target_room_id=target_room_id,
            reason=reason,
            status='pending'
        )
        db.session.add(exchange_request)
        db.session.commit()
        
        admins = User.query.filter_by(role='admin').all()
        for admin in admins:
            create_notification(
                user_id=admin.id,
                notification_type='exchange_request',
                title='新调宿申请',
                message=f'用户 {current_user.name} 申请调宿',
                related_id=exchange_request.id,
                related_type='exchange_request'
            )
        
        flash('调宿申请已提交', 'success')
        return redirect(url_for('dormitory.exchange_requests'))
    
    current_assignments = DormAssignment.query.filter_by(
        student_id=current_user.id,
        status='active'
    ).all()
    
    available_rooms = DormRoom.query.filter(
        DormRoom.status == 'available',
        DormRoom.current_occupancy < DormRoom.capacity
    ).all()
    
    return render_template(
        'dormitory/exchange_form.html',
        title='申请调宿',
        current_assignments=current_assignments,
        available_rooms=available_rooms
    )


@bp.route('/exchange/<int:id>/approve', methods=['POST'])
@login_required
@role_required(['admin'])
def exchange_approve(id):
    exchange_request = ExchangeRequest.query.get_or_404(id)
    action = request.form.get('action')
    comment = request.form.get('comment', '')
    
    if exchange_request.status != 'pending':
        flash('该申请状态不允许审批', 'warning')
        return redirect(url_for('dormitory.exchange_requests'))
    
    if action == 'approve':
        current_room = DormRoom.query.get(exchange_request.current_room_id)
        target_room = DormRoom.query.get(exchange_request.target_room_id)
        
        old_assignment = DormAssignment.query.filter_by(
            student_id=exchange_request.requester_id,
            room_id=exchange_request.current_room_id,
            status='active'
        ).first()
        
        if old_assignment:
            old_assignment.status = 'cancelled'
            old_assignment.check_out_date = datetime.now().date()
            
            if current_room:
                current_room.current_occupancy = max(0, current_room.current_occupancy - 1)
                if current_room.current_occupancy < current_room.capacity:
                    current_room.status = 'available'
        
        new_assignment = DormAssignment(
            student_id=exchange_request.requester_id,
            room_id=exchange_request.target_room_id,
            check_in_date=datetime.now().date(),
            status='active'
        )
        db.session.add(new_assignment)
        
        if target_room:
            target_room.current_occupancy += 1
            if target_room.current_occupancy >= target_room.capacity:
                target_room.status = 'occupied'
        
        exchange_request.status = 'approved'
        exchange_request.approver_id = current_user.id
        exchange_request.approval_comment = comment
        exchange_request.exchange_date = datetime.now().date()
        
        create_notification(
            user_id=exchange_request.requester_id,
            notification_type='exchange_response',
            title='调宿申请已批准',
            message=f'您的调宿申请 {exchange_request.request_code} 已批准，请按时办理入住',
            related_id=exchange_request.id,
            related_type='exchange_request'
        )
        
        db.session.commit()
        flash('调宿申请已批准', 'success')
    else:
        exchange_request.status = 'rejected'
        exchange_request.approver_id = current_user.id
        exchange_request.approval_comment = comment
        
        create_notification(
            user_id=exchange_request.requester_id,
            notification_type='exchange_response',
            title='调宿申请已拒绝',
            message=f'您的调宿申请 {exchange_request.request_code} 已拒绝: {comment}',
            related_id=exchange_request.id,
            related_type='exchange_request'
        )
        
        db.session.commit()
        flash('调宿申请已拒绝', 'danger')
    
    return redirect(url_for('dormitory.exchange_requests'))
