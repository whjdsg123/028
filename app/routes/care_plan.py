from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app.models import CarePlan, Elderly, User, Medication
from app import db
from datetime import datetime, date

care_plan = Blueprint('care_plan', __name__)

@care_plan.route('/')
@login_required
def list():
    status_filter = request.args.get('status', 'active')
    elderly_filter = request.args.get('elderly_id', type=int)
    page = request.args.get('page', 1, type=int)
    
    query = CarePlan.query
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    if elderly_filter:
        query = query.filter_by(elderly_id=elderly_filter)
    
    pagination = query.order_by(CarePlan.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    return render_template('care_plan/list.html',
        care_plans=pagination.items,
        pagination=pagination,
        status_filter=status_filter,
        elderly_filter=elderly_filter
    )

@care_plan.route('/<int:plan_id>')
@login_required
def detail(plan_id):
    plan = CarePlan.query.get_or_404(plan_id)
    elderly = Elderly.query.get(plan.elderly_id)
    doctor = User.query.get(plan.doctor_id) if plan.doctor_id else None
    
    medications = Medication.query.filter_by(
        elderly_id=plan.elderly_id,
        status='active'
    ).all()
    
    return render_template('care_plan/detail.html',
        plan=plan,
        elderly=elderly,
        doctor=doctor,
        medications=medications
    )

@care_plan.route('/create/<int:elderly_id>', methods=['GET', 'POST'])
@login_required
def create(elderly_id):
    elderly = Elderly.query.get_or_404(elderly_id)
    
    if current_user.role not in ['admin', 'doctor']:
        flash('只有医生或管理员可以创建护理计划')
        return redirect(url_for('elderly.detail', elderly_id=elderly_id))
    
    if request.method == 'POST':
        new_plan = CarePlan(
            elderly_id=elderly_id,
            doctor_id=current_user.id if current_user.role == 'doctor' else None,
            start_date=datetime.strptime(request.form.get('start_date'), '%Y-%m-%d').date() if request.form.get('start_date') else date.today(),
            end_date=datetime.strptime(request.form.get('end_date'), '%Y-%m-%d').date() if request.form.get('end_date') else None,
            daily_care=request.form.get('daily_care'),
            medication_schedule=request.form.get('medication_schedule'),
            rehabilitation_plan=request.form.get('rehabilitation_plan'),
            dietary_requirements=request.form.get('dietary_requirements'),
            psychological_care=request.form.get('psychological_care'),
            special_notes=request.form.get('special_notes'),
            status='active'
        )
        
        old_plans = CarePlan.query.filter_by(
            elderly_id=elderly_id,
            status='active'
        ).all()
        for old_plan in old_plans:
            old_plan.status = 'completed'
            old_plan.end_date = date.today()
        
        db.session.add(new_plan)
        db.session.commit()
        
        flash('护理计划创建成功')
        return redirect(url_for('care_plan.detail', plan_id=new_plan.id))
    
    return render_template('care_plan/create.html', elderly=elderly)

@care_plan.route('/<int:plan_id>/edit', methods=['GET', 'POST'])
@login_required
def edit(plan_id):
    plan = CarePlan.query.get_or_404(plan_id)
    
    if current_user.role not in ['admin', 'doctor']:
        flash('只有医生或管理员可以编辑护理计划')
        return redirect(url_for('care_plan.detail', plan_id=plan_id))
    
    if request.method == 'POST':
        plan.start_date = datetime.strptime(request.form.get('start_date'), '%Y-%m-%d').date() if request.form.get('start_date') else plan.start_date
        plan.end_date = datetime.strptime(request.form.get('end_date'), '%Y-%m-%d').date() if request.form.get('end_date') else None
        plan.daily_care = request.form.get('daily_care')
        plan.medication_schedule = request.form.get('medication_schedule')
        plan.rehabilitation_plan = request.form.get('rehabilitation_plan')
        plan.dietary_requirements = request.form.get('dietary_requirements')
        plan.psychological_care = request.form.get('psychological_care')
        plan.special_notes = request.form.get('special_notes')
        
        db.session.commit()
        flash('护理计划更新成功')
        return redirect(url_for('care_plan.detail', plan_id=plan_id))
    
    return render_template('care_plan/edit.html', plan=plan)

@care_plan.route('/<int:plan_id>/cancel', methods=['POST'])
@login_required
def cancel(plan_id):
    if current_user.role not in ['admin', 'doctor']:
        flash('只有医生或管理员可以取消护理计划')
        return redirect(url_for('care_plan.list'))
    
    plan = CarePlan.query.get_or_404(plan_id)
    plan.status = 'cancelled'
    plan.end_date = date.today()
    
    db.session.commit()
    flash('护理计划已取消')
    
    return redirect(url_for('care_plan.detail', plan_id=plan_id))

@care_plan.route('/medication/<int:elderly_id>/add', methods=['POST'])
@login_required
def add_medication(elderly_id):
    if current_user.role not in ['admin', 'doctor']:
        flash('只有医生或管理员可以添加用药记录')
        return redirect(url_for('care_plan.list'))
    
    new_medication = Medication(
        elderly_id=elderly_id,
        name=request.form.get('name'),
        dosage=request.form.get('dosage'),
        frequency=request.form.get('frequency'),
        administration_route=request.form.get('administration_route'),
        start_date=datetime.strptime(request.form.get('start_date'), '%Y-%m-%d').date() if request.form.get('start_date') else date.today(),
        prescribed_by=current_user.id if current_user.role == 'doctor' else None
    )
    
    db.session.add(new_medication)
    db.session.commit()
    
    flash('用药记录添加成功')
    return redirect(request.referrer or url_for('elderly.detail', elderly_id=elderly_id))
