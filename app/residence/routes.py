from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime, date
from app import db
from app.residence import bp
from app.models import (
    ResidentBinding, PersonalAssetBinding, RoomAsset, DormRoom, Building, 
    User, Asset, EquipmentCategory, CheckOutVerification, CheckOutVerificationItem,
    DamageType, DamageClassification, DamageRecord, CompensationList, CompensationListItem,
    DormAssetStandard
)
from app.utils import role_required, generate_code, create_notification


@bp.route('/')
@bp.route('/list')
@login_required
def list():
    if current_user.is_admin():
        bindings = ResidentBinding.query.order_by(ResidentBinding.created_at.desc()).all()
    else:
        bindings = ResidentBinding.query.filter_by(
            student_id=current_user.id
        ).order_by(ResidentBinding.created_at.desc()).all()
    
    buildings = Building.query.all()
    building_dict = {b.id: b for b in buildings}
    
    return render_template(
        'residence/list.html',
        title='住宿管理',
        bindings=bindings,
        building_dict=building_dict
    )


@bp.route('/my_info')
@login_required
@role_required(['student'])
def my_info():
    current_binding = ResidentBinding.query.filter_by(
        student_id=current_user.id,
        status='active'
    ).first()
    
    if current_binding:
        room = DormRoom.query.get(current_binding.room_id)
        building = Building.query.get(room.building_id) if room else None
        
        personal_assets = PersonalAssetBinding.query.filter_by(
            resident_binding_id=current_binding.id,
            binding_status='bound'
        ).all()
        
        room_assets = RoomAsset.query.filter_by(
            room_id=current_binding.room_id
        ).all()
        
        return render_template(
            'residence/my_info.html',
            title='我的住宿信息',
            binding=current_binding,
            room=room,
            building=building,
            personal_assets=personal_assets,
            room_assets=room_assets
        )
    else:
        return render_template(
            'residence/my_info.html',
            title='我的住宿信息',
            binding=None,
            room=None,
            building=None
        )


