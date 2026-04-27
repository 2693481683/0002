from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime, date, timedelta
from calendar import monthrange
from app import db
from app.utility import bp
from app.models import (
    UtilityMeter, UtilityReading, UtilityTariff, UtilityBill, RoomUtilityAllocation,
    Building, DormRoom, User, ResidentBinding
)
from app.utils import role_required, generate_code, create_notification


@bp.route('/')
@bp.route('/meters')
@login_required
@role_required(['admin'])
def meters():
    meters = UtilityMeter.query.order_by(UtilityMeter.created_at.desc()).all()
    
    building_dict = {b.id: b for b in Building.query.all()}
    room_dict = {r.id: r for r in DormRoom.query.all()}
    
    return render_template(
        'utility/meters.html',
        title='水电表管理',
        meters=meters,
        building_dict=building_dict,
        room_dict=room_dict
    )


@bp.route('/meter/create', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def meter_create():
    if request.method == 'POST':
        meter_code = request.form.get('meter_code', '').strip().upper()
        meter_type = request.form.get('meter_type', '')
        building_id = request.form.get('building_id', type=int)
        room_id = request.form.get('room_id', type=int)
        
        installation_date = request.form.get('installation_date')
        initial_reading = request.form.get('initial_reading', '0', type=float)
        location = request.form.get('location', '')
        notes = request.form.get('notes', '')
        
        if not meter_code or not meter_type:
            flash('请填写表号和类型', 'danger')
            return redirect(url_for('utility.meter_create'))
        
        existing = UtilityMeter.query.filter_by(meter_code=meter_code).first()
        if existing:
            flash('表号已存在', 'danger')
            return redirect(url_for('utility.meter_create'))
        
        meter = UtilityMeter(
            meter_code=meter_code,
            meter_type=meter_type,
            building_id=building_id,
            room_id=room_id,
            installation_date=datetime.strptime(installation_date, '%Y-%m-%d').date() if installation_date else date.today(),
            initial_reading=initial_reading,
            current_reading=initial_reading,
            location=location,
            notes=notes,
            is_active=True
        )
        db.session.add(meter)
        db.session.commit()
        
        flash('水电表已创建', 'success')
        return redirect(url_for('utility.meters'))
    
    buildings = Building.query.all()
    return render_template(
        'utility/meter_form.html',
        title='新增水电表',
        buildings=buildings,
        today=date.today()
    )


@bp.route('/meter/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def meter_edit(id):
    meter = UtilityMeter.query.get_or_404(id)
    
    if request.method == 'POST':
        meter.building_id = request.form.get('building_id', type=int)
        meter.room_id = request.form.get('room_id', type=int)
        meter.location = request.form.get('location', '')
        meter.notes = request.form.get('notes', '')
        meter.is_active = request.form.get('is_active') == 'true'
        
        db.session.commit()
        flash('水电表已更新', 'success')
        return redirect(url_for('utility.meters'))
    
    buildings = Building.query.all()
    return render_template(
        'utility/meter_form.html',
        title='编辑水电表',
        meter=meter,
        buildings=buildings
    )


@bp.route('/readings')
@login_required
@role_required(['admin'])
def readings():
    readings = UtilityReading.query.order_by(UtilityReading.reading_date.desc()).limit(100).all()
    
    meter_dict = {m.id: m for m in UtilityMeter.query.all()}
    
    return render_template(
        'utility/readings.html',
        title='抄表记录',
        readings=readings,
        meter_dict=meter_dict
    )


@bp.route('/reading/create', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def reading_create():
    if request.method == 'POST':
        meter_id = request.form.get('meter_id', type=int)
        reading_value = request.form.get('reading_value', type=float)
        reading_date = request.form.get('reading_date')
        is_estimated = request.form.get('is_estimated') == 'true'
        notes = request.form.get('notes', '')
        
        if not meter_id or reading_value is None:
            flash('请选择水电表并填写读数', 'danger')
            return redirect(url_for('utility.reading_create'))
        
        meter = UtilityMeter.query.get(meter_id)
        if not meter:
            flash('水电表不存在', 'danger')
            return redirect(url_for('utility.reading_create'))
        
        if reading_value < meter.current_reading:
            flash('新读数不能小于当前读数', 'danger')
            return redirect(url_for('utility.reading_create'))
        
        reading = UtilityReading(
            meter_id=meter_id,
            reading_value=reading_value,
            reading_date=datetime.strptime(reading_date, '%Y-%m-%d').date() if reading_date else date.today(),
            previous_reading=meter.current_reading,
            consumption=reading_value - meter.current_reading,
            is_estimated=is_estimated,
            read_by=current_user.id,
            notes=notes
        )
        db.session.add(reading)
        
        meter.current_reading = reading_value
        meter.last_reading_date = reading.reading_date
        
        db.session.commit()
        
        flash('抄表记录已创建', 'success')
        return redirect(url_for('utility.readings'))
    
    meters = UtilityMeter.query.filter_by(is_active=True).all()
    return render_template(
        'utility/reading_form.html',
        title='录入抄表',
        meters=meters,
        today=date.today()
    )


@bp.route('/tariffs')
@login_required
@role_required(['admin'])
def tariffs():
    tariffs = UtilityTariff.query.order_by(UtilityTariff.effective_date.desc()).all()
    return render_template(
        'utility/tariffs.html',
        title='水电费率管理',
        tariffs=tariffs
    )


@bp.route('/tariff/create', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def tariff_create():
    if request.method == 'POST':
        tariff_code = request.form.get('tariff_code', '').strip().upper()
        utility_type = request.form.get('utility_type', '')
        unit_price = request.form.get('unit_price', '0', type=float)
        tier = request.form.get('tier', 'standard', type=str)
        tier_start = request.form.get('tier_start', type=float)
        tier_end = request.form.get('tier_end', type=float)
        effective_date = request.form.get('effective_date')
        description = request.form.get('description', '')
        
        if not tariff_code or not utility_type or unit_price <= 0:
            flash('请填写费率代码、类型和单价', 'danger')
            return redirect(url_for('utility.tariff_create'))
        
        tariff = UtilityTariff(
            tariff_code=tariff_code,
            utility_type=utility_type,
            unit_price=unit_price,
            tier=tier,
            tier_start=tier_start,
            tier_end=tier_end,
            effective_date=datetime.strptime(effective_date, '%Y-%m-%d').date() if effective_date else date.today(),
            description=description,
            is_active=True
        )
        db.session.add(tariff)
        db.session.commit()
        
        flash('水电费率已创建', 'success')
        return redirect(url_for('utility.tariffs'))
    
    return render_template(
        'utility/tariff_form.html',
        title='新增水电费率',
        today=date.today()
    )


@bp.route('/tariff/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def tariff_edit(id):
    tariff = UtilityTariff.query.get_or_404(id)
    
    if request.method == 'POST':
        tariff.unit_price = request.form.get('unit_price', '0', type=float)
        tariff.tier = request.form.get('tier', 'standard', type=str)
        tariff.tier_start = request.form.get('tier_start', type=float)
        tariff.tier_end = request.form.get('tier_end', type=float)
        tariff.description = request.form.get('description', '')
        tariff.is_active = request.form.get('is_active') == 'true'
        
        db.session.commit()
        flash('水电费率已更新', 'success')
        return redirect(url_for('utility.tariffs'))
    
    return render_template(
        'utility/tariff_form.html',
        title='编辑水电费率',
        tariff=tariff
    )


@bp.route('/bills')
@login_required
def bills():
    if current_user.is_admin():
        bills = UtilityBill.query.order_by(UtilityBill.bill_date.desc()).all()
    else:
        allocations = RoomUtilityAllocation.query.filter_by(
            student_id=current_user.id
        ).all()
        bill_ids = [a.bill_id for a in allocations]
        bills = UtilityBill.query.filter(UtilityBill.id.in_(bill_ids)).order_by(UtilityBill.bill_date.desc()).all()
    
    building_dict = {b.id: b for b in Building.query.all()}
    room_dict = {r.id: r for r in DormRoom.query.all()}
    
    return render_template(
        'utility/bills.html',
        title='水电账单',
        bills=bills,
        building_dict=building_dict,
        room_dict=room_dict
    )


@bp.route('/bill/generate', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def bill_generate():
    if request.method == 'POST':
        building_id = request.form.get('building_id', type=int)
        bill_year = request.form.get('bill_year', type=int)
        bill_month = request.form.get('bill_month', type=int)
        bill_date_str = request.form.get('bill_date')
        due_date_str = request.form.get('due_date')
        
        if not building_id or not bill_year or not bill_month:
            flash('请选择楼栋、年份和月份', 'danger')
            return redirect(url_for('utility.bill_generate'))
        
        first_day = date(bill_year, bill_month, 1)
        last_day = date(bill_year, bill_month, monthrange(bill_year, bill_month)[1])
        
        existing_bills = UtilityBill.query.filter_by(
            building_id=building_id,
            bill_year=bill_year,
            bill_month=bill_month
        ).first()
        
        if existing_bills:
            flash('该月份账单已生成', 'warning')
            return redirect(url_for('utility.bills'))
        
        meters = UtilityMeter.query.filter_by(
            building_id=building_id,
            is_active=True
        ).all()
        
        if not meters:
            flash('该楼栋没有活跃的水电表', 'warning')
            return redirect(url_for('utility.bill_generate'))
        
        bills_created = 0
        
        for meter in meters:
            readings = UtilityReading.query.filter(
                UtilityReading.meter_id == meter.id,
                UtilityReading.reading_date >= first_day,
                UtilityReading.reading_date <= last_day
            ).order_by(UtilityReading.reading_date).all()
            
            if not readings:
                continue
            
            first_reading = readings[0]
            last_reading = readings[-1]
            
            consumption = last_reading.reading_value - first_reading.previous_reading
            if consumption <= 0:
                continue
            
            tariff = UtilityTariff.query.filter_by(
                utility_type=meter.meter_type,
                is_active=True
            ).order_by(UtilityTariff.effective_date.desc()).first()
            
            unit_price = tariff.unit_price if tariff else 0
            
            total_amount = consumption * unit_price
            
            bill_code = generate_code('UB')
            bill = UtilityBill(
                bill_code=bill_code,
                building_id=building_id,
                room_id=meter.room_id,
                meter_id=meter.id,
                bill_type=meter.meter_type,
                bill_year=bill_year,
                bill_month=bill_month,
                bill_date=datetime.strptime(bill_date_str, '%Y-%m-%d').date() if bill_date_str else date.today(),
                due_date=datetime.strptime(due_date_str, '%Y-%m-%d').date() if due_date_str else (date.today() + timedelta(days=15)),
                previous_reading=first_reading.previous_reading,
                current_reading=last_reading.reading_value,
                consumption=consumption,
                unit_price=unit_price,
                total_amount=total_amount,
                status='pending'
            )
            db.session.add(bill)
            db.session.flush()
            
            if meter.room_id:
                room_bindings = ResidentBinding.query.filter_by(
                    room_id=meter.room_id,
                    status='active'
                ).all()
                
                if room_bindings:
                    num_students = len(room_bindings)
                    per_student_amount = total_amount / num_students
                    
                    for binding in room_bindings:
                        allocation = RoomUtilityAllocation(
                            bill_id=bill.id,
                            room_id=meter.room_id,
                            student_id=binding.student_id,
                            allocation_type='per_person',
                            consumption_share=consumption / num_students,
                            amount_share=per_student_amount
                        )
                        db.session.add(allocation)
                        
                        student = User.query.get(binding.student_id)
                        if student:
                            create_notification(
                                user_id=student.id,
                                notification_type='utility_bill',
                                title='水电费账单通知',
                                message=f'您的{bill_year}年{bill_month}月{meter.meter_type}费账单已生成，金额: {per_student_amount:.2f}元',
                                related_id=bill.id,
                                related_type='utility_bill'
                            )
            
            bills_created += 1
        
        db.session.commit()
        
        flash(f'已生成 {bills_created} 份账单', 'success')
        return redirect(url_for('utility.bills'))
    
    buildings = Building.query.all()
    current_year = date.today().year
    current_month = date.today().month
    
    return render_template(
        'utility/bill_generate.html',
        title='生成账单',
        buildings=buildings,
        current_year=current_year,
        current_month=current_month,
        today=date.today()
    )


@bp.route('/bill/<int:id>')
@login_required
def bill_view(id):
    bill = UtilityBill.query.get_or_404(id)
    
    building = Building.query.get(bill.building_id)
    room = DormRoom.query.get(bill.room_id) if bill.room_id else None
    meter = UtilityMeter.query.get(bill.meter_id)
    
    allocations = RoomUtilityAllocation.query.filter_by(
        bill_id=id
    ).all()
    
    students = []
    for alloc in allocations:
        student = User.query.get(alloc.student_id)
        students.append({
            'allocation': alloc,
            'student': student
        })
    
    return render_template(
        'utility/bill_view.html',
        title='账单详情',
        bill=bill,
        building=building,
        room=room,
        meter=meter,
        students=students
    )


@bp.route('/bill/<int:id>/pay', methods=['POST'])
@login_required
@role_required(['admin'])
def bill_pay(id):
    bill = UtilityBill.query.get_or_404(id)
    
    if bill.status == 'paid':
        flash('账单已支付', 'info')
        return redirect(url_for('utility.bill_view', id=id))
    
    payment_method = request.form.get('payment_method', 'cash')
    payment_reference = request.form.get('payment_reference', '')
    
    bill.payment_status = 'paid'
    bill.status = 'paid'
    bill.paid_date = date.today()
    bill.payment_method = payment_method
    bill.payment_reference = payment_reference
    bill.paid_by = current_user.id
    
    allocations = RoomUtilityAllocation.query.filter_by(
        bill_id=id
    ).all()
    
    for alloc in allocations:
        alloc.is_paid = True
        alloc.paid_date = date.today()
        alloc.paid_by = current_user.id
        
        student = User.query.get(alloc.student_id)
        if student:
            create_notification(
                user_id=student.id,
                notification_type='bill_paid',
                title='水电费已缴纳',
                message=f'您的{bill.bill_year}年{bill.bill_month}月{bill.bill_type}费账单已由管理员确认缴纳',
                related_id=bill.id,
                related_type='utility_bill'
            )
    
    db.session.commit()
    
    flash('账单已确认支付', 'success')
    return redirect(url_for('utility.bill_view', id=id))


@bp.route('/my_bills')
@login_required
@role_required(['student'])
def my_bills():
    allocations = RoomUtilityAllocation.query.filter_by(
        student_id=current_user.id
    ).order_by(RoomUtilityAllocation.created_at.desc()).all()
    
    results = []
    for alloc in allocations:
        bill = UtilityBill.query.get(alloc.bill_id)
        if bill:
            results.append({
                'allocation': alloc,
                'bill': bill
            })
    
    return render_template(
        'utility/my_bills.html',
        title='我的水电费',
        results=results
    )


@bp.route('/get_rooms_by_building/<int:building_id>')
@login_required
def get_rooms_by_building(building_id):
    rooms = DormRoom.query.filter_by(building_id=building_id).all()
    
    room_list = []
    for room in rooms:
        room_list.append({
            'id': room.id,
            'room_number': room.room_number
        })
    
    return jsonify({'rooms': room_list})


@bp.route('/get_meters_by_room/<int:room_id>')
@login_required
def get_meters_by_room(room_id):
    meters = UtilityMeter.query.filter_by(
        room_id=room_id,
        is_active=True
    ).all()
    
    meter_list = []
    for meter in meters:
        meter_list.append({
            'id': meter.id,
            'meter_code': meter.meter_code,
            'meter_type': meter.meter_type,
            'current_reading': meter.current_reading
        })
    
    return jsonify({'meters': meter_list})
