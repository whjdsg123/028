from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app.models import Elderly, Assessment, CarePlan
from app import db
from app.services import create_monthly_budget_for_elderly
from datetime import datetime, date
from dateutil.relativedelta import relativedelta

elderly = Blueprint('elderly', __name__)

@elderly.route('/')
@login_required
def list():
    status_filter = request.args.get('status', 'active')
    page = request.args.get('page', 1, type=int)
    
    query = Elderly.query
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    pagination = query.order_by(Elderly.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    return render_template('elderly/list.html',
        elderly_list=pagination.items,
        pagination=pagination,
        status_filter=status_filter
    )

@elderly.route('/<int:elderly_id>')
@login_required
def detail(elderly_id):
    elderly_info = Elderly.query.get_or_404(elderly_id)
    
    latest_assessment = Assessment.query.filter_by(
        elderly_id=elderly_id,
        status='approved'
    ).order_by(Assessment.assessment_date.desc()).first()
    
    active_care_plan = CarePlan.query.filter_by(
        elderly_id=elderly_id,
        status='active'
    ).first()
    
    age = None
    if elderly_info.birth_date:
        age = relativedelta(date.today(), elderly_info.birth_date).years
    
    return render_template('elderly/detail.html',
        elderly=elderly_info,
        latest_assessment=latest_assessment,
        active_care_plan=active_care_plan,
        age=age
    )

@elderly.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    if request.method == 'POST':
        new_elderly = Elderly(
            name=request.form.get('name'),
            gender=request.form.get('gender'),
            birth_date=datetime.strptime(request.form.get('birth_date'), '%Y-%m-%d').date() if request.form.get('birth_date') else None,
            id_card=request.form.get('id_card'),
            phone=request.form.get('phone'),
            address=request.form.get('address'),
            emergency_contact=request.form.get('emergency_contact'),
            emergency_phone=request.form.get('emergency_phone'),
            room_number=request.form.get('room_number'),
            bed_number=request.form.get('bed_number'),
            check_in_date=datetime.strptime(request.form.get('check_in_date'), '%Y-%m-%d').date() if request.form.get('check_in_date') else date.today()
        )
        
        db.session.add(new_elderly)
        db.session.flush()
        
        today = date.today()
        success, message = create_monthly_budget_for_elderly(new_elderly.id, today.year, today.month)
        
        db.session.commit()
        
        if success:
            flash(f'老人信息创建成功。{message}')
        else:
            flash(f'老人信息创建成功。预算创建警告: {message}')
        
        return redirect(url_for('elderly.detail', elderly_id=new_elderly.id))
    
    return render_template('elderly/create.html')

@elderly.route('/<int:elderly_id>/edit', methods=['GET', 'POST'])
@login_required
def edit(elderly_id):
    elderly_info = Elderly.query.get_or_404(elderly_id)
    
    if request.method == 'POST':
        elderly_info.name = request.form.get('name')
        elderly_info.gender = request.form.get('gender')
        if request.form.get('birth_date'):
            elderly_info.birth_date = datetime.strptime(request.form.get('birth_date'), '%Y-%m-%d').date()
        elderly_info.id_card = request.form.get('id_card')
        elderly_info.phone = request.form.get('phone')
        elderly_info.address = request.form.get('address')
        elderly_info.emergency_contact = request.form.get('emergency_contact')
        elderly_info.emergency_phone = request.form.get('emergency_phone')
        elderly_info.room_number = request.form.get('room_number')
        elderly_info.bed_number = request.form.get('bed_number')
        elderly_info.care_level = request.form.get('care_level')
        
        db.session.commit()
        flash('老人信息更新成功')
        return redirect(url_for('elderly.detail', elderly_id=elderly_id))
    
    return render_template('elderly/edit.html', elderly=elderly_info)

@elderly.route('/<int:elderly_id>/discharge', methods=['GET', 'POST'])
@login_required
def discharge(elderly_id):
    elderly_info = Elderly.query.get_or_404(elderly_id)
    
    if request.method == 'POST':
        discharge_reason = request.form.get('discharge_reason')
        discharge_date = request.form.get('discharge_date')
        
        elderly_info.status = 'discharged'
        elderly_info.check_out_date = datetime.strptime(discharge_date, '%Y-%m-%d').date() if discharge_date else date.today()
        
        care_plans = CarePlan.query.filter_by(
            elderly_id=elderly_id,
            status='active'
        ).all()
        for plan in care_plans:
            plan.status = 'completed'
        
        db.session.commit()
        flash(f'老人 {elderly_info.name} 已成功退住')
        return redirect(url_for('elderly.detail', elderly_id=elderly_id))
    
    return render_template('elderly/discharge.html', elderly=elderly_info)

@elderly.route('/api/search')
@login_required
def search():
    query = request.args.get('q', '')
    if len(query) < 2:
        return jsonify([])
    
    results = Elderly.query.filter(
        db.or_(
            Elderly.name.contains(query),
            Elderly.id_card.contains(query),
            Elderly.phone.contains(query)
        )
    ).limit(10).all()
    
    return jsonify([{
        'id': e.id,
        'name': e.name,
        'gender': e.gender,
        'room_number': e.room_number,
        'bed_number': e.bed_number,
        'care_level': e.care_level
    } for e in results])
