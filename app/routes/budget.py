from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app.models import BudgetRecord, ConsumptionRecord, Elderly, User
from app import db
from config import Config
from datetime import datetime, date

budget = Blueprint('budget', __name__)

def get_care_level_fee(care_level):
    if care_level in Config.CARE_LEVELS:
        return Config.CARE_LEVELS[care_level]['monthly_fee']
    return 3000

@budget.route('/')
@login_required
def list():
    year = request.args.get('year', date.today().year, type=int)
    month = request.args.get('month', date.today().month, type=int)
    status_filter = request.args.get('status', '')
    page = request.args.get('page', 1, type=int)
    
    query = BudgetRecord.query.filter_by(year=year, month=month)
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    pagination = query.order_by(BudgetRecord.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    years = range(date.today().year - 5, date.today().year + 1)
    months = range(1, 13)
    
    return render_template('budget/list.html',
        budgets=pagination.items,
        pagination=pagination,
        year=year,
        month=month,
        years=years,
        months=months,
        status_filter=status_filter,
        care_levels=Config.CARE_LEVELS
    )

@budget.route('/<int:budget_id>')
@login_required
def detail(budget_id):
    budget_record = BudgetRecord.query.get_or_404(budget_id)
    elderly = Elderly.query.get(budget_record.elderly_id)
    
    consumption_records = ConsumptionRecord.query.filter_by(
        budget_record_id=budget_id
    ).order_by(ConsumptionRecord.created_at.desc()).all()
    
    return render_template('budget/detail.html',
        budget=budget_record,
        elderly=elderly,
        consumption_records=consumption_records
    )

@budget.route('/elderly/<int:elderly_id>')
@login_required
def elderly_budgets(elderly_id):
    elderly = Elderly.query.get_or_404(elderly_id)
    page = request.args.get('page', 1, type=int)
    
    pagination = BudgetRecord.query.filter_by(
        elderly_id=elderly_id
    ).order_by(BudgetRecord.year.desc(), BudgetRecord.month.desc()).paginate(
        page=page, per_page=12, error_out=False
    )
    
    return render_template('budget/elderly_budgets.html',
        elderly=elderly,
        budgets=pagination.items,
        pagination=pagination
    )

@budget.route('/create/<int:elderly_id>', methods=['POST'])
@login_required
def create(elderly_id):
    if current_user.role not in ['admin', 'staff']:
        flash('您没有权限创建预算记录')
        return redirect(url_for('budget.list'))
    
    elderly = Elderly.query.get_or_404(elderly_id)
    year = request.form.get('year', date.today().year, type=int)
    month = request.form.get('month', date.today().month, type=int)
    
    existing = BudgetRecord.query.filter_by(
        elderly_id=elderly_id,
        year=year,
        month=month
    ).first()
    
    if existing:
        flash(f'该老人 {year}年{month}月 的预算已存在')
        return redirect(url_for('budget.elderly_budgets', elderly_id=elderly_id))
    
    monthly_fee = get_care_level_fee(elderly.care_level)
    
    new_budget = BudgetRecord(
        elderly_id=elderly_id,
        year=year,
        month=month,
        care_level=elderly.care_level,
        monthly_fee=monthly_fee,
        other_fees=0,
        total_fee=monthly_fee,
        paid_amount=0,
        remaining_amount=monthly_fee,
        status='frozen',
        locked_at=datetime.utcnow()
    )
    
    db.session.add(new_budget)
    db.session.commit()
    
    flash(f'{year}年{month}月预算已创建并冻结，月度护理费: ¥{monthly_fee}')
    return redirect(url_for('budget.elderly_budgets', elderly_id=elderly_id))

@budget.route('/<int:budget_id>/activate', methods=['POST'])
@login_required
def activate(budget_id):
    if current_user.role not in ['admin', 'staff']:
        flash('您没有权限激活预算')
        return redirect(url_for('budget.list'))
    
    budget_record = BudgetRecord.query.get_or_404(budget_id)
    
    if budget_record.status != 'frozen':
        flash('只有冻结状态的预算可以激活')
        return redirect(url_for('budget.detail', budget_id=budget_id))
    
    payment_amount = request.form.get('payment_amount', 0, type=float)
    if payment_amount <= 0:
        flash('请输入有效的充值金额')
        return redirect(url_for('budget.detail', budget_id=budget_id))
    
    budget_record.status = 'active'
    budget_record.paid_amount = payment_amount
    budget_record.remaining_amount = budget_record.total_fee - payment_amount
    budget_record.unlocked_at = datetime.utcnow()
    
    db.session.commit()
    flash(f'预算已激活，已充值: ¥{payment_amount}')
    
    return redirect(url_for('budget.detail', budget_id=budget_id))

@budget.route('/<int:budget_id>/add_payment', methods=['POST'])
@login_required
def add_payment(budget_id):
    if current_user.role not in ['admin', 'staff']:
        flash('您没有权限添加充值')
        return redirect(url_for('budget.list'))
    
    budget_record = BudgetRecord.query.get_or_404(budget_id)
    amount = request.form.get('amount', 0, type=float)
    
    if amount <= 0:
        flash('请输入有效的充值金额')
        return redirect(url_for('budget.detail', budget_id=budget_id))
    
    budget_record.paid_amount += amount
    budget_record.remaining_amount = budget_record.total_fee - budget_record.paid_amount
    
    if budget_record.remaining_amount <= 0 and budget_record.status == 'arrears':
        budget_record.status = 'active'
    
    db.session.commit()
    flash(f'充值成功: ¥{amount}')
    
    return redirect(url_for('budget.detail', budget_id=budget_id))

@budget.route('/consumption/create', methods=['POST'])
@login_required
def create_consumption():
    elderly_id = request.form.get('elderly_id', type=int)
    consumption_type = request.form.get('consumption_type')
    item_name = request.form.get('item_name')
    amount = request.form.get('amount', 0, type=float)
    quantity = request.form.get('quantity', 1, type=int)
    unit_price = request.form.get('unit_price', 0, type=float)
    
    if not all([elderly_id, consumption_type, item_name]):
        flash('请填写完整的消费信息')
        return redirect(request.referrer or url_for('budget.list'))
    
    if amount <= 0 and (unit_price <= 0 or quantity <= 0):
        flash('请输入有效的消费金额')
        return redirect(request.referrer or url_for('budget.list'))
    
    if amount <= 0:
        amount = unit_price * quantity
    
    today = date.today()
    budget_record = BudgetRecord.query.filter_by(
        elderly_id=elderly_id,
        year=today.year,
        month=today.month
    ).first()
    
    if not budget_record:
        budget_record = BudgetRecord.query.filter_by(
            elderly_id=elderly_id
        ).order_by(BudgetRecord.year.desc(), BudgetRecord.month.desc()).first()
    
    if not budget_record:
        flash('未找到该老人的预算记录，请先创建预算')
        return redirect(url_for('budget.elderly_budgets', elderly_id=elderly_id))
    
    if budget_record.status == 'frozen':
        flash('预算处于冻结状态，请先激活')
        return redirect(url_for('budget.elderly_budgets', elderly_id=elderly_id))
    
    if budget_record.status == 'arrears':
        if consumption_type == 'medication':
            flash('欠费状态下禁止用药消费，请先充值')
            return redirect(url_for('budget.elderly_budgets', elderly_id=elderly_id))
    
    remaining_after = budget_record.remaining_amount - amount
    
    new_consumption = ConsumptionRecord(
        elderly_id=elderly_id,
        budget_record_id=budget_record.id,
        consumption_type=consumption_type,
        item_name=item_name,
        amount=amount,
        quantity=quantity,
        unit_price=unit_price,
        consumed_by=current_user.id,
        notes=request.form.get('notes')
    )
    
    budget_record.remaining_amount = remaining_after
    
    if remaining_after > 0 and budget_record.status == 'arrears':
        budget_record.status = 'active'
    elif remaining_after <= 0 and budget_record.status == 'active':
        budget_record.status = 'arrears'
    
    db.session.add(new_consumption)
    db.session.commit()
    
    if remaining_after <= 0:
        flash(f'消费记录已添加: ¥{amount}。注意：当前账户余额不足，请提醒充值！')
    else:
        flash(f'消费记录已添加: ¥{amount}，剩余预算: ¥{remaining_after}')
    
    return redirect(request.referrer or url_for('budget.detail', budget_id=budget_record.id))

@budget.route('/api/check_balance/<int:elderly_id>')
@login_required
def check_balance(elderly_id):
    today = date.today()
    budget_record = BudgetRecord.query.filter_by(
        elderly_id=elderly_id,
        year=today.year,
        month=today.month
    ).first()
    
    if not budget_record:
        return jsonify({
            'status': 'no_budget',
            'message': '未找到当前月份预算'
        })
    
    return jsonify({
        'status': budget_record.status,
        'total_fee': budget_record.total_fee,
        'paid_amount': budget_record.paid_amount,
        'remaining_amount': budget_record.remaining_amount,
        'care_level': budget_record.care_level,
        'can_consume_medication': budget_record.status != 'arrears' and budget_record.status != 'frozen'
    })

@budget.route('/settle/<int:budget_id>', methods=['POST'])
@login_required
def settle(budget_id):
    if current_user.role not in ['admin']:
        flash('只有管理员可以结算预算')
        return redirect(url_for('budget.list'))
    
    budget_record = BudgetRecord.query.get_or_404(budget_id)
    budget_record.status = 'settled'
    
    db.session.commit()
    flash('预算已结算')
    
    return redirect(url_for('budget.detail', budget_id=budget_id))
