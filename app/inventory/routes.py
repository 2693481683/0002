from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from datetime import datetime
from app import db
from app.inventory import bp
from app.forms import StockTakingForm
from app.models import StockTaking, StockTakingItem, Asset, Building, EquipmentCategory, User, Notification
from app.utils import role_required, generate_code, create_notification


@bp.route('/')
@bp.route('/list')
@login_required
@role_required(['admin'])
def list():
    stock_takings = StockTaking.query.order_by(StockTaking.created_at.desc()).all()
    return render_template('inventory/list.html', title='盘点列表', stock_takings=stock_takings)


@bp.route('/create', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def create():
    form = StockTakingForm()
    if form.validate_on_submit():
        code = generate_code('ST')
        stock_taking = StockTaking(
            code=code,
            name=form.name.data,
            building_id=form.building_id.data or None,
            category_id=form.category_id.data or None,
            initiator_id=current_user.id,
            status='draft',
            start_date=form.start_date.data or datetime.now().date()
        )
        db.session.add(stock_taking)
        db.session.commit()
        
        asset_query = Asset.query.filter(Asset.status != 'scrapped')
        if form.building_id.data:
            asset_query = asset_query.filter_by(building_id=form.building_id.data)
        if form.category_id.data:
            asset_query = asset_query.filter_by(category_id=form.category_id.data)
        
        assets = asset_query.all()
        for asset in assets:
            item = StockTakingItem(
                stock_taking_id=stock_taking.id,
                asset_id=asset.id,
                expected_location=f"{asset.building.name if asset.building else '未分配'} {asset.room.room_number if asset.room else ''}",
                expected_condition=asset.condition,
                expected_status=asset.status,
                is_matched=False
            )
            db.session.add(item)
        
        stock_taking.total_assets_count = len(assets)
        db.session.commit()
        
        flash('盘点已创建，请开始盘点', 'success')
        return redirect(url_for('inventory.view', id=stock_taking.id))
    return render_template('inventory/form.html', title='新建盘点', form=form)


@bp.route('/<int:id>')
@login_required
@role_required(['admin'])
def view(id):
    stock_taking = StockTaking.query.get_or_404(id)
    items = StockTakingItem.query.filter_by(stock_taking_id=id).all()
    
    matched = sum(1 for i in items if i.is_matched)
    missing = sum(1 for i in items if not i.is_found)
    damaged = sum(1 for i in items if i.actual_condition and i.actual_condition in ['fair', 'poor'] and i.expected_condition not in ['fair', 'poor'])
    
    stock_taking.matched_count = matched
    stock_taking.missing_count = missing
    stock_taking.damaged_count = damaged
    db.session.commit()
    
    return render_template(
        'inventory/view.html',
        title='盘点详情',
        stock_taking=stock_taking,
        items=items,
        matched=matched,
        missing=missing,
        damaged=damaged
    )


@bp.route('/<int:id>/item/<int:item_id>/update', methods=['POST'])
@login_required
@role_required(['admin'])
def update_item(id, item_id):
    item = StockTakingItem.query.get_or_404(item_id)
    
    if item.stock_taking_id != id:
        flash('盘点项目不匹配', 'danger')
        return redirect(url_for('inventory.view', id=id))
    
    item.actual_location = request.form.get('actual_location', item.expected_location)
    item.actual_condition = request.form.get('actual_condition', item.expected_condition)
    item.actual_status = request.form.get('actual_status', item.expected_status)
    item.is_found = request.form.get('is_found') == 'true'
    item.difference_description = request.form.get('difference_description', '')
    item.inspector_id = current_user.id
    item.inspected_at = datetime.utcnow()
    
    item.is_matched = (
        item.is_found and
        item.actual_condition == item.expected_condition and
        item.actual_status == item.expected_status
    )
    
    db.session.commit()
    flash('盘点项目已更新', 'success')
    return redirect(url_for('inventory.view', id=id))


@bp.route('/<int:id>/start', methods=['POST'])
@login_required
@role_required(['admin'])
def start(id):
    stock_taking = StockTaking.query.get_or_404(id)
    
    if stock_taking.status != 'draft':
        flash('该盘点状态不允许开始', 'warning')
        return redirect(url_for('inventory.view', id=id))
    
    stock_taking.status = 'in_progress'
    stock_taking.start_date = datetime.now().date()
    db.session.commit()
    
    flash('盘点已开始', 'success')
    return redirect(url_for('inventory.view', id=id))


@bp.route('/<int:id>/complete', methods=['POST'])
@login_required
@role_required(['admin'])
def complete(id):
    stock_taking = StockTaking.query.get_or_404(id)
    
    if stock_taking.status != 'in_progress':
        flash('该盘点状态不允许完成', 'warning')
        return redirect(url_for('inventory.view', id=id))
    
    stock_taking.status = 'completed'
    stock_taking.end_date = datetime.now().date()
    
    items = StockTakingItem.query.filter_by(stock_taking_id=id).all()
    matched = sum(1 for i in items if i.is_matched)
    missing = sum(1 for i in items if not i.is_found)
    
    stock_taking.matched_count = matched
    stock_taking.missing_count = missing
    stock_taking.excess_count = 0
    
    db.session.commit()
    
    create_notification(
        user_id=current_user.id,
        notification_type='stock_taking',
        title='盘点已完成',
        message=f'盘点 {stock_taking.name} 已完成，共 {stock_taking.total_assets_count} 项资产，匹配 {matched} 项，缺失 {missing} 项',
        related_id=stock_taking.id,
        related_type='stock_taking'
    )
    
    flash('盘点已完成', 'success')
    return redirect(url_for('inventory.view', id=id))


@bp.route('/<int:id>/generate_report', methods=['POST'])
@login_required
@role_required(['admin'])
def generate_report(id):
    stock_taking = StockTaking.query.get_or_404(id)
    
    if stock_taking.status != 'completed':
        flash('只有已完成的盘点可以生成报告', 'warning')
        return redirect(url_for('inventory.view', id=id))
    
    items = StockTakingItem.query.filter_by(stock_taking_id=id).all()
    
    differences = []
    for item in items:
        if not item.is_matched:
            asset = Asset.query.get(item.asset_id)
            differences.append({
                'asset': asset,
                'item': item,
                'type': 'missing' if not item.is_found else 
                        'condition' if item.actual_condition != item.expected_condition else
                        'status' if item.actual_status != item.expected_status else
                        'location'
            })
    
    stock_taking.report_generated = True
    db.session.commit()
    
    flash('盘点差异报告已生成', 'success')
    return render_template(
        'inventory/report.html',
        title='盘点差异报告',
        stock_taking=stock_taking,
        differences=differences
    )


@bp.route('/reports')
@login_required
@role_required(['admin'])
def reports():
    completed_stock_takings = StockTaking.query.filter_by(
        status='completed',
        report_generated=True
    ).order_by(StockTaking.end_date.desc()).all()
    return render_template('inventory/reports.html', title='盘点报告列表', stock_takings=completed_stock_takings)
