from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from datetime import datetime
from app import db
from app.asset import bp
from app.forms import AssetForm, ScrapRequestForm, BorrowRequestForm
from app.models import Asset, EquipmentCategory, Building, DormRoom, ScrapRequest, BorrowRequest, User, Notification
from app.utils import role_required, generate_code, create_notification, calculate_asset_depreciation, generate_next_inspection_date


@bp.route('/')
@bp.route('/list')
@login_required
def list():
    category_id = request.args.get('category_id', type=int)
    building_id = request.args.get('building_id', type=int)
    status = request.args.get('status')
    
    query = Asset.query
    
    if category_id:
        query = query.filter_by(category_id=category_id)
    if building_id:
        query = query.filter_by(building_id=building_id)
    if status:
        query = query.filter_by(status=status)
    
    assets = query.order_by(Asset.created_at.desc()).all()
    
    categories = EquipmentCategory.query.all()
    buildings = Building.query.all()
    
    return render_template(
        'asset/list.html',
        title='资产管理',
        assets=assets,
        categories=categories,
        buildings=buildings,
        category_id=category_id,
        building_id=building_id,
        status=status
    )


@bp.route('/create', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def create():
    form = AssetForm()
    if form.validate_on_submit():
        asset = Asset(
            asset_code=form.asset_code.data,
            name=form.name.data,
            category_id=form.category_id.data,
            building_id=form.building_id.data or None,
            room_id=form.room_id.data or None,
            model=form.model.data,
            serial_number=form.serial_number.data,
            purchase_date=form.purchase_date.data,
            purchase_price=form.purchase_price.data or 0,
            current_value=form.purchase_price.data or 0,
            status=form.status.data,
            condition=form.condition.data,
            next_inspection_date=generate_next_inspection_date(None) if not form.purchase_date.data else form.purchase_date.data
        )
        
        if form.purchase_date.data and form.purchase_price.data:
            asset.current_value = calculate_asset_depreciation(asset)
        
        db.session.add(asset)
        db.session.commit()
        flash('资产已创建', 'success')
        return redirect(url_for('asset.view', id=asset.id))
    return render_template('asset/form.html', title='新增资产', form=form)


@bp.route('/<int:id>')
@login_required
def view(id):
    asset = Asset.query.get_or_404(id)
    category = EquipmentCategory.query.get(asset.category_id) if asset.category_id else None
    building = Building.query.get(asset.building_id) if asset.building_id else None
    room = DormRoom.query.get(asset.room_id) if asset.room_id else None
    
    repairs = asset.repairs.all()
    inspections = asset.inspections.order_by(Inspection.inspection_date.desc()).limit(10).all()
    
    return render_template(
        'asset/view.html',
        title='资产详情',
        asset=asset,
        category=category,
        building=building,
        room=room,
        repairs=repairs,
        inspections=inspections
    )


@bp.route('/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def edit(id):
    asset = Asset.query.get_or_404(id)
    form = AssetForm(obj=asset)
    
    if form.validate_on_submit():
        form.populate_obj(asset)
        
        if form.purchase_date.data and form.purchase_price.data:
            asset.current_value = calculate_asset_depreciation(asset)
        
        db.session.commit()
        flash('资产已更新', 'success')
        return redirect(url_for('asset.view', id=asset.id))
    
    return render_template('asset/form.html', title='编辑资产', form=form, asset=asset)


@bp.route('/<int:id>/scrap', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def scrap(id):
    asset = Asset.query.get_or_404(id)
    
    if asset.status == 'scrapped':
        flash('该资产已报废', 'warning')
        return redirect(url_for('asset.view', id=id))
    
    form = ScrapRequestForm()
    form.asset_id.data = asset.id
    
    if form.validate_on_submit():
        scrap_code = generate_code('SR')
        scrap_request = ScrapRequest(
            request_code=scrap_code,
            asset_id=asset.id,
            requester_id=current_user.id,
            reason=form.reason.data,
            scrap_value=form.scrap_value.data or 0,
            status='pending'
        )
        db.session.add(scrap_request)
        db.session.commit()
        
        admins = User.query.filter_by(role='admin').all()
        for admin in admins:
            create_notification(
                user_id=admin.id,
                notification_type='scrap_request',
                title='新报废申请',
                message=f'资产 {asset.name} ({asset.asset_code}) 报废申请待审批',
                related_id=scrap_request.id,
                related_type='scrap_request'
            )
        
        flash('报废申请已提交', 'success')
        return redirect(url_for('asset.view', id=id))
    
    return render_template('asset/scrap_form.html', title='申请报废', form=form, asset=asset)


@bp.route('/scrap_requests')
@login_required
@role_required(['admin'])
def scrap_requests():
    status = request.args.get('status')
    query = ScrapRequest.query
    if status:
        query = query.filter_by(status=status)
    requests = query.order_by(ScrapRequest.created_at.desc()).all()
    return render_template('asset/scrap_requests.html', title='报废申请列表', requests=requests)


@bp.route('/scrap_approve/<int:id>', methods=['POST'])
@login_required
@role_required(['admin'])
def scrap_approve(id):
    scrap_request = ScrapRequest.query.get_or_404(id)
    action = request.form.get('action')
    comment = request.form.get('comment', '')
    
    if scrap_request.status != 'pending':
        flash('该申请状态不允许审批', 'warning')
        return redirect(url_for('asset.scrap_requests'))
    
    if action == 'approve':
        scrap_request.status = 'approved'
        scrap_request.approver_id = current_user.id
        scrap_request.approval_comment = comment
        scrap_request.scrap_date = datetime.now().date()
        
        asset = Asset.query.get(scrap_request.asset_id)
        if asset:
            asset.status = 'scrapped'
        
        create_notification(
            user_id=scrap_request.requester_id,
            notification_type='scrap_response',
            title='报废申请已批准',
            message=f'您的资产报废申请 {scrap_request.request_code} 已批准',
            related_id=scrap_request.id,
            related_type='scrap_request'
        )
        
        flash('报废申请已批准', 'success')
    else:
        scrap_request.status = 'rejected'
        scrap_request.approver_id = current_user.id
        scrap_request.approval_comment = comment
        
        create_notification(
            user_id=scrap_request.requester_id,
            notification_type='scrap_response',
            title='报废申请已拒绝',
            message=f'您的资产报废申请 {scrap_request.request_code} 已拒绝: {comment}',
            related_id=scrap_request.id,
            related_type='scrap_request'
        )
        
        flash('报废申请已拒绝', 'danger')
    
    db.session.commit()
    return redirect(url_for('asset.scrap_requests'))


@bp.route('/<int:id>/borrow', methods=['GET', 'POST'])
@login_required
def borrow(id):
    asset = Asset.query.get_or_404(id)
    
    if asset.status != 'normal':
        flash('该资产当前不可借用', 'warning')
        return redirect(url_for('asset.view', id=id))
    
    form = BorrowRequestForm()
    form.asset_id.data = asset.id
    
    if form.validate_on_submit():
        borrow_code = generate_code('BR')
        borrow_request = BorrowRequest(
            request_code=borrow_code,
            requester_id=current_user.id,
            asset_id=asset.id,
            purpose=form.purpose.data,
            borrow_date=form.borrow_date.data,
            expected_return_date=form.expected_return_date.data,
            status='pending'
        )
        db.session.add(borrow_request)
        db.session.commit()
        
        admins = User.query.filter_by(role='admin').all()
        for admin in admins:
            create_notification(
                user_id=admin.id,
                notification_type='borrow_request',
                title='新借用申请',
                message=f'用户 {current_user.name} 申请借用 {asset.name} ({asset.asset_code})',
                related_id=borrow_request.id,
                related_type='borrow_request'
            )
        
        flash('借用申请已提交', 'success')
        return redirect(url_for('asset.my_borrows'))
    
    return render_template('asset/borrow_form.html', title='申请借用', form=form, asset=asset)


@bp.route('/my_borrows')
@login_required
def my_borrows():
    requests = BorrowRequest.query.filter_by(
        requester_id=current_user.id
    ).order_by(BorrowRequest.created_at.desc()).all()
    return render_template('asset/my_borrows.html', title='我的借用', requests=requests)


@bp.route('/borrow_requests')
@login_required
@role_required(['admin'])
def borrow_requests():
    status = request.args.get('status')
    query = BorrowRequest.query
    if status:
        query = query.filter_by(status=status)
    requests = query.order_by(BorrowRequest.created_at.desc()).all()
    return render_template('asset/borrow_requests.html', title='借用申请列表', requests=requests)


@bp.route('/borrow_approve/<int:id>', methods=['POST'])
@login_required
@role_required(['admin'])
def borrow_approve(id):
    borrow_request = BorrowRequest.query.get_or_404(id)
    action = request.form.get('action')
    comment = request.form.get('comment', '')
    
    if borrow_request.status != 'pending':
        flash('该申请状态不允许审批', 'warning')
        return redirect(url_for('asset.borrow_requests'))
    
    if action == 'approve':
        borrow_request.status = 'approved'
        borrow_request.approver_id = current_user.id
        borrow_request.approval_comment = comment
        
        asset = Asset.query.get(borrow_request.asset_id)
        if asset:
            asset.status = 'borrowed'
        
        create_notification(
            user_id=borrow_request.requester_id,
            notification_type='borrow_response',
            title='借用申请已批准',
            message=f'您的借用申请 {borrow_request.request_code} 已批准',
            related_id=borrow_request.id,
            related_type='borrow_request'
        )
        
        flash('借用申请已批准', 'success')
    else:
        borrow_request.status = 'rejected'
        borrow_request.approver_id = current_user.id
        borrow_request.approval_comment = comment
        
        create_notification(
            user_id=borrow_request.requester_id,
            notification_type='borrow_response',
            title='借用申请已拒绝',
            message=f'您的借用申请 {borrow_request.request_code} 已拒绝',
            related_id=borrow_request.id,
            related_type='borrow_request'
        )
        
        flash('借用申请已拒绝', 'danger')
    
    db.session.commit()
    return redirect(url_for('asset.borrow_requests'))


@bp.route('/borrow_return/<int:id>', methods=['POST'])
@login_required
def borrow_return(id):
    borrow_request = BorrowRequest.query.get_or_404(id)
    
    if borrow_request.requester_id != current_user.id and not current_user.is_admin():
        flash('您没有权限归还此资产', 'danger')
        return redirect(url_for('asset.my_borrows'))
    
    if borrow_request.status != 'approved':
        flash('该借用状态不允许归还', 'warning')
        return redirect(url_for('asset.my_borrows'))
    
    borrow_request.status = 'returned'
    borrow_request.actual_return_date = datetime.now().date()
    
    asset = Asset.query.get(borrow_request.asset_id)
    if asset:
        asset.status = 'normal'
    
    db.session.commit()
    flash('资产已归还', 'success')
    return redirect(url_for('asset.my_borrows'))
