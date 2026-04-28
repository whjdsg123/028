from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app.models import RehabilitationEquipment, EquipmentReservation, Elderly, User, Assessment
from app import db
from app.services import (
    generate_equipment_qr_code,
    can_elderly_use_equipment,
    get_allowed_equipment_types,
    get_elderly_priority
)
from config import Config
from datetime import datetime, date, time, timedelta
import json

equipment = Blueprint('equipment', __name__)

def check_time_conflict(equipment_id, reservation_date, start_time, end_time, exclude_id=None):
    query = EquipmentReservation.query.filter(
        EquipmentReservation.equipment_id == equipment_id,
        EquipmentReservation.reservation_date == reservation_date,
        EquipmentReservation.status.in_(['reserved', 'in_progress'])
    )
    
    if exclude_id:
        query = query.filter(EquipmentReservation.id != exclude_id)
    
    existing = query.all()
    
    for res in existing:
        if start_time < res.end_time and end_time > res.start_time:
            return True, res
    return False, None

@equipment.route('/')
@login_required
def list():
    type_filter = request.args.get('type', '')
    status_filter = request.args.get('status', '')
    page = request.args.get('page', 1, type=int)
    
    query = RehabilitationEquipment.query
    
    if type_filter:
        query = query.filter_by(type=type_filter)
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    pagination = query.order_by(RehabilitationEquipment.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    equipment_types = ['physiotherapy', 'walking_aid', 'exercise', 'other']
    
    return render_template('equipment/list.html',
        equipments=pagination.items,
        pagination=pagination,
        type_filter=type_filter,
        status_filter=status_filter,
        equipment_types=equipment_types
    )

@equipment.route('/<int:equipment_id>')
@login_required
def detail(equipment_id):
    equipment_info = RehabilitationEquipment.query.get_or_404(equipment_id)
    
    today = date.today()
    today_reservations = EquipmentReservation.query.filter(
        EquipmentReservation.equipment_id == equipment_id,
        EquipmentReservation.reservation_date == today,
        EquipmentReservation.status.in_(['reserved', 'in_progress'])
    ).order_by(EquipmentReservation.start_time.asc()).all()
    
    return render_template('equipment/detail.html',
        equipment=equipment_info,
        today_reservations=today_reservations
    )

@equipment.route('/create', methods=['GET', 'POST'])
@login_required
def create_equipment():
    if current_user.role not in ['admin', 'staff']:
        flash('您没有权限创建设备')
        return redirect(url_for('equipment.list'))
    
    if request.method == 'POST':
        serial_number = request.form.get('serial_number')
        qr_code = request.form.get('qr_code')
        
        if not qr_code and serial_number:
            temp_id = int(datetime.utcnow().timestamp())
            qr_code = generate_equipment_qr_code(temp_id, serial_number)
        
        new_equipment = RehabilitationEquipment(
            name=request.form.get('name'),
            type=request.form.get('type'),
            model=request.form.get('model'),
            serial_number=serial_number,
            qr_code=qr_code,
            location=request.form.get('location'),
            purchase_date=datetime.strptime(request.form.get('purchase_date'), '%Y-%m-%d').date() if request.form.get('purchase_date') else None,
            maintenance_interval_days=request.form.get('maintenance_interval_days', type=int)
        )
        
        db.session.add(new_equipment)
        db.session.flush()
        
        if not new_equipment.qr_code:
            new_equipment.qr_code = generate_equipment_qr_code(new_equipment.id, new_equipment.serial_number or str(new_equipment.id))
        
        db.session.commit()
        
        flash(f'设备创建成功，二维码已自动生成')
        return redirect(url_for('equipment.detail', equipment_id=new_equipment.id))
    
    return render_template('equipment/create_equipment.html')

@equipment.route('/<int:equipment_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_equipment(equipment_id):
    if current_user.role not in ['admin', 'staff']:
        flash('您没有权限编辑设备')
        return redirect(url_for('equipment.list'))
    
    equipment_info = RehabilitationEquipment.query.get_or_404(equipment_id)
    
    if request.method == 'POST':
        equipment_info.name = request.form.get('name')
        equipment_info.type = request.form.get('type')
        equipment_info.model = request.form.get('model')
        equipment_info.serial_number = request.form.get('serial_number')
        equipment_info.qr_code = request.form.get('qr_code')
        equipment_info.location = request.form.get('location')
        equipment_info.status = request.form.get('status')
        if request.form.get('purchase_date'):
            equipment_info.purchase_date = datetime.strptime(request.form.get('purchase_date'), '%Y-%m-%d').date()
        equipment_info.maintenance_interval_days = request.form.get('maintenance_interval_days', type=int)
        
        db.session.commit()
        flash('设备信息更新成功')
        return redirect(url_for('equipment.detail', equipment_id=equipment_id))
    
    return render_template('equipment/edit_equipment.html', equipment=equipment_info)

@equipment.route('/reservation/create/<int:elderly_id>', methods=['GET', 'POST'])
@login_required
def create_reservation(elderly_id):
    elderly = Elderly.query.get_or_404(elderly_id)
    priority = get_elderly_priority(elderly_id)
    
    allowed_types = get_allowed_equipment_types(elderly_id)
    
    if request.method == 'POST':
        equipment_id = request.form.get('equipment_id', type=int)
        reservation_date_str = request.form.get('reservation_date')
        start_time_str = request.form.get('start_time')
        end_time_str = request.form.get('end_time')
        priority_override = request.form.get('priority')
        
        if not all([equipment_id, reservation_date_str, start_time_str, end_time_str]):
            flash('请填写完整的预约信息')
            return redirect(request.referrer or url_for('equipment.list'))
        
        reservation_date = datetime.strptime(reservation_date_str, '%Y-%m-%d').date()
        start_time = datetime.strptime(start_time_str, '%H:%M').time()
        end_time = datetime.strptime(end_time_str, '%H:%M').time()
        
        if start_time >= end_time:
            flash('结束时间必须晚于开始时间')
            return redirect(request.referrer or url_for('equipment.list'))
        
        if reservation_date < date.today():
            flash('不能预约过去的日期')
            return redirect(request.referrer or url_for('equipment.list'))
        
        equipment_info = RehabilitationEquipment.query.get(equipment_id)
        if not equipment_info or equipment_info.status not in ['available', 'reserved']:
            flash('该设备当前不可预约')
            return redirect(request.referrer or url_for('equipment.list'))
        
        if equipment_info.type not in allowed_types:
            type_name = {
                'physiotherapy': '理疗仪',
                'walking_aid': '助行器',
                'exercise': '运动器材',
                'other': '其他设备'
            }.get(equipment_info.type, equipment_info.type)
            flash(f'根据 {elderly.name} 的身体状况（护理等级：{elderly.care_level or "未评估"}），不允许预约{type_name}类型的设备。允许的设备类型：{allowed_types}')
            return redirect(request.referrer or url_for('equipment.list'))
        
        has_conflict, conflicting_res = check_time_conflict(
            equipment_id, reservation_date, start_time, end_time
        )
        
        if has_conflict:
            if priority_override and priority_override == 'critical' and current_user.role in ['admin', 'doctor']:
                conflicting_res.status = 'cancelled'
                flash(f'已取消冲突的预约（优先级调整）')
            else:
                conflicting_elderly = Elderly.query.get(conflicting_res.elderly_id)
                flash(f'该时间段已被预约：{conflicting_elderly.name if conflicting_elderly else "未知"} - {conflicting_res.start_time} 至 {conflicting_res.end_time}')
                return redirect(request.referrer or url_for('equipment.list'))
        
        new_reservation = EquipmentReservation(
            elderly_id=elderly_id,
            equipment_id=equipment_id,
            reserved_by=current_user.id,
            reservation_date=reservation_date,
            start_time=start_time,
            end_time=end_time,
            priority=priority_override or priority,
            status='reserved'
        )
        
        db.session.add(new_reservation)
        
        equipment_info.status = 'reserved'
        
        db.session.commit()
        flash(f'预约成功！优先级：{Config.EQUIPMENT_PRIORITIES.get(new_reservation.priority, "普通")}')
        
        return redirect(url_for('equipment.reservation_detail', reservation_id=new_reservation.id))
    
    available_equipments = RehabilitationEquipment.query.filter_by(
        status='available'
    ).filter(
        RehabilitationEquipment.type.in_(allowed_types)
    ).all()
    
    type_names = {
        'physiotherapy': '理疗仪',
        'walking_aid': '助行器',
        'exercise': '运动器材',
        'other': '其他设备'
    }
    allowed_type_names = [type_names.get(t, t) for t in allowed_types]
    
    return render_template('equipment/create_reservation.html',
        elderly=elderly,
        available_equipments=available_equipments,
        current_priority=priority,
        priorities=Config.EQUIPMENT_PRIORITIES,
        allowed_types=allowed_types,
        allowed_type_names=allowed_type_names
    )

@equipment.route('/reservation/<int:reservation_id>')
@login_required
def reservation_detail(reservation_id):
    reservation = EquipmentReservation.query.get_or_404(reservation_id)
    elderly = Elderly.query.get(reservation.elderly_id)
    equipment_info = RehabilitationEquipment.query.get(reservation.equipment_id)
    reserved_by = User.query.get(reservation.reserved_by) if reservation.reserved_by else None
    
    return render_template('equipment/reservation_detail.html',
        reservation=reservation,
        elderly=elderly,
        equipment=equipment_info,
        reserved_by=reserved_by
    )

@equipment.route('/reservation/my')
@login_required
def my_reservations():
    status_filter = request.args.get('status', '')
    page = request.args.get('page', 1, type=int)
    
    query = EquipmentReservation.query
    
    if current_user.role == 'nurse':
        query = query.filter_by(reserved_by=current_user.id)
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    pagination = query.order_by(EquipmentReservation.reservation_date.desc(), EquipmentReservation.start_time.asc()).paginate(
        page=page, per_page=20, error_out=False
    )
    
    return render_template('equipment/my_reservations.html',
        reservations=pagination.items,
        pagination=pagination,
        status_filter=status_filter
    )

@equipment.route('/reservation/<int:reservation_id>/scan', methods=['POST'])
@login_required
def scan_qr(reservation_id):
    reservation = EquipmentReservation.query.get_or_404(reservation_id)
    
    if reservation.status != 'reserved':
        flash('该预约当前不可使用')
        return redirect(url_for('equipment.reservation_detail', reservation_id=reservation_id))
    
    qr_code = request.form.get('qr_code')
    equipment_info = RehabilitationEquipment.query.get(reservation.equipment_id)
    
    if qr_code and equipment_info.qr_code != qr_code:
        flash('二维码不匹配，请检查设备')
        return redirect(url_for('equipment.reservation_detail', reservation_id=reservation_id))
    
    now = datetime.now()
    reservation.qr_scanned_at = now
    reservation.actual_start_time = now
    reservation.status = 'in_progress'
    
    equipment_info.status = 'in_use'
    
    db.session.commit()
    flash('设备已开机，开始计时')
    
    return redirect(url_for('equipment.reservation_detail', reservation_id=reservation_id))

@equipment.route('/reservation/<int:reservation_id>/end', methods=['POST'])
@login_required
def end_reservation(reservation_id):
    reservation = EquipmentReservation.query.get_or_404(reservation_id)
    
    if reservation.status != 'in_progress':
        flash('该预约当前未在使用中')
        return redirect(url_for('equipment.reservation_detail', reservation_id=reservation_id))
    
    now = datetime.now()
    reservation.actual_end_time = now
    
    if reservation.actual_start_time:
        duration = (now - reservation.actual_start_time).total_seconds() / 60
        reservation.usage_duration_minutes = int(duration)
    
    reservation.status = 'completed'
    
    equipment_info = RehabilitationEquipment.query.get(reservation.equipment_id)
    equipment_info.status = 'available'
    
    db.session.commit()
    
    flash(f'使用结束，时长：{reservation.usage_duration_minutes} 分钟')
    return redirect(url_for('equipment.reservation_detail', reservation_id=reservation_id))

@equipment.route('/reservation/<int:reservation_id>/cancel', methods=['POST'])
@login_required
def cancel_reservation(reservation_id):
    reservation = EquipmentReservation.query.get_or_404(reservation_id)
    
    if reservation.status not in ['reserved']:
        flash('只能取消待使用的预约')
        return redirect(url_for('equipment.reservation_detail', reservation_id=reservation_id))
    
    reservation.status = 'cancelled'
    
    equipment_info = RehabilitationEquipment.query.get(reservation.equipment_id)
    other_active = EquipmentReservation.query.filter(
        EquipmentReservation.equipment_id == reservation.equipment_id,
        EquipmentReservation.status.in_(['reserved', 'in_progress']),
        EquipmentReservation.id != reservation_id
    ).first()
    
    if not other_active:
        equipment_info.status = 'available'
    
    db.session.commit()
    flash('预约已取消')
    
    return redirect(url_for('equipment.my_reservations'))

@equipment.route('/api/available-slots/<int:equipment_id>')
@login_required
def available_slots(equipment_id):
    equipment_info = RehabilitationEquipment.query.get_or_404(equipment_id)
    
    date_str = request.args.get('date', date.today().isoformat())
    target_date = datetime.strptime(date_str, '%Y-%m-%d').date()
    
    reservations = EquipmentReservation.query.filter(
        EquipmentReservation.equipment_id == equipment_id,
        EquipmentReservation.reservation_date == target_date,
        EquipmentReservation.status.in_(['reserved', 'in_progress'])
    ).order_by(EquipmentReservation.start_time.asc()).all()
    
    booked_slots = []
    for res in reservations:
        booked_slots.append({
            'start': res.start_time.strftime('%H:%M'),
            'end': res.end_time.strftime('%H:%M')
        })
    
    all_slots = []
    for hour in range(8, 18):
        slot_start = time(hour, 0)
        slot_end = time(hour + 1, 0)
        
        is_booked = False
        for booked in booked_slots:
            booked_start = datetime.strptime(booked['start'], '%H:%M').time()
            booked_end = datetime.strptime(booked['end'], '%H:%M').time()
            if slot_start < booked_end and slot_end > booked_start:
                is_booked = True
                break
        
        all_slots.append({
            'start': slot_start.strftime('%H:%M'),
            'end': slot_end.strftime('%H:%M'),
            'available': not is_booked
        })
    
    return jsonify({
        'equipment_id': equipment_id,
        'date': date_str,
        'status': equipment_info.status,
        'booked_slots': booked_slots,
        'all_slots': all_slots
    })
