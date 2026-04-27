from flask import render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime, date, timedelta
from app import db
from app.wear import bp
from app.models import (
    DepreciationRule, WearAndTearCharge, Asset, EquipmentCategory,
    User, DormRoom, Building, ResidentBinding, PersonalAssetBinding
)
from app.utils import role_required, generate_code, create_notification, calculate_asset_depreciation_detail


@bp.route('/')
@bp.route('/rules')
@login_required
@role_required(['admin'])
def rules():
    rules = DepreciationRule.query.order_by(DepreciationRule.created_at.desc()).all()
    
    category_dict = {c.id: c for c in EquipmentCategory.query.all()}
    
    return render_template(
        'wear/rules.html',
        title='折旧规则管理',
        rules=rules,
        category_dict=category_dict
    )


@bp.route('/rule/create', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def rule_create():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        description = request.form.get('description', '')
        category_id = request.form.get('category_id', type=int)
        depreciation_method = request.form.get('depreciation_method', 'straight_line')
        useful_life_months = request.form.get('useful_life_months', '60', type=int)
        residual_value_rate = request.form.get('residual_value_rate', '0.05', type=float)
        is_active = request.form.get('is_active') == 'true'
        effective_date = request.form.get('effective_date')
        
        if not name:
            flash('请填写规则名称', 'danger')
            return redirect(url_for('wear.rule_create'))
        
        if depreciation_method == 'straight_line' and useful_life_months > 0:
            monthly_depreciation_rate = (1 - residual_value_rate) / useful_life_months
        else:
            monthly_depreciation_rate = 0
        
        rule = DepreciationRule(
            name=name,
            description=description,
            category_id=category_id,
            depreciation_method=depreciation_method,
            useful_life_months=useful_life_months,
            residual_value_rate=residual_value_rate,
            monthly_depreciation_rate=monthly_depreciation_rate,
            is_active=is_active,
            effective_date=datetime.strptime(effective_date, '%Y-%m-%d').date() if effective_date else date.today()
        )
        db.session.add(rule)
        db.session.commit()
        
        flash('折旧规则已创建', 'success')
        return redirect(url_for('wear.rules'))
    
    categories = EquipmentCategory.query.all()
    return render_template(
        'wear/rule_form.html',
        title='新增折旧规则',
        categories=categories,
        today=date.today()
    )


@bp.route('/rule/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def rule_edit(id):
    rule = DepreciationRule.query.get_or_404(id)
    
    if request.method == 'POST':
        rule.name = request.form.get('name', '').strip()
        rule.description = request.form.get('description', '')
        rule.category_id = request.form.get('category_id', type=int)
        rule.depreciation_method = request.form.get('depreciation_method', 'straight_line')
        rule.useful_life_months = request.form.get('useful_life_months', '60', type=int)
        rule.residual_value_rate = request.form.get('residual_value_rate', '0.05', type=float)
        rule.is_active = request.form.get('is_active') == 'true'
        
        if rule.depreciation_method == 'straight_line' and rule.useful_life_months > 0:
            rule.monthly_depreciation_rate = (1 - rule.residual_value_rate) / rule.useful_life_months
        else:
            rule.monthly_depreciation_rate = 0
        
        db.session.commit()
        flash('折旧规则已更新', 'success')
        return redirect(url_for('wear.rules'))
    
    categories = EquipmentCategory.query.all()
    return render_template(
        'wear/rule_form.html',
        title='编辑折旧规则',
        rule=rule,
        categories=categories
    )


@bp.route('/charges')
@login_required
def charges():
    if current_user.is_admin():
        charges = WearAndTearCharge.query.order_by(WearAndTearCharge.created_at.desc()).all()
    else:
        charges = WearAndTearCharge.query.filter_by(
            student_id=current_user.id
        ).order_by(WearAndTearCharge.created_at.desc()).all()
    
    student_dict = {s.id: s for s in User.query.filter_by(role='student').all()}
    room_dict = {r.id: r for r in DormRoom.query.all()}
    
    return render_template(
        'wear/charges.html',
        title='损耗扣费记录',
        charges=charges,
        student_dict=student_dict,
        room_dict=room_dict
    )


@bp.route('/charge/<int:id>')
@login_required
def charge_view(id):
    charge = WearAndTearCharge.query.get_or_404(id)
    
    if not current_user.is_admin() and charge.student_id != current_user.id:
        flash('您没有权限查看此扣费记录', 'danger')
        return redirect(url_for('wear.charges'))
    
    student = User.query.get(charge.student_id)
    room = DormRoom.query.get(charge.room_id) if charge.room_id else None
    building = Building.query.get(room.building_id) if room else None
    asset = Asset.query.get(charge.asset_id) if charge.asset_id else None
    
    return render_template(
        'wear/charge_view.html',
        title='损耗扣费详情',
        charge=charge,
        student=student,
        room=room,
        building=building,
        asset=asset
    )


@bp.route('/generate', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def generate():
    if request.method == 'POST':
        charge_month = request.form.get('charge_month')
        building_id = request.form.get('building_id', type=int)
        charge_type = request.form.get('charge_type', 'wear_tear')
        
        if not charge_month:
            flash('请选择扣费月份', 'danger')
            return redirect(url_for('wear.generate'))
        
        try:
            year, month = map(int, charge_month.split('-'))
            charge_date = date(year, month, 1)
        except ValueError:
            flash('日期格式错误', 'danger')
            return redirect(url_for('wear.generate'))
        
        query = ResidentBinding.query.filter_by(status='active')
        if building_id:
            rooms = DormRoom.query.filter_by(building_id=building_id).all()
            room_ids = [r.id for r in rooms]
            query = query.filter(ResidentBinding.room_id.in_(room_ids))
        
        bindings = query.all()
        
        if not bindings:
            flash('没有找到活跃的住宿绑定', 'warning')
            return redirect(url_for('wear.generate'))
        
        rules = {r.category_id: r for r in DepreciationRule.query.filter_by(is_active=True).all()}
        
        charges_created = 0
        
        for binding in bindings:
            personal_assets = PersonalAssetBinding.query.filter_by(
                resident_binding_id=binding.id,
                binding_status='bound'
            ).all()
            
            if not personal_assets:
                continue
            
            for pa in personal_assets:
                asset = Asset.query.get(pa.asset_id)
                if not asset:
                    continue
                
                rule = rules.get(asset.category_id)
                if not rule:
                    rule = rules.get(None)
                
                if not rule:
                    continue
                
                depreciation_info = calculate_asset_depreciation_detail(
                    asset.original_value,
                    asset.purchase_date,
                    rule
                )
                
                if depreciation_info['monthly_depreciation'] <= 0:
                    continue
                
                existing_charge = WearAndTearCharge.query.filter_by(
                    student_id=binding.student_id,
                    resident_binding_id=binding.id,
                    asset_id=asset.id,
                    charge_month=charge_date
                ).first()
                
                if existing_charge:
                    continue
                
                charge_code = generate_code('WTC')
                charge = WearAndTearCharge(
                    charge_code=charge_code,
                    student_id=binding.student_id,
                    room_id=binding.room_id,
                    resident_binding_id=binding.id,
                    charge_type=charge_type,
                    charge_period=f'{year}年{month}月',
                    charge_month=charge_date,
                    asset_id=asset.id,
                    asset_name=asset.name,
                    asset_code=asset.asset_code,
                    original_value=asset.original_value,
                    accumulated_depreciation=depreciation_info['accumulated_depreciation'],
                    current_value=depreciation_info['current_value'],
                    monthly_depreciation=depreciation_info['monthly_depreciation'],
                    charge_amount=depreciation_info['monthly_depreciation'],
                    usage_months=depreciation_info['usage_months'],
                    status='pending'
                )
                db.session.add(charge)
                charges_created += 1
        
        db.session.commit()
        
        flash(f'已生成 {charges_created} 条损耗扣费记录', 'success')
        return redirect(url_for('wear.charges'))
    
    buildings = Building.query.all()
    current_year = date.today().year
    current_month = date.today().month
    
    return render_template(
        'wear/generate.html',
        title='生成损耗扣费',
        buildings=buildings,
        current_year=current_year,
        current_month=current_month
    )


@bp.route('/charge/<int:id>/pay', methods=['POST'])
@login_required
@role_required(['admin'])
def charge_pay(id):
    charge = WearAndTearCharge.query.get_or_404(id)
    
    if charge.status == 'paid':
        flash('扣费已支付', 'info')
        return redirect(url_for('wear.charge_view', id=id))
    
    payment_method = request.form.get('payment_method', 'cash')
    payment_reference = request.form.get('payment_reference', '')
    
    charge.status = 'paid'
    charge.paid_at = datetime.utcnow()
    charge.payment_method = payment_method
    charge.payment_reference = payment_reference
    
    student = User.query.get(charge.student_id)
    if student:
        create_notification(
            user_id=student.id,
            notification_type='wear_charge_paid',
            title='损耗扣费已缴纳',
            message=f'您的{charge.charge_period}损耗扣费 {charge.charge_code} 已由管理员确认缴纳，金额: {charge.charge_amount}元',
            related_id=charge.id,
            related_type='wear_tear_charge'
        )
    
    db.session.commit()
    
    flash('扣费已确认支付', 'success')
    return redirect(url_for('wear.charge_view', id=id))


@bp.route('/my_charges')
@login_required
@role_required(['student'])
def my_charges():
    charges = WearAndTearCharge.query.filter_by(
        student_id=current_user.id
    ).order_by(WearAndTearCharge.created_at.desc()).all()
    
    total_pending = sum(c.charge_amount for c in charges if c.status == 'pending')
    total_paid = sum(c.charge_amount for c in charges if c.status == 'paid')
    
    return render_template(
        'wear/my_charges.html',
        title='我的损耗扣费',
        charges=charges,
        total_pending=total_pending,
        total_paid=total_paid
    )


@bp.route('/depreciation_calculator', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def depreciation_calculator():
    result = None
    
    if request.method == 'POST':
        original_value = request.form.get('original_value', '0', type=float)
        purchase_date = request.form.get('purchase_date')
        depreciation_method = request.form.get('depreciation_method', 'straight_line')
        useful_life_months = request.form.get('useful_life_months', '60', type=int)
        residual_value_rate = request.form.get('residual_value_rate', '0.05', type=float)
        
        if original_value <= 0:
            flash('请输入有效的资产原值', 'danger')
            return redirect(url_for('wear.depreciation_calculator'))
        
        if not purchase_date:
            flash('请选择购买日期', 'danger')
            return redirect(url_for('wear.depreciation_calculator'))
        
        try:
            purchase_date_obj = datetime.strptime(purchase_date, '%Y-%m-%d').date()
        except ValueError:
            flash('日期格式错误', 'danger')
            return redirect(url_for('wear.depreciation_calculator'))
        
        class MockRule:
            def __init__(self, method, months, residual_rate):
                self.depreciation_method = method
                self.useful_life_months = months
                self.residual_value_rate = residual_rate
        
        rule = MockRule(depreciation_method, useful_life_months, residual_value_rate)
        
        result = calculate_asset_depreciation_detail(
            original_value,
            purchase_date_obj,
            rule
        )
        
        result['original_value'] = original_value
        result['purchase_date'] = purchase_date
        result['depreciation_method'] = depreciation_method
        result['useful_life_months'] = useful_life_months
        result['residual_value_rate'] = residual_value_rate
    
    return render_template(
        'wear/calculator.html',
        title='折旧计算器',
        result=result,
        today=date.today()
    )
