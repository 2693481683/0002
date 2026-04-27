from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime, date, time
from app import db
from app.violation import bp
from app.models import (
    DormViolationType, DormViolation, StudentViolationPoints,
    User, DormRoom, Building, ResidentBinding
)
from app.utils import role_required, generate_code, create_notification


@bp.route('/')
@bp.route('/list')
@login_required
def list():
    if current_user.is_admin():
        violations = DormViolation.query.order_by(DormViolation.created_at.desc()).all()
    else:
        violations = DormViolation.query.filter_by(
            student_id=current_user.id
        ).order_by(DormViolation.created_at.desc()).all()
    
    violation_types = DormViolationType.query.filter_by(is_active=True).all()
    type_dict = {t.id: t for t in violation_types}
    
    return render_template(
        'violation/list.html',
        title='宿舍违规记录',
        violations=violations,
        type_dict=type_dict
    )


@bp.route('/types')
@login_required
@role_required(['admin'])
def violation_types():
    types = DormViolationType.query.order_by(DormViolationType.sort_order).all()
    return render_template(
        'violation/types.html',
        title='违规类型管理',
        violation_types=types
    )


@bp.route('/type/create', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def type_create():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        code = request.form.get('code', '').strip().upper()
        category = request.form.get('category', '')
        description = request.form.get('description', '')
        default_penalty = request.form.get('default_penalty', '0', type=float)
        default_points = request.form.get('default_points', '0', type=int)
        severity = request.form.get('severity', 'minor')
        requires_evidence = request.form.get('requires_evidence') == 'true'
        sort_order = request.form.get('sort_order', '0', type=int)
        
        if not name or not code:
            flash('请填写违规类型名称和代码', 'danger')
            return redirect(url_for('violation.type_create'))
        
        existing = DormViolationType.query.filter_by(code=code).first()
        if existing:
            flash('违规类型代码已存在', 'danger')
            return redirect(url_for('violation.type_create'))
        
        violation_type = DormViolationType(
            name=name,
            code=code,
            category=category,
            description=description,
            default_penalty=default_penalty,
            default_points=default_points,
            severity=severity,
            requires_evidence=requires_evidence,
            sort_order=sort_order,
            is_active=True
        )
        db.session.add(violation_type)
        db.session.commit()
        
        flash('违规类型已创建', 'success')
        return redirect(url_for('violation.violation_types'))
    
    return render_template(
        'violation/type_form.html',
        title='新增违规类型'
    )


@bp.route('/type/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def type_edit(id):
    violation_type = DormViolationType.query.get_or_404(id)
    
    if request.method == 'POST':
        violation_type.name = request.form.get('name', '').strip()
        violation_type.category = request.form.get('category', '')
        violation_type.description = request.form.get('description', '')
        violation_type.default_penalty = request.form.get('default_penalty', '0', type=float)
        violation_type.default_points = request.form.get('default_points', '0', type=int)
        violation_type.severity = request.form.get('severity', 'minor')
        violation_type.requires_evidence = request.form.get('requires_evidence') == 'true'
        violation_type.sort_order = request.form.get('sort_order', '0', type=int)
        violation_type.is_active = request.form.get('is_active') == 'true'
        
        db.session.commit()
        flash('违规类型已更新', 'success')
        return redirect(url_for('violation.violation_types'))
    
    return render_template(
        'violation/type_form.html',
        title='编辑违规类型',
        violation_type=violation_type
    )


@bp.route('/create', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def create():
    if request.method == 'POST':
        violation_type_id = request.form.get('violation_type_id', type=int)
        student_id = request.form.get('student_id', type=int)
        room_id = request.form.get('room_id', type=int)
        building_id = request.form.get('building_id', type=int)
        
        violation_date_str = request.form.get('violation_date')
        violation_time_str = request.form.get('violation_time')
        violation_description = request.form.get('violation_description', '')
        violation_location = request.form.get('violation_location', '')
        
        evidence_photos = request.form.get('evidence_photos', '')
        witness_statement = request.form.get('witness_statement', '')
        witness_contact = request.form.get('witness_contact', '')
        
        penalty_amount = request.form.get('penalty_amount', '0', type=float)
        penalty_points = request.form.get('penalty_points', '0', type=int)
        penalty_description = request.form.get('penalty_description', '')
        
        if not violation_type_id or not student_id:
            flash('请选择违规类型和学生', 'danger')
            return redirect(url_for('violation.create'))
        
        violation_type = DormViolationType.query.get(violation_type_id)
        if not violation_type:
            flash('违规类型不存在', 'danger')
            return redirect(url_for('violation.create'))
        
        violation_code = generate_code('DV')
        
        try:
            violation_date = datetime.strptime(violation_date_str, '%Y-%m-%d').date() if violation_date_str else date.today()
        except ValueError:
            violation_date = date.today()
        
        try:
            violation_time = datetime.strptime(violation_time_str, '%H:%M').time() if violation_time_str else None
        except ValueError:
            violation_time = None
        
        violation = DormViolation(
            violation_code=violation_code,
            violation_type_id=violation_type_id,
            student_id=student_id,
            room_id=room_id,
            building_id=building_id,
            reporter_id=current_user.id,
            reporter_type='admin',
            violation_date=violation_date,
            violation_time=violation_time,
            reported_date=date.today(),
            violation_description=violation_description,
            violation_location=violation_location,
            evidence_photos=evidence_photos,
            witness_statement=witness_statement,
            witness_contact=witness_contact,
            penalty_amount=penalty_amount if penalty_amount > 0 else violation_type.default_penalty,
            penalty_points=penalty_points if penalty_points > 0 else violation_type.default_points,
            penalty_description=penalty_description,
            status='reported',
            investigation_status='pending'
        )
        db.session.add(violation)
        db.session.flush()
        
        if violation.penalty_points > 0:
            points_record = StudentViolationPoints.query.filter_by(
                student_id=student_id
            ).first()
            
            if not points_record:
                points_record = StudentViolationPoints(
                    student_id=student_id,
                    total_points=0,
                    used_points=0,
                    remaining_points=0,
                    active_points=0
                )
                db.session.add(points_record)
            
            points_record.total_points += violation.penalty_points
            points_record.active_points += violation.penalty_points
            
            if points_record.active_points >= 10:
                points_record.warning_level = 'critical'
            elif points_record.active_points >= 5:
                points_record.warning_level = 'warning'
        
        db.session.commit()
        
        student = User.query.get(student_id)
        if student:
            create_notification(
                user_id=student.id,
                notification_type='dorm_violation',
                title='宿舍违规通知',
                message=f'您被记录了宿舍违规: {violation_type.name}，扣分: {violation.penalty_points}分，罚款: {violation.penalty_amount}元',
                related_id=violation.id,
                related_type='dorm_violation'
            )
        
        flash('违规记录已创建', 'success')
        return redirect(url_for('violation.view', id=violation.id))
    
    violation_types = DormViolationType.query.filter_by(is_active=True).all()
    buildings = Building.query.all()
    
    return render_template(
        'violation/form.html',
        title='记录违规',
        violation_types=violation_types,
        buildings=buildings,
        today=date.today()
    )


@bp.route('/<int:id>')
@login_required
def view(id):
    violation = DormViolation.query.get_or_404(id)
    
    if not current_user.is_admin() and violation.student_id != current_user.id:
        flash('您没有权限查看此违规记录', 'danger')
        return redirect(url_for('violation.list'))
    
    violation_type = DormViolationType.query.get(violation.violation_type_id)
    student = User.query.get(violation.student_id)
    reporter = User.query.get(violation.reporter_id) if violation.reporter_id else None
    room = DormRoom.query.get(violation.room_id) if violation.room_id else None
    building = Building.query.get(violation.building_id) if violation.building_id else None
    
    points_record = StudentViolationPoints.query.filter_by(
        student_id=violation.student_id
    ).first()
    
    return render_template(
        'violation/view.html',
        title='违规记录详情',
        violation=violation,
        violation_type=violation_type,
        student=student,
        reporter=reporter,
        room=room,
        building=building,
        points_record=points_record
    )


@bp.route('/<int:id>/investigate', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def investigate(id):
    violation = DormViolation.query.get_or_404(id)
    
    if violation.investigation_status not in ['pending', 'in_progress']:
        flash('该违规记录已完成调查', 'info')
        return redirect(url_for('violation.view', id=id))
    
    if request.method == 'POST':
        action = request.form.get('action')
        investigation_notes = request.form.get('investigation_notes', '')
        is_penalty_confirmed = request.form.get('is_penalty_confirmed') == 'true'
        penalty_amount = request.form.get('penalty_amount', str(violation.penalty_amount), type=float)
        penalty_points = request.form.get('penalty_points', str(violation.penalty_points), type=int)
        
        violation.investigation_status = 'completed'
        violation.investigated_by = current_user.id
        violation.investigated_at = datetime.utcnow()
        violation.investigation_notes = investigation_notes
        
        if action == 'confirm':
            violation.is_penalty_confirmed = is_penalty_confirmed
            violation.confirmed_by = current_user.id
            violation.confirmed_at = datetime.utcnow()
            violation.penalty_amount = penalty_amount
            violation.penalty_points = penalty_points
            violation.status = 'confirmed'
            
            db.session.flush()
            
            if penalty_points > 0:
                points_record = StudentViolationPoints.query.filter_by(
                    student_id=violation.student_id
                ).first()
                
                if points_record:
                    old_points = StudentViolationPoints.query.filter_by(
                        student_id=violation.student_id
                    ).with_entities(StudentViolationPoints.active_points).first()
                    
                    if old_points:
                        points_diff = penalty_points - violation.penalty_points
                        points_record.active_points += points_diff
                        points_record.total_points += points_diff
                        
                        if points_record.active_points >= 10:
                            points_record.warning_level = 'critical'
                        elif points_record.active_points >= 5:
                            points_record.warning_level = 'warning'
            
            flash('调查完成，处罚已确认', 'success')
        elif action == 'cancel':
            violation.status = 'cancelled'
            violation.is_penalty_confirmed = False
            
            if violation.penalty_points > 0:
                points_record = StudentViolationPoints.query.filter_by(
                    student_id=violation.student_id
                ).first()
                
                if points_record:
                    points_record.active_points = max(0, points_record.active_points - violation.penalty_points)
                    
                    if points_record.active_points >= 10:
                        points_record.warning_level = 'critical'
                    elif points_record.active_points >= 5:
                        points_record.warning_level = 'warning'
                    else:
                        points_record.warning_level = 'none'
            
            flash('违规记录已取消', 'info')
        
        db.session.commit()
        
        student = User.query.get(violation.student_id)
        if student:
            if action == 'confirm':
                create_notification(
                    user_id=student.id,
                    notification_type='violation_confirmed',
                    title='违规处罚确认',
                    message=f'您的违规记录已确认，处罚: 扣{penalty_points}分，罚款{penalty_amount}元',
                    related_id=violation.id,
                    related_type='dorm_violation'
                )
            else:
                create_notification(
                    user_id=student.id,
                    notification_type='violation_cancelled',
                    title='违规记录已取消',
                    message=f'您的违规记录 {violation.violation_code} 已被取消',
                    related_id=violation.id,
                    related_type='dorm_violation'
                )
        
        return redirect(url_for('violation.view', id=id))
    
    violation_type = DormViolationType.query.get(violation.violation_type_id)
    
    return render_template(
        'violation/investigate.html',
        title='违规调查',
        violation=violation,
        violation_type=violation_type
    )


@bp.route('/<int:id>/appeal', methods=['GET', 'POST'])
@login_required
@role_required(['student'])
def appeal(id):
    violation = DormViolation.query.get_or_404(id)
    
    if violation.student_id != current_user.id:
        flash('您不是此违规记录的当事人', 'danger')
        return redirect(url_for('violation.list'))
    
    if violation.appeal_status == 'submitted':
        flash('申诉已提交，请等待审核', 'info')
        return redirect(url_for('violation.view', id=id))
    
    if request.method == 'POST':
        appeal_content = request.form.get('appeal_content', '')
        
        if not appeal_content:
            flash('请填写申诉理由', 'danger')
            return redirect(url_for('violation.appeal', id=id))
        
        violation.appeal_status = 'submitted'
        violation.appeal_submitted_at = datetime.utcnow()
        violation.appeal_content = appeal_content
        
        db.session.commit()
        
        admins = User.query.filter_by(role='admin').all()
        for admin in admins:
            create_notification(
                user_id=admin.id,
                notification_type='violation_appeal',
                title='违规申诉待审核',
                message=f'学生 {current_user.name} 对违规记录 {violation.violation_code} 提出申诉，请及时处理',
                related_id=violation.id,
                related_type='dorm_violation'
            )
        
        flash('申诉已提交，请等待审核', 'success')
        return redirect(url_for('violation.view', id=id))
    
    return render_template(
        'violation/appeal.html',
        title='违规申诉',
        violation=violation
    )


@bp.route('/<int:id>/review_appeal', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def review_appeal(id):
    violation = DormViolation.query.get_or_404(id)
    
    if violation.appeal_status != 'submitted':
        flash('无待审核的申诉', 'info')
        return redirect(url_for('violation.view', id=id))
    
    if request.method == 'POST':
        decision = request.form.get('decision')
        appeal_decision = request.form.get('appeal_decision', '')
        
        violation.appeal_status = decision
        violation.appeal_reviewed_by = current_user.id
        violation.appeal_reviewed_at = datetime.utcnow()
        violation.appeal_result = decision
        violation.appeal_decision = appeal_decision
        
        if decision == 'upheld':
            violation.appeal_status = 'upheld'
            flash('申诉已驳回，维持原决定', 'success')
        elif decision == 'reversed':
            violation.status = 'cancelled'
            violation.is_penalty_confirmed = False
            violation.appeal_status = 'reversed'
            
            if violation.penalty_points > 0:
                points_record = StudentViolationPoints.query.filter_by(
                    student_id=violation.student_id
                ).first()
                
                if points_record:
                    points_record.active_points = max(0, points_record.active_points - violation.penalty_points)
                    
                    if points_record.active_points >= 10:
                        points_record.warning_level = 'critical'
                    elif points_record.active_points >= 5:
                        points_record.warning_level = 'warning'
                    else:
                        points_record.warning_level = 'none'
            
            flash('申诉已采纳，已取消违规记录', 'success')
        
        db.session.commit()
        
        student = User.query.get(violation.student_id)
        if student:
            result_msg = '申诉已驳回，维持原决定' if decision == 'upheld' else '申诉已采纳，已取消违规记录'
            create_notification(
                user_id=student.id,
                notification_type='appeal_result',
                title='违规申诉处理结果',
                message=f'您对违规记录 {violation.violation_code} 的申诉已处理：{result_msg}',
                related_id=violation.id,
                related_type='dorm_violation'
            )
        
        return redirect(url_for('violation.view', id=id))
    
    return render_template(
        'violation/review_appeal.html',
        title='审核申诉',
        violation=violation
    )


@bp.route('/points_records')
@login_required
@role_required(['admin'])
def points_records():
    records = StudentViolationPoints.query.order_by(StudentViolationPoints.active_points.desc()).all()
    
    result = []
    for record in records:
        student = User.query.get(record.student_id)
        result.append({
            'record': record,
            'student': student
        })
    
    return render_template(
        'violation/points_records.html',
        title='违规扣分记录',
        records=result
    )


@bp.route('/my_points')
@login_required
@role_required(['student'])
def my_points():
    record = StudentViolationPoints.query.filter_by(
        student_id=current_user.id
    ).first()
    
    violations = DormViolation.query.filter_by(
        student_id=current_user.id
    ).order_by(DormViolation.created_at.desc()).all()
    
    violation_types = DormViolationType.query.filter_by(is_active=True).all()
    type_dict = {t.id: t for t in violation_types}
    
    return render_template(
        'violation/my_points.html',
        title='我的违规扣分',
        record=record,
        violations=violations,
        type_dict=type_dict
    )


@bp.route('/get_students_by_room/<int:room_id>')
@login_required
def get_students_by_room(room_id):
    bindings = ResidentBinding.query.filter_by(
        room_id=room_id,
        status='active'
    ).all()
    
    students = []
    for binding in bindings:
        student = User.query.get(binding.student_id)
        if student:
            students.append({
                'id': student.id,
                'name': student.name,
                'username': student.username
            })
    
    return jsonify({'students': students})
