from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from datetime import datetime
from app import db
from app.purchase import bp
from app.forms import PurchaseRequestForm, PurchaseItemForm
from app.models import PurchaseRequest, PurchaseItem, Budget, Building, ApprovalHistory, Notification, User, Asset
from app.utils import role_required, check_budget_available, check_over_budget_warning, generate_code, create_notification


@bp.route('/')
@bp.route('/list')
@login_required
def list():
    if current_user.is_admin():
        requests = PurchaseRequest.query.order_by(PurchaseRequest.created_at.desc()).all()
    else:
        requests = PurchaseRequest.query.filter_by(
            requester_id=current_user.id
        ).order_by(PurchaseRequest.created_at.desc()).all()
    return render_template('purchase/list.html', title='采购申请列表', requests=requests)


@bp.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    form = PurchaseRequestForm()
    item_form = PurchaseItemForm()
    
    if form.validate_on_submit():
        year = datetime.now().year
        building_id = form.building_id.data
        
        budget = Budget.query.filter_by(building_id=building_id, year=year).first()
        if not budget:
            flash('该楼栋年度预算未设置，请先设置预算', 'warning')
            return redirect(url_for('budget.index'))
        
        request_code = generate_code('PR')
        purchase_request = PurchaseRequest(
            request_code=request_code,
            requester_id=current_user.id,
            building_id=building_id,
            title=form.title.data,
            description=form.description.data,
            status='pending'
        )
        db.session.add(purchase_request)
        db.session.flush()
        
        items_data = request.form.getlist('items')
        total_amount = 0
        for item_str in items_data:
            if item_str:
                item = eval(item_str)
                purchase_item = PurchaseItem(
                    purchase_request_id=purchase_request.id,
                    name=item.get('name'),
                    category_id=item.get('category_id'),
                    specification=item.get('specification'),
                    quantity=item.get('quantity'),
                    unit_price=item.get('unit_price'),
                    total_price=item.get('quantity') * item.get('unit_price') if item.get('quantity') and item.get('unit_price') else 0
                )
                total_amount += purchase_item.total_price
                db.session.add(purchase_item)
        
        purchase_request.total_amount = total_amount
        
        if total_amount > budget.remaining_budget:
            purchase_request.is_over_budget = True
            purchase_request.approval_level = 2
            flash(f'申请金额超出预算，将触发二级审批流程。预算剩余: {budget.remaining_budget}, 申请金额: {total_amount}', 'warning')
        else:
            purchase_request.approval_level = 1
        
        db.session.commit()
        
        admins = User.query.filter_by(role='admin').all()
        for admin in admins:
            create_notification(
                user_id=admin.id,
                notification_type='purchase_request',
                title='新采购申请待审批',
                message=f'采购申请 {purchase_request.request_code} 待您审批，申请金额: {total_amount}',
                related_id=purchase_request.id,
                related_type='purchase_request'
            )
        
        flash('采购申请已提交', 'success')
        return redirect(url_for('purchase.view', id=purchase_request.id))
    
    return render_template('purchase/create.html', title='新建采购申请', form=form, item_form=item_form)


@bp.route('/<int:id>')
@login_required
def view(id):
    purchase_request = PurchaseRequest.query.get_or_404(id)
    items = PurchaseItem.query.filter_by(purchase_request_id=id).all()
    return render_template('purchase/view.html', title='采购申请详情', request=purchase_request, items=items)


@bp.route('/<int:id>/approve', methods=['POST'])
@login_required
@role_required(['admin'])
def approve(id):
    purchase_request = PurchaseRequest.query.get_or_404(id)
    action = request.form.get('action')
    comment = request.form.get('comment', '')
    
    if purchase_request.status not in ['pending', 'pending_level2']:
        flash('该申请状态不允许审批', 'warning')
        return redirect(url_for('purchase.view', id=id))
    
    approval_history = ApprovalHistory(
        related_id=purchase_request.id,
        related_type='purchase_request',
        approver_id=current_user.id,
        action=action,
        comment=comment,
        level=purchase_request.approval_level
    )
    db.session.add(approval_history)
    
    if action == 'approve':
        if purchase_request.is_over_budget and purchase_request.approval_level == 1:
            purchase_request.status = 'pending_level2'
            purchase_request.approval_level = 2
            flash('一级审批通过，待二级审批', 'info')
        else:
            purchase_request.status = 'approved'
            purchase_request.approver_id = current_user.id
            purchase_request.approved_at = datetime.utcnow()
            
            if purchase_request.building_id:
                budget = Budget.query.filter_by(
                    building_id=purchase_request.building_id,
                    year=datetime.now().year
                ).first()
                if budget:
                    budget.used_budget += purchase_request.total_amount
                    budget.remaining_budget = budget.total_budget - budget.used_budget
            
            flash('采购申请已批准', 'success')
    elif action == 'reject':
        purchase_request.status = 'rejected'
        purchase_request.approver_id = current_user.id
        purchase_request.approval_comment = comment
        flash('采购申请已拒绝', 'danger')
    
    db.session.commit()
    
    create_notification(
        user_id=purchase_request.requester_id,
        notification_type='purchase_response',
        title='采购申请审批结果',
        message=f'您的采购申请 {purchase_request.request_code} 已被{"批准" if action == "approve" else "拒绝"}',
        related_id=purchase_request.id,
        related_type='purchase_request'
    )
    
    return redirect(url_for('purchase.view', id=id))


@bp.route('/<int:id>/edit', methods=['GET', 'POST'])
@login_required
def edit(id):
    purchase_request = PurchaseRequest.query.get_or_404(id)
    
    if purchase_request.requester_id != current_user.id and not current_user.is_admin():
        flash('您没有权限编辑此申请', 'danger')
        return redirect(url_for('purchase.list'))
    
    if purchase_request.status != 'pending':
        flash('只有待审批的申请可以编辑', 'warning')
        return redirect(url_for('purchase.view', id=id))
    
    form = PurchaseRequestForm(obj=purchase_request)
    item_form = PurchaseItemForm()
    
    if form.validate_on_submit():
        purchase_request.title = form.title.data
        purchase_request.description = form.description.data
        purchase_request.building_id = form.building_id.data
        db.session.commit()
        flash('采购申请已更新', 'success')
        return redirect(url_for('purchase.view', id=id))
    
    items = PurchaseItem.query.filter_by(purchase_request_id=id).all()
    return render_template('purchase/edit.html', title='编辑采购申请', form=form, item_form=item_form, request=purchase_request, items=items)


@bp.route('/<int:id>/cancel', methods=['POST'])
@login_required
def cancel(id):
    purchase_request = PurchaseRequest.query.get_or_404(id)
    
    if purchase_request.requester_id != current_user.id and not current_user.is_admin():
        flash('您没有权限取消此申请', 'danger')
        return redirect(url_for('purchase.list'))
    
    if purchase_request.status not in ['pending', 'pending_level2']:
        flash('该申请状态不允许取消', 'warning')
        return redirect(url_for('purchase.view', id=id))
    
    purchase_request.status = 'cancelled'
    db.session.commit()
    flash('采购申请已取消', 'info')
    return redirect(url_for('purchase.list'))
