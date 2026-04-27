from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from datetime import datetime
from app import db
from app.budget import bp
from app.forms import BudgetForm
from app.models import Budget, Building, PurchaseRequest, Notification, User
from app.utils import role_required, check_over_budget_warning, create_notification


@bp.route('/')
@bp.route('/list')
@login_required
@role_required(['admin'])
def list():
    year = request.args.get('year', datetime.now().year, type=int)
    budgets = Budget.query.filter_by(year=year).all()
    buildings = Building.query.all()
    building_budgets = {b.id: b for b in buildings}
    
    return render_template(
        'budget/list.html',
        title='预算管理',
        budgets=budgets,
        year=year,
        building_budgets=building_budgets
    )


@bp.route('/create', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def create():
    form = BudgetForm()
    if form.validate_on_submit():
        existing = Budget.query.filter_by(
            building_id=form.building_id.data,
            year=form.year.data
        ).first()
        if existing:
            flash('该楼栋该年度预算已存在', 'warning')
            return redirect(url_for('budget.edit', id=existing.id))
        
        budget = Budget(
            building_id=form.building_id.data,
            year=form.year.data,
            total_budget=form.total_budget.data,
            used_budget=0,
            remaining_budget=form.total_budget.data,
            warning_threshold=form.warning_threshold.data
        )
        db.session.add(budget)
        db.session.commit()
        flash('预算已创建', 'success')
        return redirect(url_for('budget.list'))
    return render_template('budget/form.html', title='创建预算', form=form)


@bp.route('/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@role_required(['admin'])
def edit(id):
    budget = Budget.query.get_or_404(id)
    form = BudgetForm(obj=budget)
    
    if form.validate_on_submit():
        old_total = budget.total_budget
        new_total = form.total_budget.data
        
        budget.total_budget = new_total
        budget.warning_threshold = form.warning_threshold.data
        
        if new_total != old_total:
            budget.remaining_budget = new_total - budget.used_budget
        
        db.session.commit()
        flash('预算已更新', 'success')
        return redirect(url_for('budget.list'))
    
    return render_template('budget/form.html', title='编辑预算', form=form, budget=budget)


@bp.route('/<int:id>')
@login_required
@role_required(['admin'])
def view(id):
    budget = Budget.query.get_or_404(id)
    building = Building.query.get(budget.building_id)
    
    purchase_requests = PurchaseRequest.query.filter_by(
        building_id=budget.building_id,
        status='approved'
    ).all()
    
    total_spent = sum(pr.total_amount for pr in purchase_requests)
    
    return render_template(
        'budget/view.html',
        title='预算详情',
        budget=budget,
        building=building,
        purchase_requests=purchase_requests,
        total_spent=total_spent
    )


@bp.route('/check_warning/<int:building_id>/<int:year>')
@login_required
def check_warning(building_id, year):
    is_over, usage_ratio = check_over_budget_warning(building_id, year)
    return {
        'is_over_threshold': is_over,
        'usage_ratio': usage_ratio
    }


@bp.route('/overview')
@login_required
@role_required(['admin'])
def overview():
    current_year = datetime.now().year
    budgets = Budget.query.filter_by(year=current_year).all()
    
    total_budget = sum(b.total_budget for b in budgets)
    total_used = sum(b.used_budget for b in budgets)
    total_remaining = sum(b.remaining_budget for b in budgets)
    
    warning_budgets = []
    for budget in budgets:
        is_over, ratio = check_over_budget_warning(budget.building_id, current_year)
        if is_over:
            building = Building.query.get(budget.building_id)
            warning_budgets.append({
                'building': building.name if building else '未知',
                'budget': budget,
                'usage_ratio': ratio
            })
    
    return render_template(
        'budget/overview.html',
        title='预算概览',
        total_budget=total_budget,
        total_used=total_used,
        total_remaining=total_remaining,
        warning_budgets=warning_budgets,
        budgets=budgets
    )


@bp.route('/send_warning/<int:budget_id>')
@login_required
@role_required(['admin'])
def send_warning(budget_id):
    budget = Budget.query.get_or_404(budget_id)
    building = Building.query.get(budget.building_id)
    
    admins = User.query.filter_by(role='admin').all()
    for admin in admins:
        create_notification(
            user_id=admin.id,
            notification_type='budget_warning',
            title=f'{building.name} 预算预警',
            message=f'{building.name} 年度预算已使用 {budget.used_budget / budget.total_budget * 100:.1f}%，已超过预警阈值 {budget.warning_threshold * 100}%',
            related_id=budget.id,
            related_type='budget'
        )
    
    flash('预算预警通知已发送', 'info')
    return redirect(url_for('budget.overview'))
