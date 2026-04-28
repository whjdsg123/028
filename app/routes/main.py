from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify
from flask_login import login_required, current_user
from app.models import Elderly, HealthRecord, TodoItem, Notification
from app import db
from datetime import datetime

main = Blueprint('main', __name__)

@main.route('/')
@login_required
def index():
    elderly_count = Elderly.query.filter_by(status='active').count()
    today_records = HealthRecord.query.filter(
        db.func.date(HealthRecord.record_date) == datetime.utcnow().date()
    ).count()
    pending_todos = TodoItem.query.filter_by(
        user_id=current_user.id, 
        status='pending'
    ).count()
    unread_notifications = Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).count()
    
    recent_elderly = Elderly.query.order_by(
        Elderly.created_at.desc()
    ).limit(5).all()
    
    return render_template('index.html',
        elderly_count=elderly_count,
        today_records=today_records,
        pending_todos=pending_todos,
        unread_notifications=unread_notifications,
        recent_elderly=recent_elderly
    )

@main.route('/dashboard')
@login_required
def dashboard():
    return redirect(url_for('main.index'))

@main.route('/api/stats')
@login_required
def get_stats():
    stats = {
        'elderly_count': Elderly.query.filter_by(status='active').count(),
        'today_health_records': HealthRecord.query.filter(
            db.func.date(HealthRecord.record_date) == datetime.utcnow().date()
        ).count(),
        'pending_tasks': TodoItem.query.filter_by(
            user_id=current_user.id, status='pending'
        ).count()
    }
    return jsonify(stats)
