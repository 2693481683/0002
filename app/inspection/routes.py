from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from datetime import datetime, timedelta
from app import db
from app.inspection import bp
from app.forms import InspectionPlanForm, InspectionForm
from app.models import InspectionPlan, Inspection, Asset, EquipmentCategory, Building, User, Notification
from app.utils import role_required, generate_code, create_notification, generate_next_inspection_date


@bp.route('/')
@bp.route('/plans')
@login_required
@role_required(['admin'])
def plans():
    plans = InspectionPlan.query.order_by(InspectionPlan.created_at.desc()).all()
    return render_template('inspection/plans.html', title='巡检计划', plans=plans)


@bp.route('/plan/create', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def plan_create():
    form = InspectionPlanForm()
    if form.validate_on_submit():
        code = generate_code('IP')
        plan = InspectionPlan(
            code=code,
            name=form.name.data,
            category_id=form.category_id.data or None,
            building_id=form.building_id.data or None,
            cycle_days=form.cycle_days.data,
            description=form.description.data,
            is_active=True
        )
        db.session.add(plan)
        db.session.commit()
        
        asset_query = Asset.query.filter(Asset.status != 'scrapped')
        if form.category_id.data:
            asset_query = asset_query.filter_by(category_id=form.category_id.data)
        if form.building_id.data:
            asset_query = asset_query.filter_by(building_id=form.building_id.data)
        
        assets = asset_query.all()
        for asset in assets:
            if not asset.next_inspection_date:
                asset.next_inspection_date = generate_next_inspection_date(asset.id)
        
        db.session.commit()
        
        flash('巡检计划已创建', 'success')
        return redirect(url_for('inspection.plans'))
    return render_template('inspection/plan_form.html', title='新建巡检计划', form=form)


@bp.route('/plan/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def plan_edit(id):
    plan = InspectionPlan.query.get_or_404(id)
    form = InspectionPlanForm(obj=plan)
    if form.validate_on_submit():
        form.populate_obj(plan)
        db.session.commit()
        flash('巡检计划已更新', 'success')
        return redirect(url_for('inspection.plans'))
    return render_template('inspection/plan_form.html', title='编辑巡检计划', form=form, plan=plan)


@bp.route('/plan/<int:id>/toggle', methods=['POST'])
@login_required
@role_required(['admin'])
def plan_toggle(id):
    plan = InspectionPlan.query.get_or_404(id)
    plan.is_active = not plan.is_active
    db.session.commit()
    flash(f'巡检计划已{"启用" if plan.is_active else "禁用"}', 'success')
    return redirect(url_for('inspection.plans'))


@bp.route('/upcoming')
@login_required
def upcoming():
    today = datetime.now().date()
    week_later = today + timedelta(days=7)
    
    assets = Asset.query.filter(
        Asset.next_inspection_date >= today,
        Asset.next_inspection_date <= week_later,
        Asset.status != 'scrapped'
    ).order_by(Asset.next_inspection_date).all()
    
    overdue_assets = Asset.query.filter(
        Asset.next_inspection_date < today,
        Asset.status != 'scrapped'
    ).order_by(Asset.next_inspection_date).all()
    
    return render_template(
        'inspection/upcoming.html',
        title='即将到期巡检',
        assets=assets,
        overdue_assets=overdue_assets,
        today=today
    )


@bp.route('/inspections')
@login_required
def inspections():
    if current_user.is_admin():
        inspections = Inspection.query.order_by(Inspection.inspection_date.desc()).all()
    else:
        inspections = Inspection.query.filter_by(
            inspector_id=current_user.id
        ).order_by(Inspection.inspection_date.desc()).all()
    return render_template('inspection/inspections.html', title='巡检记录', inspections=inspections)


@bp.route('/inspection/create', methods=['GET', 'POST'])
@login_required
def inspection_create():
    form = InspectionForm()
    asset_id = request.args.get('asset_id', type=int)
    
    if asset_id:
        form.asset_id.data = asset_id
        asset = Asset.query.get(asset_id)
        if asset:
            form.running_status.data = asset.status if asset.status in ['normal', 'abnormal', 'stopped'] else 'normal'
            form.condition.data = asset.condition
            form.next_inspection_date.data = generate_next_inspection_date(asset.id)
    
    if form.validate_on_submit():
        code = generate_code('IN')
        inspection = Inspection(
            code=code,
            asset_id=form.asset_id.data,
            inspector_id=current_user.id,
            inspection_date=form.inspection_date.data or datetime.now().date(),
            running_status=form.running_status.data,
            condition=form.condition.data,
            abnormality=form.abnormality.data,
            repair_needed=form.repair_needed.data,
            next_inspection_date=form.next_inspection_date.data,
            remarks=form.remarks.data
        )
        db.session.add(inspection)
        
        asset = Asset.query.get(form.asset_id.data)
        if asset:
            asset.last_inspection_date = form.inspection_date.data or datetime.now().date()
            asset.next_inspection_date = form.next_inspection_date.data
            
            if form.condition.data:
                asset.condition = form.condition.data
            
            if form.running_status.data == 'abnormal' or form.running_status.data == 'stopped':
                asset.status = 'maintenance'
        
        db.session.commit()
        
        if form.repair_needed.data:
            admins = User.query.filter_by(role='admin').all()
            for admin in admins:
                create_notification(
                    user_id=admin.id,
                    notification_type='repair_needed',
                    title='巡检发现需维修',
                    message=f'巡检发现资产 {asset.name if asset else "未知"} 需要维修，请及时处理',
                    related_id=inspection.id,
                    related_type='inspection'
                )
        
        flash('巡检记录已创建', 'success')
        return redirect(url_for('inspection.inspections'))
    
    return render_template('inspection/inspection_form.html', title='新建巡检记录', form=form)


@bp.route('/inspection/<int:id>')
@login_required
def inspection_view(id):
    inspection = Inspection.query.get_or_404(id)
    asset = Asset.query.get(inspection.asset_id)
    inspector = User.query.get(inspection.inspector_id)
    
    return render_template(
        'inspection/inspection_view.html',
        title='巡检记录详情',
        inspection=inspection,
        asset=asset,
        inspector=inspector
    )


@bp.route('/check_cycle')
@login_required
@role_required(['admin'])
def check_cycle():
    today = datetime.now().date()
    plans = InspectionPlan.query.filter_by(is_active=True).all()
    
    assets_to_update = []
    for plan in plans:
        asset_query = Asset.query.filter(Asset.status != 'scrapped')
        if plan.category_id:
            asset_query = asset_query.filter_by(category_id=plan.category_id)
        if plan.building_id:
            asset_query = asset_query.filter_by(building_id=plan.building_id)
        
        assets = asset_query.all()
        for asset in assets:
            if not asset.next_inspection_date or asset.next_inspection_date < today:
                asset.next_inspection_date = today + timedelta(days=plan.cycle_days)
                assets_to_update.append(asset)
    
    db.session.commit()
    
    overdue_assets = Asset.query.filter(
        Asset.next_inspection_date < today,
        Asset.status != 'scrapped'
    ).all()
    
    for asset in overdue_assets:
        admins = User.query.filter_by(role='admin').all()
        for admin in admins:
            create_notification(
                user_id=admin.id,
                notification_type='inspection_overdue',
                title='巡检逾期提醒',
                message=f'资产 {asset.name} ({asset.asset_code}) 巡检已逾期，请及时安排巡检',
                related_id=asset.id,
                related_type='asset'
            )
    
    flash(f'已检查巡检周期，共 {len(assets_to_update)} 项资产需要巡检', 'info')
    return redirect(url_for('inspection.upcoming'))