@bp.route('/check_in', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def check_in():
    if request.method == 'POST':
        student_id = request.form.get('student_id', type=int)
        room_id = request.form.get('room_id', type=int)
        bed_number = request.form.get('bed_number', type=int)
        check_in_date = request.form.get('check_in_date')
        
        if not student_id or not room_id:
            flash('请选择学生和房间', 'danger')
            return redirect(url_for('residence.check_in'))
        
        existing_binding = ResidentBinding.query.filter_by(
            student_id=student_id,
            status='active'
        ).first()
        
        if existing_binding:
            flash('该学生已有有效住宿绑定', 'warning')
            return redirect(url_for('residence.view', id=existing_binding.id))
        
        room = DormRoom.query.get(room_id)
        if not room:
            flash('房间不存在', 'danger')
            return redirect(url_for('residence.check_in'))
        
        if room.current_occupancy >= room.capacity:
            flash('该房间已满员', 'danger')
            return redirect(url_for('residence.check_in'))
        
        binding = ResidentBinding(
            student_id=student_id,
            room_id=room_id,
            bed_number=bed_number,
            check_in_date=datetime.strptime(check_in_date, '%Y-%m-%d').date() if check_in_date else date.today(),
            status='active',
            is_verified=False
        )
        db.session.add(binding)
        db.session.flush()
        
        room.current_occupancy += 1
        if room.current_occupancy >= room.capacity:
            room.status = 'occupied'
        
        student = User.query.get(student_id)
        
        standards = DormAssetStandard.query.filter_by(
            is_active=True
        ).all()
        
        for standard in standards:
            if standard.quantity_per_room > 0 or standard.quantity_per_bed > 0:
                quantity = standard.quantity_per_room if standard.quantity_per_room > 0 else standard.quantity_per_bed
                
                assets = Asset.query.filter(
                    Asset.building_id == room.building_id,
                    Asset.status == 'normal'
                ).limit(quantity).all()
                
                for asset in assets:
                    personal_binding = PersonalAssetBinding(
                        resident_binding_id=binding.id,
                        asset_id=asset.id,
                        student_id=student_id,
                        room_id=room_id,
                        binding_date=date.today(),
                        binding_status='bound',
                        initial_condition=asset.condition
                    )
                    db.session.add(personal_binding)
        
        db.session.commit()
        
        if student:
            create_notification(
                user_id=student.id,
                notification_type='check_in',
                title='入住绑定成功',
                message=f'您已成功入住 {room.building.name if room.building else ""} {room.room_number} 房间',
                related_id=binding.id,
                related_type='resident_binding'
            )
        
        flash('入住绑定成功', 'success')
        return redirect(url_for('residence.view', id=binding.id))
    
    students = User.query.filter_by(role='student').all()
    available_rooms = DormRoom.query.filter(
        DormRoom.current_occupancy < DormRoom.capacity,
        DormRoom.status == 'available'
    ).all()
    
    return render_template(
        'residence/check_in.html',
        title='办理入住',
        students=students,
        available_rooms=available_rooms,
        today=date.today()
    )


@bp.route('/<int:id>')
@login_required
def view(id):
    binding = ResidentBinding.query.get_or_404(id)
    
    if not current_user.is_admin() and binding.student_id != current_user.id:
        flash('您没有权限查看此住宿绑定', 'danger')
        return redirect(url_for('residence.my_info'))
    
    student = User.query.get(binding.student_id)
    room = DormRoom.query.get(binding.room_id)
    building = Building.query.get(room.building_id) if room else None
    
    personal_assets = PersonalAssetBinding.query.filter_by(
        resident_binding_id=binding.id
    ).all()
    
    verifications = CheckOutVerification.query.filter_by(
        resident_binding_id=binding.id
    ).order_by(CheckOutVerification.created_at.desc()).all()
    
    return render_template(
        'residence/view.html',
        title='住宿绑定详情',
        binding=binding,
        student=student,
        room=room,
        building=building,
        personal_assets=personal_assets,
        verifications=verifications
    )


@bp.route('/<int:id>/verify_assets', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def verify_assets(id):
    binding = ResidentBinding.query.get_or_404(id)
    
    if binding.is_verified:
        flash('该住宿绑定资产已核验完成', 'info')
        return redirect(url_for('residence.view', id=id))
    
    if request.method == 'POST':
        asset_ids = request.form.getlist('asset_ids')
        conditions = request.form.getlist('conditions')
        notes_list = request.form.getlist('notes')
        
        for i, asset_id in enumerate(asset_ids):
            asset_binding = PersonalAssetBinding.query.filter_by(
                resident_binding_id=binding.id,
                asset_id=asset_id
            ).first()
            
            if asset_binding and i < len(conditions):
                asset_binding.initial_condition = conditions[i]
                if i < len(notes_list):
                    asset_binding.notes = notes_list[i]
        
        binding.is_verified = True
        binding.verified_by = current_user.id
        binding.verified_at = datetime.utcnow()
        
        db.session.commit()
        
        flash('资产核验完成，绑定已生效', 'success')
        return redirect(url_for('residence.view', id=id))
    
    personal_assets = PersonalAssetBinding.query.filter_by(
        resident_binding_id=binding.id,
        binding_status='bound'
    ).all()
    
    room_assets = RoomAsset.query.filter_by(
        room_id=binding.room_id
    ).all()
    
    return render_template(
        'residence/verify_assets.html',
        title='资产核验',
        binding=binding,
        personal_assets=personal_assets,
        room_assets=room_assets
    )


@bp.route('/<int:id>/check_out', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def check_out(id):
    binding = ResidentBinding.query.get_or_404(id)
    
    if binding.status != 'active':
        flash('该住宿绑定已不在有效状态', 'warning')
        return redirect(url_for('residence.view', id=id))
    
    if request.method == 'POST':
        action = request.form.get('action')
        
        if action == 'create_verification':
            verification_code = generate_code('COV')
            verification = CheckOutVerification(
                verification_code=verification_code,
                resident_binding_id=binding.id,
                student_id=binding.student_id,
                room_id=binding.room_id,
                status='pending'
            )
            db.session.add(verification)
            db.session.flush()
            
            personal_assets = PersonalAssetBinding.query.filter_by(
                resident_binding_id=binding.id,
                binding_status='bound'
            ).all()
            
            verification.total_assets_count = len(personal_assets)
            
            for asset_binding in personal_assets:
                item = CheckOutVerificationItem(
                    verification_id=verification.id,
                    personal_asset_binding_id=asset_binding.id,
                    asset_id=asset_binding.asset_id,
                    asset_name=Asset.query.get(asset_binding.asset_id).name if Asset.query.get(asset_binding.asset_id) else '未知',
                    asset_code=Asset.query.get(asset_binding.asset_id).asset_code if Asset.query.get(asset_binding.asset_id) else None,
                    initial_condition=asset_binding.initial_condition,
                    is_found=True,
                    is_intact=True,
                    has_damage=False
                )
                db.session.add(item)
            
            db.session.commit()
            
            student = User.query.get(binding.student_id)
            if student:
                create_notification(
                    user_id=student.id,
                    notification_type='check_out_verification',
                    title='退宿资产核验通知',
                    message='您的退宿申请已受理，请配合管理人员完成资产核验',
                    related_id=verification.id,
                    related_type='checkout_verification'
                )
            
            flash('退宿核验已创建', 'success')
            return redirect(url_for('residence.verification_view', id=verification.id))
    
    room = DormRoom.query.get(binding.room_id)
    building = Building.query.get(room.building_id) if room else None
    personal_assets = PersonalAssetBinding.query.filter_by(
        resident_binding_id=binding.id,
        binding_status='bound'
    ).all()
    
    return render_template(
        'residence/check_out.html',
        title='办理退宿',
        binding=binding,
        room=room,
        building=building,
        personal_assets=personal_assets
    )


@bp.route('/verification/<int:id>')
@login_required
def verification_view(id):
    verification = CheckOutVerification.query.get_or_404(id)
    binding = ResidentBinding.query.get(verification.resident_binding_id)
    student = User.query.get(verification.student_id)
    room = DormRoom.query.get(verification.room_id)
    building = Building.query.get(room.building_id) if room else None
    
    items = CheckOutVerificationItem.query.filter_by(
        verification_id=id
    ).all()
    
    return render_template(
        'residence/verification_view.html',
        title='退宿核验详情',
        verification=verification,
        binding=binding,
        student=student,
        room=room,
        building=building,
        items=items
    )


@bp.route('/verification/<int:id>/process', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def verification_process(id):
    verification = CheckOutVerification.query.get_or_404(id)
    
    if verification.status != 'pending':
        flash('该核验已处理', 'info')
        return redirect(url_for('residence.verification_view', id=id))
    
    if request.method == 'POST':
        item_ids = request.form.getlist('item_ids')
        
        intact_count = 0
        damaged_count = 0
        missing_count = 0
        total_compensation = 0
        
        for item_id in item_ids:
            item = CheckOutVerificationItem.query.get(item_id)
            if item:
                is_found = request.form.get(f'found_{item_id}') == 'true'
                actual_condition = request.form.get(f'condition_{item_id}')
                damage_description = request.form.get(f'damage_{item_id}')
                compensation_str = request.form.get(f'compensation_{item_id}', '0')
                
                try:
                    compensation = float(compensation_str) if compensation_str else 0
                except ValueError:
                    compensation = 0
                
                item.is_found = is_found
                item.actual_condition = actual_condition
                item.damage_description = damage_description
                item.compensation_amount = compensation
                
                if not is_found:
                    missing_count += 1
                    item.has_damage = True
                    item.is_intact = False
                elif actual_condition and actual_condition != item.initial_condition:
                    damaged_count += 1
                    item.has_damage = True
                    item.is_intact = False
                else:
                    intact_count += 1
                    item.is_intact = True
                    item.has_damage = False
                
                total_compensation += compensation
        
        verification.intact_count = intact_count
        verification.damaged_count = damaged_count
        verification.missing_count = missing_count
        verification.has_damage_issue = damaged_count > 0
        verification.has_missing_issue = missing_count > 0
        verification.total_compensation = total_compensation
        
        if damaged_count > 0 or missing_count > 0:
            verification.status = 'has_issue'
        else:
            verification.status = 'verified'
        
        verification.verifier_id = current_user.id
        verification.verification_date = date.today()
        
        db.session.commit()
        
        if total_compensation > 0:
            list_code = generate_code('CL')
            comp_list = CompensationList(
                list_code=list_code,
                student_id=verification.student_id,
                room_id=verification.room_id,
                total_amount=total_compensation,
                remaining_amount=total_compensation,
                status='pending',
                generated_by=current_user.id,
                issued_date=date.today()
            )
            db.session.add(comp_list)
            db.session.flush()
            
            items = CheckOutVerificationItem.query.filter_by(
                verification_id=verification.id
            ).all()
            
            for item in items:
                if item.compensation_amount > 0:
                    comp_item = CompensationListItem(
                        compensation_list_id=comp_list.id,
                        checkout_verification_item_id=item.id,
                        asset_id=item.asset_id,
                        asset_name=item.asset_name,
                        asset_code=item.asset_code,
                        damage_type='退宿核验',
                        damage_description=item.damage_description if item.damage_description else '资产损坏/丢失',
                        compensation_amount=item.compensation_amount
                    )
                    db.session.add(comp_item)
            
            db.session.commit()
        
        student = User.query.get(verification.student_id)
        if student:
            create_notification(
                user_id=student.id,
                notification_type='verification_result',
                title='退宿核验结果',
                message=f'退宿核验完成: {intact_count}项完好, {damaged_count}项损坏, {missing_count}项丢失。赔偿金额: {total_compensation}元',
                related_id=verification.id,
                related_type='checkout_verification'
            )
        
        if verification.status == 'verified':
            binding = ResidentBinding.query.get(verification.resident_binding_id)
            if binding:
                binding.status = 'checked_out'
                binding.actual_check_out_date = date.today()
                
                room = DormRoom.query.get(binding.room_id)
                if room:
                    room.current_occupancy = max(0, room.current_occupancy - 1)
                    if room.current_occupancy < room.capacity:
                        room.status = 'available'
                
                personal_assets = PersonalAssetBinding.query.filter_by(
                    resident_binding_id=binding.id,
                    binding_status='bound'
                ).all()
                
                for pa in personal_assets:
                    pa.binding_status = 'unbound'
                    pa.unbinding_date = date.today()
                
                db.session.commit()
            
            flash('退宿核验完成，退宿手续已办理', 'success')
        else:
            flash('核验完成，存在资产问题，需处理赔偿后完成退宿', 'warning')
        
        return redirect(url_for('residence.verification_view', id=id))
    
    items = CheckOutVerificationItem.query.filter_by(
        verification_id=id
    ).all()
    
    return render_template(
        'residence/verification_process.html',
        title='处理退宿核验',
        verification=verification,
        items=items
    )


@bp.route('/verification/<int:id>/complete_checkout', methods=['POST'])
@login_required
@role_required(['admin'])
def complete_checkout(id):
    verification = CheckOutVerification.query.get_or_404(id)
    
    if verification.status == 'completed':
        flash('退宿已完成', 'info')
        return redirect(url_for('residence.verification_view', id=id))
    
    if verification.total_compensation > 0 and not verification.is_compensation_paid:
        flash('赔偿金额未支付，无法完成退宿', 'danger')
        return redirect(url_for('residence.verification_view', id=id))
    
    verification.status = 'completed'
    db.session.flush()
    
    binding = ResidentBinding.query.get(verification.resident_binding_id)
    if binding and binding.status == 'active':
        binding.status = 'checked_out'
        binding.actual_check_out_date = date.today()
        
        room = DormRoom.query.get(binding.room_id)
        if room:
            room.current_occupancy = max(0, room.current_occupancy - 1)
            if room.current_occupancy < room.capacity:
                room.status = 'available'
        
        personal_assets = PersonalAssetBinding.query.filter_by(
            resident_binding_id=binding.id,
            binding_status='bound'
        ).all()
        
        for pa in personal_assets:
            pa.binding_status = 'unbound'
            pa.unbinding_date = date.today()
    
    db.session.commit()
    
    student = User.query.get(verification.student_id)
    if student:
        create_notification(
            user_id=student.id,
            notification_type='check_out_complete',
            title='退宿完成',
            message='您的退宿手续已完成，感谢您的配合',
            related_id=verification.id,
            related_type='checkout_verification'
        )
    
    flash('退宿手续已完成', 'success')
    return redirect(url_for('residence.verification_view', id=id))


@bp.route('/compensation_lists')
@login_required
@role_required(['admin'])
def compensation_lists():
    lists = CompensationList.query.order_by(CompensationList.created_at.desc()).all()
    return render_template(
        'residence/compensation_lists.html',
        title='赔偿清单',
        compensation_lists=lists
    )


@bp.route('/compensation_list/<int:id>')
@login_required
def compensation_list_view(id):
    comp_list = CompensationList.query.get_or_404(id)
    
    if not current_user.is_admin() and comp_list.student_id != current_user.id:
        flash('您没有权限查看此赔偿清单', 'danger')
        return redirect(url_for('residence.my_info'))
    
    student = User.query.get(comp_list.student_id)
    room = DormRoom.query.get(comp_list.room_id)
    items = CompensationListItem.query.filter_by(
        compensation_list_id=id
    ).all()
    
    return render_template(
        'residence/compensation_list_view.html',
        title='赔偿清单详情',
        comp_list=comp_list,
        student=student,
        room=room,
        items=items
    )


@bp.route('/compensation_list/<int:id>/pay', methods=['POST'])
@login_required
@role_required(['admin'])
def pay_compensation(id):
    comp_list = CompensationList.query.get_or_404(id)
    
    if comp_list.status == 'paid':
        flash('赔偿已支付', 'info')
        return redirect(url_for('residence.compensation_list_view', id=id))
    
    payment_method = request.form.get('payment_method', 'cash')
    payment_reference = request.form.get('payment_reference', '')
    
    comp_list.payment_status = 'paid'
    comp_list.status = 'paid'
    comp_list.paid_amount = comp_list.total_amount
    comp_list.remaining_amount = 0
    comp_list.paid_date = date.today()
    comp_list.payment_method = payment_method
    comp_list.payment_reference = payment_reference
    
    verification = CheckOutVerification.query.filter_by(
        verification_code=comp_list.list_code
    ).first()
    
    if verification:
        verification.is_compensation_paid = True
        verification.paid_at = datetime.utcnow()
    
    db.session.commit()
    
    flash('赔偿已确认支付', 'success')
    return redirect(url_for('residence.compensation_list_view', id=id))


@bp.route('/binding/<int:id>/add_asset', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def add_personal_asset(id):
    binding = ResidentBinding.query.get_or_404(id)
    
    if request.method == 'POST':
        asset_id = request.form.get('asset_id', type=int)
        condition = request.form.get('condition', 'good')
        notes = request.form.get('notes', '')
        
        if not asset_id:
            flash('请选择资产', 'danger')
            return redirect(url_for('residence.add_personal_asset', id=id))
        
        existing = PersonalAssetBinding.query.filter_by(
            resident_binding_id=id,
            asset_id=asset_id,
            binding_status='bound'
        ).first()
        
        if existing:
            flash('该资产已绑定', 'warning')
            return redirect(url_for('residence.view', id=id))
        
        personal_binding = PersonalAssetBinding(
            resident_binding_id=id,
            asset_id=asset_id,
            student_id=binding.student_id,
            room_id=binding.room_id,
            binding_date=date.today(),
            binding_status='bound',
            initial_condition=condition,
            notes=notes
        )
        db.session.add(personal_binding)
        db.session.commit()
        
        flash('资产绑定成功', 'success')
        return redirect(url_for('residence.view', id=id))
    
    bound_asset_ids = db.session.query(PersonalAssetBinding.asset_id).filter_by(
        resident_binding_id=id,
        binding_status='bound'
    ).all()
    bound_asset_ids = [aid[0] for aid in bound_asset_ids]
    
    available_assets = Asset.query.filter(
        Asset.status == 'normal',
        ~Asset.id.in_(bound_asset_ids)
    ).all()
    
    return render_template(
        'residence/add_personal_asset.html',
        title='绑定个人资产',
        binding=binding,
        available_assets=available_assets
    )
