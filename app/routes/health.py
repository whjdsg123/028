from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app.models import HealthRecord, Elderly, Medication, User
from app import db
from datetime import datetime, date, timedelta

health = Blueprint('health', __name__)

@health.route('/records')
@login_required
def records():
    elderly_filter = request.args.get('elderly_id', type=int)
    date_from = request.args.get('date_from')
    date_to = request.args.get('date_to')
    page = request.args.get('page', 1, type=int)
    
    query = HealthRecord.query
    
    if elderly_filter:
        query = query.filter_by(elderly_id=elderly_filter)
    if date_from:
        query = query.filter(HealthRecord.record_date >= datetime.strptime(date_from, '%Y-%m-%d'))
    if date_to:
        query = query.filter(HealthRecord.record_date <= datetime.strptime(date_to, '%Y-%m-%d') + timedelta(days=1))
    
    pagination = query.order_by(HealthRecord.record_date.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    return render_template('health/records.html',
        records=pagination.items,
        pagination=pagination,
        elderly_filter=elderly_filter,
        date_from=date_from,
        date_to=date_to
    )

@health.route('/record/<int:record_id>')
@login_required
def record_detail(record_id):
    record = HealthRecord.query.get_or_404(record_id)
    elderly = Elderly.query.get(record.elderly_id)
    nurse = User.query.get(record.nurse_id) if record.nurse_id else None
    
    return render_template('health/record_detail.html',
        record=record,
        elderly=elderly,
        nurse=nurse
    )

@health.route('/record/create/<int:elderly_id>', methods=['GET', 'POST'])
@login_required
def create_record(elderly_id):
    elderly = Elderly.query.get_or_404(elderly_id)
    
    if request.method == 'POST':
        new_record = HealthRecord(
            elderly_id=elderly_id,
            nurse_id=current_user.id,
            body_temperature=float(request.form.get('body_temperature')) if request.form.get('body_temperature') else None,
            heart_rate=int(request.form.get('heart_rate')) if request.form.get('heart_rate') else None,
            blood_pressure_high=int(request.form.get('blood_pressure_high')) if request.form.get('blood_pressure_high') else None,
            blood_pressure_low=int(request.form.get('blood_pressure_low')) if request.form.get('blood_pressure_low') else None,
            blood_sugar=float(request.form.get('blood_sugar')) if request.form.get('blood_sugar') else None,
            weight=float(request.form.get('weight')) if request.form.get('weight') else None,
            mental_status=request.form.get('mental_status'),
            skin_condition=request.form.get('skin_condition'),
            appetite=request.form.get('appetite'),
            sleep_quality=request.form.get('sleep_quality'),
            bowel_movement=request.form.get('bowel_movement'),
            notes=request.form.get('notes')
        )
        
        db.session.add(new_record)
        db.session.commit()
        
        flash('健康记录创建成功')
        return redirect(url_for('health.record_detail', record_id=new_record.id))
    
    return render_template('health/create_record.html', elderly=elderly)

@health.route('/medication/<int:elderly_id>')
@login_required
def medication_list(elderly_id):
    elderly = Elderly.query.get_or_404(elderly_id)
    medications = Medication.query.filter_by(elderly_id=elderly_id).order_by(
        Medication.created_at.desc()
    ).all()
    
    return render_template('health/medication.html',
        elderly=elderly,
        medications=medications
    )

@health.route('/medication/<int:medication_id>/discontinue', methods=['POST'])
@login_required
def discontinue_medication(medication_id):
    if current_user.role not in ['admin', 'doctor']:
        flash('只有医生或管理员可以停用用药')
        return redirect(url_for('health.records'))
    
    medication = Medication.query.get_or_404(medication_id)
    medication.status = 'discontinued'
    medication.end_date = date.today()
    
    db.session.commit()
    flash('用药已停用')
    
    return redirect(request.referrer or url_for('health.medication_list', elderly_id=medication.elderly_id))

@health.route('/dashboard/<int:elderly_id>')
@login_required
def dashboard(elderly_id):
    elderly = Elderly.query.get_or_404(elderly_id)
    
    latest_records = HealthRecord.query.filter_by(
        elderly_id=elderly_id
    ).order_by(HealthRecord.record_date.desc()).limit(10).all()
    
    seven_days_ago = datetime.utcnow() - timedelta(days=7)
    week_records = HealthRecord.query.filter(
        HealthRecord.elderly_id == elderly_id,
        HealthRecord.record_date >= seven_days_ago
    ).order_by(HealthRecord.record_date.asc()).all()
    
    active_medications = Medication.query.filter_by(
        elderly_id=elderly_id,
        status='active'
    ).all()
    
    return render_template('health/dashboard.html',
        elderly=elderly,
        latest_records=latest_records,
        week_records=week_records,
        active_medications=active_medications
    )

@health.route('/api/vitals/<int:elderly_id>')
@login_required
def get_vitals(elderly_id):
    days = request.args.get('days', 7, type=int)
    start_date = datetime.utcnow() - timedelta(days=days)
    
    records = HealthRecord.query.filter(
        HealthRecord.elderly_id == elderly_id,
        HealthRecord.record_date >= start_date
    ).order_by(HealthRecord.record_date.asc()).all()
    
    data = {
        'dates': [],
        'temperature': [],
        'heart_rate': [],
        'bp_high': [],
        'bp_low': [],
        'blood_sugar': []
    }
    
    for record in records:
        data['dates'].append(record.record_date.strftime('%Y-%m-%d %H:%M'))
        data['temperature'].append(record.body_temperature)
        data['heart_rate'].append(record.heart_rate)
        data['bp_high'].append(record.blood_pressure_high)
        data['bp_low'].append(record.blood_pressure_low)
        data['blood_sugar'].append(record.blood_sugar)
    
    return jsonify(data)
