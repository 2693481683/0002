from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime, date
from app import db
from app.damage import bp
from app.models import (
    DamageType, DamageClassification, DamageRecord, CompensationList, CompensationListItem,
    RepairRequest, RepairRequestExtension, Asset, User, DormRoom, Building,
    ResidentBinding, PersonalAssetBinding
)
from app.utils import role_required, generate_code, create_notification


@bp.route('/')
@bp.route('/damage_records')
@login_required
def damage_records():
    if current_user.is_admin():
        records = DamageRecord.query.order_by(DamageRecord.created_at.desc()).all()
    else:
        records = DamageRecord.query.filter_by(
            liable_student_id=current_user.id
        ).order_by(DamageRecord.created_at.desc()).all()
    
    classifications = DamageClassification.query.filter_by(is_active=True).all()
    class_dict = {c.id: c for c in classifications}
    
    return render_template(
        'damage/damage_records.html',
        title='损坏记录',
        records=records,
        class_dict=class_dict
    )


@bp.route('/classification/<int:id>/records')
@login_required
@role_required(['admin'])
def classification_records(id):
    classification = DamageClassification.query.get_or_404(id)
    
    if current_user.is_admin():
        records = DamageRecord.query.filter_by(
            damage_classification_id=id
        ).order_by(DamageRecord.created_at.desc()).all()
    else:
        records = DamageRecord.query.filter_by(
            damage_classification_id=id,
            liable_student_id=current_user.id
        ).order_by(DamageRecord.created_at.desc()).all()
    
    return render_template(
        'damage/damage_records.html',
        title=f'{classification.name}损坏记录',
        records=records,
        classification=classification
    )


@bp.route('/create', methods=['GET', 'POST'])
@login_required
def create_damage_record():
    if request.method == 'POST':
        asset_id = request.form.get('asset_id', type=int)
        room_id = request.form.get('room_id', type=int)
        repair_request_id = request.form.get('repair_request_id', type=int)
        
        damage_classification_id = request.form.get('damage_classification_id', type=int)
        damage_type_id = request.form.get('damage_type_id', type=int)
        
        damage_date = request.form.get('damage_date')
        damage_description = request.form.get('damage_description', '')
        damage_location = request.form.get('damage_location', '')
        damage_severity = request.form.get('damage_severity', 'minor')
        
        estimated_repair_cost = request.form.get('estimated_repair_cost', '0', type=float)
        compensation_amount = request.form.get('compensation_amount', '0', type=float)
        
        liable_student_id = request.form.get('liable_student_id', type=int)
        
        if not asset_id:
            flash('请选择资产', 'danger')
            return redirect(url_for('damage.create_damage_record'))
        
        classification = DamageClassification.query.get(damage_classification_id) if damage_classification_id else None
        
        is_student_liable = classification and classification.liability_type == 'student'
        
        if is_student_liable and not liable_student_id:
            flash('人为损坏/意外破损需要确认责任学生', 'danger')
            return redirect(url_for('damage.create_damage_record'))
        
        record_code = generate_code('DR')
        record = DamageRecord(
            record_code=record_code,
            asset_id=asset_id,
            room_id=room_id,
            repair_request_id=repair_request_id,
            damage_classification_id=damage_classification_id,
            damage_type_id=damage_type_id,
            liable_student_id=liable_student_id if is_student_liable else None,
            reporter_id=current_user.id,
            damage_date=datetime.strptime(damage_date, '%Y-%m-%d').date() if damage_date else date.today(),
            reported_date=date.today(),
            damage_description=damage_description,
            damage_location=damage_location,
            damage_severity=damage_severity,
            estimated_repair_cost=estimated_repair_cost,
            compensation_amount=compensation_amount if is_student_liable else 0,
            is_student_liable=is_student_liable,
            status='reported'
        )
        db.session.add(record)
        db.session.commit()
        
        if classification and classification.liability_type == 'student' and liable_student_id:
            student = User.query.get(liable_student_id)
            if student:
                create_notification(
                    user_id=student.id,
                    notification_type='damage_liability',
                    title='资产损坏责任通知',
                    message=f'您被确认为资产损坏责任人，类型: {classification.name}，赔偿金额: {compensation_amount}元',
                    related_id=record.id,
                    related_type='damage_record'
                )
        
        flash('损坏记录已创建', 'success')
        return redirect(url_for('damage.view_damage_record', id=record.id))
    
    assets = Asset.query.filter(Asset.status != 'scrapped').all()
    rooms = DormRoom.query.all()
    classifications = DamageClassification.query.filter_by(is_active=True).all()
    damage_types = DamageType.query.filter_by(is_active=True).all()
    
    return render_template(
        'damage/create_damage_record.html',
        title='创建损坏记录',
        assets=assets,
        rooms=rooms,
        classifications=classifications,
        damage_types=damage_types,
        today=date.today()
    )


@bp.route('/damage_record/<int:id>')
@login_required
def view_damage_record(id):
    record = DamageRecord.query.get_or_404(id)
    
    if not current_user.is_admin() and record.liable_student_id != current_user.id:
        flash('您没有权限查看此损坏记录', 'danger')
        return redirect(url_for('damage.damage_records'))
    
    asset = Asset.query.get(record.asset_id)
    room = DormRoom.query.get(record.room_id) if record.room_id else None
    building = Building.query.get(room.building_id) if room else None
    
    classification = DamageClassification.query.get(record.damage_classification_id) if record.damage_classification_id else None
    damage_type = DamageType.query.get(record.damage_type_id) if record.damage_type_id else None
    
    liable_student = User.query.get(record.liable_student_id) if record.liable_student_id else None
    reporter = User.query.get(record.reporter_id) if record.reporter_id else None
    
    repair_request = RepairRequest.query.get(record.repair_request_id) if record.repair_request_id else None
    
    return render_template(
        'damage/view_damage_record.html',
        title='损坏记录详情',
        record=record,
        asset=asset,
        room=room,
        building=building,
        classification=classification,
        damage_type=damage_type,
        liable_student=liable_student,
        reporter=reporter,
        repair_request=repair_request
    )


@bp.route('/damage_record/<int:id>/investigate', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def investigate_damage(id):
    record = DamageRecord.query.get_or_404(id)
    
    if record.investigation_status not in ['pending', 'in_progress']:
        flash('该损坏记录已完成调查', 'info')
        return redirect(url_for('damage.view_damage_record', id=id))
    
    if request.method == 'POST':
        action = request.form.get('action')
        investigation_notes = request.form.get('investigation_notes', '')
        is_student_liable = request.form.get('is_student_liable') == 'true'
        liable_student_id = request.form.get('liable_student_id', type=int)
        compensation_amount = request.form.get('compensation_amount', '0', type=float)
        
        if is_student_liable and not liable_student_id:
            flash('请确认责任学生', 'danger')
            return redirect(url_for('damage.investigate_damage', id=id))
        
        record.investigation_status = 'completed'
        record.investigated_by = current_user.id
        record.investigated_at = datetime.utcnow()
        record.investigation_notes = investigation_notes
        
        if action == 'confirm_liability':
            record.is_student_liable = is_student_liable
            record.liable_student_id = liable_student_id if is_student_liable else None
            record.liability_confirmed = is_student_liable
            record.liability_confirmed_by = current_user.id
            record.liability_confirmed_at = datetime.utcnow()
            record.compensation_amount = compensation_amount if is_student_liable else 0
            record.status = 'confirmed'
            
            if is_student_liable and compensation_amount > 0:
                list_code = generate_code('CL')
                comp_list = CompensationList(
                    list_code=list_code,
                    student_id=liable_student_id,
                    room_id=record.room_id,
                    total_amount=compensation_amount,
                    remaining_amount=compensation_amount,
                    status='pending',
                    generated_by=current_user.id,
                    issued_date=date.today()
                )
                db.session.add(comp_list)
                db.session.flush()
                
                comp_item = CompensationListItem(
                    compensation_list_id=comp_list.id,
                    damage_record_id=record.id,
                    asset_id=record.asset_id,
                    asset_name=Asset.query.get(record.asset_id).name if Asset.query.get(record.asset_id) else '未知',
                    asset_code=Asset.query.get(record.asset_id).asset_code if Asset.query.get(record.asset_id) else None,
                    damage_type=record.damage_description[:200] if record.damage_description else '资产损坏',
                    damage_description=record.damage_description,
                    compensation_amount=compensation_amount
                )
                db.session.add(comp_item)
                
                student = User.query.get(liable_student_id)
                if student:
                    create_notification(
                        user_id=student.id,
                        notification_type='damage_liability_confirmed',
                        title='损坏责任确认通知',
                        message=f'您的资产损坏责任已确认，赔偿金额: {compensation_amount}元',
                        related_id=comp_list.id,
                        related_type='compensation_list'
                    )
            
            flash('调查完成，责任已确认', 'success')
        elif action == 'no_liability':
            record.is_student_liable = False
            record.liable_student_id = None
            record.liability_confirmed = False
            record.liability_confirmed_by = current_user.id
            record.liability_confirmed_at = datetime.utcnow()
            record.compensation_amount = 0
            record.status = 'confirmed'
            
            flash('调查完成，无学生责任', 'success')
        
        db.session.commit()
        return redirect(url_for('damage.view_damage_record', id=id))
    
    asset = Asset.query.get(record.asset_id)
    
    room_bindings = []
    if record.room_id:
        room_bindings = ResidentBinding.query.filter_by(
            room_id=record.room_id,
            status='active'
        ).all()
    
    classifications = DamageClassification.query.filter_by(is_active=True).all()
    
    return render_template(
        'damage/investigate_damage.html',
        title='损坏调查',
        record=record,
        asset=asset,
        room_bindings=room_bindings,
        classifications=classifications
    )


@bp.route('/repair_request/<int:id>/classify', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def classify_repair(id):
    repair_request = RepairRequest.query.get_or_404(id)
    
    extension = RepairRequestExtension.query.filter_by(
        repair_request_id=id
    ).first()
    
    if request.method == 'POST':
        damage_classification_id = request.form.get('damage_classification_id', type=int)
        damage_type_id = request.form.get('damage_type_id', type=int)
        is_student_liable = request.form.get('is_student_liable') == 'true'
        liable_student_id = request.form.get('liable_student_id', type=int)
        estimated_compensation = request.form.get('estimated_compensation', '0', type=float)
        liability_description = request.form.get('liability_description', '')
        
        classification = DamageClassification.query.get(damage_classification_id) if damage_classification_id else None
        
        if not extension:
            extension = RepairRequestExtension(
                repair_request_id=id,
                damage_classification_id=damage_classification_id,
                damage_type_id=damage_type_id,
                is_student_liable=is_student_liable,
                liable_student_id=liable_student_id if is_student_liable else None,
                estimated_compensation=estimated_compensation if is_student_liable else 0,
                liability_description=liability_description,
                investigation_status='pending'
            )
            db.session.add(extension)
        else:
            extension.damage_classification_id = damage_classification_id
            extension.damage_type_id = damage_type_id
            extension.is_student_liable = is_student_liable
            extension.liable_student_id = liable_student_id if is_student_liable else None
            extension.estimated_compensation = estimated_compensation if is_student_liable else 0
            extension.liability_description = liability_description
        
        if classification:
            create_damage_record = request.form.get('create_damage_record') == 'true'
            if create_damage_record and classification.liability_type == 'student':
                record_code = generate_code('DR')
                record = DamageRecord(
                    record_code=record_code,
                    asset_id=repair_request.asset_id,
                    room_id=repair_request.room_id,
                    repair_request_id=id,
                    repair_request_extension_id=extension.id,
                    damage_classification_id=damage_classification_id,
                    damage_type_id=damage_type_id,
                    liable_student_id=liable_student_id if is_student_liable else None,
                    reporter_id=current_user.id,
                    damage_date=date.today(),
                    reported_date=date.today(),
                    damage_description=repair_request.description[:500] if repair_request.description else '',
                    damage_severity='medium',
                    estimated_repair_cost=repair_request.repair_cost if repair_request.repair_cost else 0,
                    compensation_amount=estimated_compensation if is_student_liable else 0,
                    is_student_liable=is_student_liable,
                    status='reported'
                )
                db.session.add(record)
        
        db.session.commit()
        
        if is_student_liable and liable_student_id:
            student = User.query.get(liable_student_id)
            if student:
                create_notification(
                    user_id=student.id,
                    notification_type='repair_classification',
                    title='报修责任分类通知',
                    message=f'报修 {repair_request.request_code} 被归类为 "{classification.name if classification else "未分类"}"，请关注后续调查',
                    related_id=id,
                    related_type='repair_request'
                )
        
        flash('报修分类已完成', 'success')
        return redirect(url_for('repair.view', id=id))
    
    classifications = DamageClassification.query.filter_by(is_active=True).all()
    damage_types = DamageType.query.filter_by(is_active=True).all()
    
    room_bindings = []
    if repair_request.room_id:
        room_bindings = ResidentBinding.query.filter_by(
            room_id=repair_request.room_id,
            status='active'
        ).all()
    
    return render_template(
        'damage/classify_repair.html',
        title='报修责任分类',
        repair_request=repair_request,
        extension=extension,
        classifications=classifications,
        damage_types=damage_types,
        room_bindings=room_bindings
    )


@bp.route('/damage_record/<int:id>/appeal', methods=['GET', 'POST'])
@login_required
@role_required(['student'])
def appeal_damage(id):
    record = DamageRecord.query.get_or_404(id)
    
    if record.liable_student_id != current_user.id:
        flash('您不是此损坏记录的责任人', 'danger')
        return redirect(url_for('damage.damage_records'))
    
    if record.appeal_status == 'submitted':
        flash('申诉已提交，请等待审核', 'info')
        return redirect(url_for('damage.view_damage_record', id=id))
    
    if request.method == 'POST':
        appeal_content = request.form.get('appeal_content', '')
        
        if not appeal_content:
            flash('请填写申诉理由', 'danger')
            return redirect(url_for('damage.appeal_damage', id=id))
        
        record.appeal_status = 'submitted'
        record.appeal_submitted_at = datetime.utcnow()
        record.appeal_content = appeal_content
        
        db.session.commit()
        
        admins = User.query.filter_by(role='admin').all()
        for admin in admins:
            create_notification(
                user_id=admin.id,
                notification_type='damage_appeal',
                title='损坏责任申诉',
                message=f'学生 {current_user.name} 对损坏记录 {record.record_code} 提出申诉，请及时处理',
                related_id=record.id,
                related_type='damage_record'
            )
        
        flash('申诉已提交，请等待审核', 'success')
        return redirect(url_for('damage.view_damage_record', id=id))
    
    return render_template(
        'damage/appeal_damage.html',
        title='责任申诉',
        record=record
    )


@bp.route('/damage_record/<int:id>/review_appeal', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def review_appeal(id):
    record = DamageRecord.query.get_or_404(id)
    
    if record.appeal_status != 'submitted':
        flash('无待审核的申诉', 'info')
        return redirect(url_for('damage.view_damage_record', id=id))
    
    if request.method == 'POST':
        decision = request.form.get('decision')
        appeal_decision = request.form.get('appeal_decision', '')
        
        record.appeal_status = decision
        record.appeal_reviewed_by = current_user.id
        record.appeal_reviewed_at = datetime.utcnow()
        record.appeal_result = decision
        record.appeal_decision = appeal_decision
        
        if decision == 'upheld':
            record.appeal_status = 'upheld'
            flash('申诉已驳回，维持原决定', 'success')
        elif decision == 'reversed':
            record.is_student_liable = False
            record.liable_student_id = None
            record.liability_confirmed = False
            record.appeal_status = 'reversed'
            flash('申诉已采纳，已解除学生责任', 'success')
        
        db.session.commit()
        
        student = User.query.get(record.liable_student_id)
        if student:
            result_msg = '申诉已驳回，维持原决定' if decision == 'upheld' else '申诉已采纳，已解除您的责任'
            create_notification(
                user_id=student.id,
                notification_type='appeal_result',
                title='申诉处理结果',
                message=f'您对损坏记录 {record.record_code} 的申诉已处理：{result_msg}',
                related_id=record.id,
                related_type='damage_record'
            )
        
        return redirect(url_for('damage.view_damage_record', id=id))
    
    return render_template(
        'damage/review_appeal.html',
        title='审核申诉',
        record=record
    )


@bp.route('/classifications')
@login_required
@role_required(['admin'])
def classifications():
    classifications = DamageClassification.query.order_by(DamageClassification.sort_order).all()
    return render_template(
        'damage/classifications.html',
        title='损坏分类管理',
        classifications=classifications
    )


@bp.route('/damage_types')
@login_required
@role_required(['admin'])
def damage_types():
    types = DamageType.query.order_by(DamageType.sort_order).all()
    return render_template(
        'damage/damage_types.html',
        title='损坏类型管理',
        damage_types=types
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
                'username': student.username,
                'bed_number': binding.bed_number
            })
    
    return jsonify({'students': students})


@bp.route('/get_classification_info/<int:id>')
@login_required
def get_classification_info(id):
    classification = DamageClassification.query.get_or_404(id)
    
    return jsonify({
        'id': classification.id,
        'name': classification.name,
        'liability_type': classification.liability_type,
        'description': classification.description
    })
